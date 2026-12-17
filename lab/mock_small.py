"""Verify Z30 Photo LUT host .YF4 generator and ARM Thumb-2 execution under Unicorn.

Tests:
  1. Host .cube -> .YF4 generator parity against Z6-Testflight independent_point().
  2. Unicorn execution from stock encode gateway 0x10096EE6:
     - Lazy 64 MiB image-pool allocation (0x100CC512) and 256 KiB chunked SD load
       of A:\\Z30\\LUT\\LUT01.YF4 (512 B header + 64 MiB payload).
     - Smaller tables when no pool has 64 MiB (16 MiB / 4 MiB, chroma step 2 / 4):
       one Cr plane at a time through a staging chunk, kernels index the reduced table.
     - The capture dialog stays up after the work and is erased by plut_popup_tick.
     - NV16 (fmt=1, 4:2:2) byte-for-byte parity with host.photo_lut.apply_yf4_plane
       in both cacheable and uncached memory modes, verifying row cache calls.
     - NV12 (fmt=2, 4:2:0) byte-for-byte parity with host.photo_lut.apply_yf4_plane.
     - Cache hit on second shot (zero SD I/O, zero pool alloc).
     - RAW+JPEG shared plane guard (SITE_SECOND skipped), RAW-only NEF preview,
       and JPEG-only preview sites (SITE_PREV_A/B/C).
     - Pool teardown safety hook at 0x100CC710: auto-releases 64 MiB lease before
       mode switch and cleanly re-acquires on the next shot.
     - Safety rejections: invalid descriptor, page fault (R_TRANSLATION),
       device memory (R_MEMORY), FS open/size errors, and OFF auto-release.
"""
import random
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

from z30_extensions.build import build
from z30_extensions.container import extract_eg
from z30_extensions.features.photo import date_stamp, photo_lut
from z30_extensions.host import photo_lut as host

Y_BASE = 0x70000000
C_BASE = 0x74000000
POOL_BUF = 0x8A600000
POOL_WRAPPER = 0x50030000
POOL_DESC = 0x50030040
DESCRIPTOR = 0x50000000
ARGS = 0x50000100
CTX = 0x50000200
OUT_BLOCK = 0x50000600
INFO = 0x50010000
FAKE_STATE = 0x50100000
CLOCK_INIT = 0x00100000
UNCACHED = 0x000
CACHED = (0x05 << 4) | (1 << 2)
DEVICE = 0x03 << 4


def _scalar_independent_point(grid65, key):
    """Direct scalar port of Z6-Testflight lut_yuv_preexpand_v1/reference.c."""
    yy = key & 255
    u = ((key >> 8) & 255) - 128
    v = ((key >> 16) & 255) - 128
    r = host._clamp8(yy + host._nearest16(91881 * v))
    g = host._clamp8(yy + host._nearest16(-22554 * u - 46802 * v))
    b = host._clamp8(yy + host._nearest16(116130 * u))
    rgb = (r, g, b)
    ix, iy, iz = r // 4, g // 4, b // 4
    fx, fy, fz = ix + 64 * (r % 4), iy + 64 * (g % 4), iz + 64 * (b % 4)
    out = []
    for ch in range(3):
        p00 = host._blend(int(grid65[iz, iy, ix, ch]), int(grid65[iz, iy, ix + 1, ch]), fx)
        p10 = host._blend(int(grid65[iz, iy + 1, ix, ch]), int(grid65[iz, iy + 1, ix + 1, ch]), fx)
        p01 = host._blend(int(grid65[iz + 1, iy, ix, ch]), int(grid65[iz + 1, iy, ix + 1, ch]), fx)
        p11 = host._blend(int(grid65[iz + 1, iy + 1, ix, ch]), int(grid65[iz + 1, iy + 1, ix + 1, ch]), fx)
        p0 = host._blend(p00, p10, fy)
        p1 = host._blend(p01, p11, fy)
        out.append((host._blend(p0, p1, fz) + 128) // 257)
    rr, gg, bb = out
    oy = (77 * rr + 150 * gg + 29 * bb) // 256
    ocb = (128 + host._floor256(-43 * rr - 85 * gg + 128 * bb)) & 0xFF
    ocr = (128 + host._floor256(128 * rr - 107 * gg - 20 * bb)) & 0xFF
    return oy | (ocb << 8) | (ocr << 16)


def test_host_yf4_parity():
    import numpy as np
    # Synthetic non-linear 17^3 LUT (swap R/B + mild gamma curve).
    size = 17
    rows = []
    for b in range(size):
        for g in range(size):
            for r in range(size):
                rr = (b / (size - 1)) ** 0.9
                gg = (g / (size - 1)) ** 1.05
                bb = (r / (size - 1)) ** 1.1
                rows.append((rr, gg, bb))
    grid65 = host.resample_to_65_u16(size, rows)
    payload = host.generate_yf4_payload(grid65)
    assert len(payload) == host.YF4_PAYLOAD_BYTES
    arr = np.frombuffer(payload, dtype='<u4')
    rng = random.Random(20261130)
    samples = [0, 255, 0x008080, 0xFF8080, 0x80FF00, 0xFFFFFF] + [rng.randrange(1 << 24) for _ in range(1000)]
    for key in samples:
        expected = _scalar_independent_point(grid65, key)
        actual = int(arr[key])
        assert actual == expected, f'Mismatch at key {key:#x}: got {actual:#x}, want {expected:#x}'
    print(f'[PASS] Host .YF4 generator parity ({len(samples)} points exact match with Z6 reference)')
    return payload


class Harness:
    def __init__(self, stock, image, report, yf4_payload):
        from native_runtime import Context
        from unicorn import UC_HOOK_CODE
        from unicorn.arm_const import (
            UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
        )
        self.report = report
        self.plut = report['features']['photo_lut']
        self.control = report['features']['photo_lut_control']
        self.state_addr = FAKE_STATE + self.control['state_offset']
        self.yf4_payload = yf4_payload
        self.yf4_header = bytearray(host.YF4_HEADER_BYTES)
        struct.pack_into('<4I', self.yf4_header, 0, host.YF4_MAGIC, 1,
                         host.YF4_HEADER_BYTES, host.YF4_PAYLOAD_BYTES)
        self.yf4_file = bytes(self.yf4_header) + yf4_payload

        self.ctx = Context(stock, image)
        self.u = u = self.ctx.u
        u.mem_map(Y_BASE, 0x200000)
        u.mem_map(C_BASE, 0x200000)
        u.mem_map(FAKE_STATE, 0x40000)
        u.mem_map(POOL_BUF, host.YF4_PAYLOAD_BYTES)
        # Map DISP1 overlay registers + fake LCD color/alpha VRAM to verify plut_draw_bar
        u.mem_map(0x20146000, 0x1000)
        u.mem_map(0xED127000, 0x200000)
        u.mem_write(photo_lut.LCD_OVERLAY_EN, struct.pack('<I', 1))
        u.mem_write(photo_lut.LCD_COLOR_ADDR, struct.pack('<I', 0xED127000))
        u.mem_write(photo_lut.LCD_ALPHA_ADDR, struct.pack('<I', 0xED1CFC00))
        u.mem_write(photo_lut.LCD_COLOR_STRIDE, struct.pack('<I', 0x5A0))
        u.mem_write(photo_lut.LCD_ALPHA_STRIDE, struct.pack('<I', 0x2D0))
        u.mem_write(photo_lut.VG_UI_PHASE, b'')   # live view: plut_draw_popup paints only then

        self.par_attr = UNCACHED
        self.par_override = {}
        self.ats = None
        self.cache_calls = []
        self.pool_allocs = 0
        self.pool_frees = 0
        self.pool_held = False
        self.pool_limit = host.YF4_PAYLOAD_BYTES   # largest block the mock pool 0x10 still has
        self.pool_sizes = []
        self.fs_opens = []
        self.fs_reads = 0
        self.fs_fail_open = False
        self.fs_bad_size = False
        self.fd_pos = {}
        self.next_fd = 10

        def leave(val):
            u.reg_write(UC_ARM_REG_R0, val & 0xFFFFFFFF)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

        get = int(report['features']['menu_framework']['functions']['get'], 16) & ~1
        u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: leave(FAKE_STATE), begin=get, end=get)

        def on_cache(uc, addr, size, data):
            self.cache_calls.append((addr, u.reg_read(UC_ARM_REG_R0), u.reg_read(UC_ARM_REG_R1)))
            leave(0)

        for ca in (photo_lut.CACHE_CLEAN_INVALIDATE, photo_lut.CACHE_CLEAN):
            u.hook_add(UC_HOOK_CODE, on_cache, begin=ca, end=ca)
        u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: leave(0),
                   begin=photo_lut.RTOS_SLEEP, end=photo_lut.RTOS_SLEEP)

        # Mock image pool manager: only pool 0x10 has >= 64 MiB available
        u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: leave(0),
                   begin=photo_lut.POOL_INACTIVE, end=photo_lut.POOL_INACTIVE)
        u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: leave(
            4 if u.reg_read(UC_ARM_REG_R0) == 0x10 and u.reg_read(UC_ARM_REG_R1) == self.pool_limit else 0),
                   begin=photo_lut.POOL_AVAIL, end=photo_lut.POOL_AVAIL)

        def on_pool_alloc(uc, addr, size, data):
            owner = u.reg_read(UC_ARM_REG_R0)
            pidx = u.reg_read(UC_ARM_REG_R1)
            nbytes = u.reg_read(UC_ARM_REG_R2)
            assert owner == photo_lut.POOL_OWNER_TAG and nbytes <= self.pool_limit
            self.pool_allocs += 1
            self.pool_sizes.append(nbytes)
            self.pool_held = True
            # The bundled harness returns a single pointer, aliasing all simultaneous allocations.
            idx=self.pool_allocs
            assert idx<32
            wrapper=POOL_WRAPPER+idx*0x100
            desc=POOL_DESC+idx*0x100
            if nbytes==host.YF4_PAYLOAD_BYTES:
                buf=POOL_BUF
            else:
                assert nbytes<=0x400000
                buf=0x90000000+idx*0x400000
                u.mem_map(buf,(nbytes+4095)&~4095)
            u.mem_write(desc, struct.pack('<2I',buf,nbytes))
            u.mem_write(wrapper, struct.pack('<2I',owner,desc))
            leave(wrapper)

        def on_pool_free(uc,addr,size,data):
            w=u.reg_read(UC_ARM_REG_R0)
            assert 0<w-POOL_WRAPPER<=self.pool_allocs*0x100 and (w-POOL_WRAPPER)%0x100==0
            self.pool_frees += 1
            self.pool_held = False
            leave(1)

        u.hook_add(UC_HOOK_CODE, on_pool_alloc, begin=photo_lut.POOL_ALLOC, end=photo_lut.POOL_ALLOC)
        u.hook_add(UC_HOOK_CODE, on_pool_free, begin=photo_lut.POOL_FREE, end=photo_lut.POOL_FREE)
        # Stop at POOL_TEARDOWN_RESUME when testing 0x100CC710 teardown gate
        u.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: leave(0),
                   begin=0x100CC890, end=0x100CC890)

        # Mock SD FS
        def on_open(uc, addr, size, data):
            p = u.reg_read(UC_ARM_REG_R0)
            raw = bytes(u.mem_read(p, 32)).split(b'\0', 1)[0].decode('ascii')
            self.fs_opens.append(raw)
            if self.fs_fail_open:
                leave(0xFFFFFFFF)
                return
            fd = self.next_fd
            self.next_fd += 1
            self.fd_pos[fd] = 0
            leave(fd)

        def on_seek(uc, addr, size, data):
            fd = u.reg_read(UC_ARM_REG_R0)
            off = u.reg_read(UC_ARM_REG_R1)
            whence = u.reg_read(UC_ARM_REG_R2)
            outp = u.reg_read(UC_ARM_REG_R3)
            fsize = (host.YF4_FILE_BYTES - 4) if self.fs_bad_size else host.YF4_FILE_BYTES
            pos = fsize if whence == 2 else off
            self.fd_pos[fd] = pos
            u.mem_write(outp, struct.pack('<I', pos))
            leave(pos)        # like the camera: r0 is not a status, nonzero after a good seek

        def on_read(uc, addr, size, data):
            fd = u.reg_read(UC_ARM_REG_R0)
            buf = u.reg_read(UC_ARM_REG_R1)
            n = u.reg_read(UC_ARM_REG_R2)
            outp = u.reg_read(UC_ARM_REG_R3)
            pos = self.fd_pos[fd]
            chunk = self.yf4_file[pos:pos + n]
            u.mem_write(buf, chunk)
            self.fd_pos[fd] = pos + len(chunk)
            u.mem_write(outp, struct.pack('<I', len(chunk)))
            self.fs_reads += 1
            leave(0)

        def on_close(uc, addr, size, data):
            fd = u.reg_read(UC_ARM_REG_R0)
            self.fd_pos.pop(fd, None)
            leave(0)

        u.hook_add(UC_HOOK_CODE, on_open, begin=photo_lut.FS_OPEN, end=photo_lut.FS_OPEN)
        u.hook_add(UC_HOOK_CODE, on_seek, begin=photo_lut.FS_SEEK, end=photo_lut.FS_SEEK)
        u.hook_add(UC_HOOK_CODE, on_read, begin=photo_lut.FS_READ, end=photo_lut.FS_READ)
        u.hook_add(UC_HOOK_CODE, on_close, begin=photo_lut.FS_CLOSE, end=photo_lut.FS_CLOSE)

        # CP15 emulation for plut_check_pages
        core_lo = int(self.plut['hook'], 16) & ~1
        core_hi = core_lo + self.plut['core_bytes']
        code = bytes(u.mem_read(core_lo, self.plut['core_bytes']))
        cp15 = {}
        for off in range(0, len(code) - 3, 2):
            w1, w2 = struct.unpack_from('<2H', code, off)
            if (w1 & 0xFF00) == 0xEE00 and ((w2 >> 8) & 15) == 15 and (w2 & 0x10):
                cp15[core_lo + off] = (w1, w2)
        assert cp15, 'no CP15 instructions found in photo_lut core'

        def on_cp15(uc, addr, size, data):
            w1, w2 = cp15[addr]
            load = bool(w1 & 0x10)
            crn, opc1 = w1 & 15, (w1 >> 5) & 7
            rt, crm, opc2 = w2 >> 12, w2 & 15, (w2 >> 5) & 7
            key = (opc1, crn, crm, opc2)
            if load:
                if key == (0, 1, 0, 0):
                    val = 0x00C5187D
                elif key == (0, 2, 0, 2):
                    val = 0
                elif key == (0, 7, 4, 0):
                    va = self.ats
                    if POOL_BUF <= va < POOL_BUF + host.YF4_PAYLOAD_BYTES:
                        val = (va & 0xFFFFF000) | CACHED
                    else:
                        val = self.par_override.get(va, (va & 0xFFFFF000) | self.par_attr)
                else:
                    raise AssertionError(f'Unexpected CP15 read {key}')
                u.reg_write(UC_ARM_REG_R0 + rt, val)
            else:
                assert key == (0, 7, 8, 1)
                self.ats = u.reg_read(UC_ARM_REG_R0 + rt)
            u.reg_write(UC_ARM_REG_PC, (addr + 4) | 1)

        for a in cp15:
            u.hook_add(UC_HOOK_CODE, on_cp15, begin=a, end=a)

        # Initialize state, flash menu-block pointer & clock
        u.mem_write(self.state_addr, bytes(64))
        u.mem_write(photo_lut.MENU_BLOCK_CELL, struct.pack('<I', FAKE_STATE))
        u.mem_write(photo_lut.MS_CLOCK, struct.pack('<I', CLOCK_INIT))

    def set_slot(self, slot):
        self.u.mem_write(self.state_addr + photo_lut.ST_SLOT, struct.pack('<I', slot))

    def read_state(self):
        return struct.unpack('<16I', self.u.mem_read(self.state_addr, 64))

    def run_encode(self, width, height, y_stride, uv_stride, fmt, kind, site, y_in, uv_in,
                   *, main_plane=0, second_plane=0, prev_b_done=0, prev_c_done=0):
        from unicorn.arm_const import (
            UC_ARM_REG_CPSR, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_SP,
        )
        u = self.u
        u.mem_write(Y_BASE, bytes(y_in))
        u.mem_write(C_BASE, bytes(uv_in))
        desc = bytearray(0x20)
        desc[0] = fmt
        struct.pack_into('<HH', desc, 2, y_stride, uv_stride)
        struct.pack_into('<HH', desc, 10, width, height)
        struct.pack_into('<II', desc, 20, Y_BASE, C_BASE)
        u.mem_write(DESCRIPTOR, bytes(desc))
        u.mem_write(ARGS, struct.pack('<I', DESCRIPTOR))
        u.mem_write(CTX + photo_lut.MAIN_PLANE_FIELD, struct.pack('<I', main_plane))
        u.mem_write(CTX + photo_lut.SECOND_PLANE_FIELD, struct.pack('<I', second_plane))
        u.mem_write(CTX + photo_lut.OUT_BLOCK_FIELD, struct.pack('<I', OUT_BLOCK))
        u.mem_write(OUT_BLOCK + photo_lut.PREV_B_DONE_OFFSET, struct.pack('<I', prev_b_done))
        u.mem_write(OUT_BLOCK + photo_lut.PREV_C_DONE_OFFSET, struct.pack('<I', prev_c_done))
        u.mem_write(CTX + photo_lut.INFO_FIELD, struct.pack('<I', INFO))
        u.mem_write(INFO + photo_lut.KIND_OFFSET, bytes((kind,)))

        self.cache_calls.clear()
        u.reg_write(UC_ARM_REG_CPSR, 0x13)  # SVC
        u.reg_write(UC_ARM_REG_SP, 0x50040000)
        u.reg_write(UC_ARM_REG_R0, ARGS)
        u.reg_write(UC_ARM_REG_R4, CTX)
        u.reg_write(UC_ARM_REG_LR, site)
        u.emu_start(date_stamp.ENCODE_GATEWAY | 1, date_stamp.RESUME)
        y_out = bytearray(u.mem_read(Y_BASE, len(y_in)))
        uv_out = bytearray(u.mem_read(C_BASE, len(uv_in)))
        return y_out, uv_out

    def call(self, address):
        from unicorn.arm_const import UC_ARM_REG_CPSR, UC_ARM_REG_LR, UC_ARM_REG_SP
        u = self.u
        u.reg_write(UC_ARM_REG_CPSR, 0x13)
        u.reg_write(UC_ARM_REG_SP, 0x50040000)
        u.reg_write(UC_ARM_REG_LR, 0x50050000 | 1)
        u.emu_start(address | 1, 0x50050000)

    def popup_alpha(self):
        a = 0xED1CFC00 + photo_lut.POP_Y * 0x2D0 + photo_lut.POP_X
        return any(self.u.mem_read(a + row * 0x2D0, photo_lut.POP_W) != bytes(photo_lut.POP_W)
                   for row in range(photo_lut.POP_H))

    def run_teardown(self, pool_idx):
        from unicorn.arm_const import (
            UC_ARM_REG_CPSR, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_SP,
        )
        u = self.u
        u.reg_write(UC_ARM_REG_CPSR, 0x13)
        u.reg_write(UC_ARM_REG_SP, 0x50040000)
        u.reg_write(UC_ARM_REG_R0, pool_idx)
        u.reg_write(UC_ARM_REG_LR, 0x50050000 | 1)
        u.emu_start(photo_lut.POOL_TEARDOWN | 1, photo_lut.POOL_TEARDOWN_RESUME)



