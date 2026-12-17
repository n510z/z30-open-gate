"""Probe the actual R23 ring() and encoder() in a synthetic address space."""
from pathlib import Path
import struct
import subprocess
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_LR, UC_ARM_REG_SP

def run(d, sdk):
    out = d / 'stock.elf'
    subprocess.run(['arm-none-eabi-gcc','-mcpu=cortex-a7','-mthumb','-Os','-ffreestanding',
                    '-ffunction-sections','-fdata-sections','-nostdlib','-Wl,--gc-sections',
                    '-Wl,-Ttext=0x10000','-Wl,-e,stock_probe','-I',sdk,'-I',d,
                    Path(__file__).with_suffix('.c'),'-o',out],check=True)
    subprocess.run(['arm-none-eabi-objcopy','-O','binary',out,d/'probe.bin'],check=True)
    symbols = subprocess.check_output(['arm-none-eabi-nm',out],text=True)
    entry, = [int(s.split()[0],16) for s in symbols.splitlines() if s.endswith(' T stock_probe')]
    for label,drive,mode,bank,start,expected in [
        ('no virtual drive',0,5,44,60,60),
        ('different mode',0x55000000,4,44,60,60),
        ('different pool',0x55000000,5,43,60,60),
        ('different count',0x55000000,5,44,59,59),
        ('virtual layout',0x55000000,5,44,60,40),
    ]:
        u = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        u.mem_map(0x10000,0x40000)
        u.mem_map(0xc18e5000,0x1000)
        u.mem_map(0xc2664000,0x1000)
        u.mem_write(0x10000,(d/'probe.bin').read_bytes())
        u.mem_write(0xc18e5000,struct.pack('<I',drive))
        u.mem_write(0xc2664874,bytes([mode]))
        for idx,base in [(27,0xafa64000),(44,0x8a600000)]:
            u.mem_write(0xc2664734+idx*4,struct.pack('<I',base))
        regs=[0xc6cc00,0,3840,2160,bank,0,start]+[0]*10
        u.mem_write(0x40000,struct.pack('<17I',*regs))
        u.reg_write(UC_ARM_REG_SP,0x4fff0)
        u.reg_write(UC_ARM_REG_LR,0x42001)
        u.reg_write(UC_ARM_REG_R0,0x40000)
        u.emu_start(entry|1,0x42000,count=10000)
        assert u.reg_read(UC_ARM_REG_R0)==1
        actual=list(struct.unpack('<17I',u.mem_read(0x40000,68)))
        regs[6]=expected
        assert actual==regs,(label,actual)
        print('Stock:',label, start,'->',actual[6],'slots, encoder',actual[2:4])
    print('PASS observed R23 behavior. Stock with virtual layout changes the ring count.')
