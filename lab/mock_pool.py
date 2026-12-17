"""Adapt the local SDK unit-test harness to allocate distinct image/strip/stack buffers."""
from pathlib import Path
t=Path('verify-ref.txt').read_text(encoding='utf8')
start=t.index('            u.mem_write(POOL_DESC,')
end=t.index('            self.pool_frees += 1',start)
t=t[:start]+"""            # The bundled harness returns a single pointer, aliasing all simultaneous allocations.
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
"""+t[end:]
t=t[:t.index('def main():')]
Path('z30_harness.py').write_bytes(t.encode())
p=Path('check_looks.py')
s=p.read_text(encoding='utf-8-sig').replace("import verify_photo_lut as vt","sys.path.insert(0,str(sdk/'src'))\nimport z30_harness as vt")
s=s[:s.index('    from unicorn import UC_HOOK_BLOCK')]+s[s.index('    h.set_slot'):]
s=s[:s.index('        try: gy,gu=')]+s[s.index('gy,gu=h.run_encode'):].splitlines()[0]+'\n'+s[s.index('        assert gy==refy'):]
s=s.replace("    print('PASS',p['title'],p['slot'],flush=True)","    print('PASS',p['title'],p['slot'],h.pool_sizes,flush=True)")
p.write_bytes(s.encode())
