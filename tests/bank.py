"""Isolated Z30 C1.20 request 6, synthetic calibration sizes. No camera or SD I/O."""
from pathlib import Path
import sys, json, struct, hashlib
if sys.flags.optimize:
    raise SystemExit("Assertions required")
root = Path(__file__).resolve().parents[1]
expected = json.loads((root / "lab/r23/build.json").read_bytes())["rom"]
drive, bank = 0x55000000, 0x57000000
offsets = [0x40,0x24dd0,0xa5500,0xc99e0,0xebdb0,0x10e180,0x132f10]
lengths = [0,1,7,8,9,15,16,17,127,4096]


def run_native(rom):
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP
    u = Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    def put(a,v):
        u.mem_write(a,struct.pack("<I",v))
    req, stop = 0x78002000, 0x78004000
    for a,n in [(0x10020000,len(rom)),(drive,0x168000),(bank,0x200000),
                (0xc18e4000,0x2000),(0xc2a0d000,0x1000),(0x78000000,0x10000)]:
        u.mem_map(a,(n+4095)&~4095)
    u.mem_write(0x10020000,rom)
    put(0xc18e5000,drive)
    put(0xc2a0d260,1)
    transfers=[]
    def device(cpu,pc,size,ctx):
        transfers.append([cpu.reg_read(UC_ARM_REG_R0)-bank,cpu.reg_read(UC_ARM_REG_R1)])
        cpu.reg_write(UC_ARM_REG_R0,0)
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,device,begin=0x1012621e,end=0x1012621e)
    def execute(index,n,present=True):
        transfers.clear()
        put(0xc18e5008,bank if present else 0)
        for i in range(7):
            put(bank+4*i,n if index==i+7 else 0)
        u.mem_write(drive+0xf0108,bytes([index]))
        u.mem_write(req,bytes(256))
        put(req,6)
        for reg,value in [(UC_ARM_REG_R0,req),(UC_ARM_REG_SP,0x78008000),(UC_ARM_REG_LR,stop|1)]:
            u.reg_write(reg,value)
        u.emu_start(0x1013ac83,stop,count=25000)
        assert u.reg_read(UC_ARM_REG_PC)==stop
        return [index,n,present,u.reg_read(UC_ARM_REG_R0),transfers.copy()]
    cases=[execute(i,n) for i in range(7,14) for n in lengths]
    cases.extend(execute(i,8) for i in (0,6,14,16,30,255))
    cases.append(execute(7,8,False))
    return cases


def verify(cases):
    assert [(r[0],r[1],r[2]) for r in cases]==(
        [(i,n,True) for i in range(7,14) for n in lengths]+
        [(i,8,True) for i in (0,6,14,16,30,255)]+[(7,8,False)])
    for index,n,present,rc,calls in cases:
        if present and 7<=index<=13 and n:
            assert rc==0 and calls==[[offsets[index-7],(2*n+15)&~15]],(index,n,rc,calls)
        else:
            assert rc==1 and not calls,(index,n,rc,calls)
    print("PASS 7 slots, 63 accepted synthetic transfers and 14 rejections")


if __name__=="__main__":
    trace=root/"tests/bank_cases.json"
    if len(sys.argv)==1:
        verify(json.loads(trace.read_bytes()))
    else:
        rom=Path(sys.argv[1]).read_bytes()
        if hashlib.sha256(rom).hexdigest()!=expected:
            raise SystemExit("Requires the exact R4 preview image listed in BUILD.md")
        cases=run_native(rom)
        verify(cases)
        assert cases==json.loads(trace.read_bytes())
        print("PASS C1.20 matches the archived control cases")
