"""Differential ARM test for the two RAWRS programming paths, not a pixel model.
Z30 C1.20 call chain documented in WonderLantern docs/open-gate-32-readout.md.
The test invokes the ISP entry separately around REC, pending a physical trace.
"""
from session import *
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB
import struct,hashlib
BASE=0x10020000
MM=0x20069d00
CTRL=0x4280000
INPUT=M+0x16000
ACT=0xd0395ec0
PRM=0xd038c000
def sha(x):return hashlib.sha256(x).hexdigest()
def reference(v):
    ya=(lab.parent/'test/out-YA/EG1630YA.BIN').read_bytes()
    assert sha(ya)=='9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139'
    y=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    for a,n in [(BASE,len(ya)),(0xc1800000,0x200000),(PRM,0xc000),
                (M,0x20000),(CTRL,4096),(0x20060000,0x10000)]:
        y.mem_map(a,(n+4095)&~4095)
    y.mem_write(BASE,ya)
    if v:y.mem_write(ACT,b'OGT1'*2)
    if v==1:
        # Reproduce Z50 live profiles.c1(2688) using only YA's saved stock
        # records, not the mod's supplied coefficients or Z30 table contents.
        y.mem_write(PRM,b'PRM1'+struct.pack('<I',3))
        y.mem_write(PRM+0x100,bytes(y.mem_read(0x11e16474,376)))
        y.mem_write(PRM+0x300,bytes(y.mem_read(0x11e16680,148)))
        for off,h in [(0x100,3780),(0x316,3780),(0x36c,2688)]:
            y.mem_write(PRM+off,struct.pack('<H',h))
    return y
def program(cpu,entry,code,args):
    # Save caller context so the probe can run in the same emulated session.
    # Data plane receives no output from this isolated call.
    q=struct.pack('<2B6x2H20x',code,0,*args)
    saved=cpu.context_save()
    old=bytes(cpu.mem_read(INPUT,len(q)))
    before=bytes(cpu.mem_read(MM,0x204))
    writes=[]
    def trace(uc,t,a,n,val,c):
        assert MM<=a<MM+0x204 and n==4 and a%4==0
        writes.append([a,n,val])
    token=cpu.hook_add(UC_HOOK_MEM_WRITE,trace,begin=0x20068000,end=0x2006bfff)
    try:
        cpu.mem_write(INPUT,q)
        for r in range(4):cpu.reg_write(UC_ARM_REG_R0+r,INPUT if not r else 0)
        cpu.reg_write(UC_ARM_REG_SP,M+0x1f000)
        cpu.reg_write(UC_ARM_REG_LR,0x10020001)
        cpu.emu_start(entry|1,0x10020000,count=100000)
        assert cpu.reg_read(UC_ARM_REG_PC)==0x10020000 and cpu.reg_read(UC_ARM_REG_R0)==1
        assert cpu.mem_read(INPUT,len(q))==q and len(writes)==88
        return writes
    finally:
        cpu.hook_del(token)
        cpu.mem_write(INPUT,old)
        cpu.mem_write(MM,before)
        cpu.context_restore(saved)
def capture(profile,phase):
    assert getw(enabled)[0]==profile
    if profile:assert getw(clip)[0] and getw(running)[0]
    else:assert not getw(clip)[0] and not getw(running)[0]
    if not any(a<=CTRL<=b for a,b,_ in u.mem_regions()):u.mem_map(CTRL,4096)
    y=reference(profile)
    # 101207cc and 101207e0 set bits 0 and 4 by read-modify-write.
    # After the first real controller commit these bits persist across calls.
    initial=0 if phase=='armed' else 17
    assert getw(MM+0x200)[0]==initial
    y.mem_write(MM+0x200,struct.pack('<I',initial))
    assert getw(CTRL)[0]==0
    rows=3780 if profile else 3174
    results=[]
    for code in (4,8):
        for args in [(65535,65535),(3072,5120)]:
            actual=program(u,0x100b2670,code,args)
            expected=program(y,0x100c9254,code,args)
            diff=[(hex(a[0]),a[2],b[2]) for a,b in zip(actual,expected,strict=True) if a!=b]
            assert not diff,(phase,profile,code,diff)
            regs={a:v for a,n,v in actual}
            assert regs[MM]>>16==regs[MM+0x178]>>16==rows
            assert regs[MM+4]>>16==regs[MM+0x170]&65535==5600
            tw=regs[MM+0x170]>>16
            t2=regs[MM+0x17c]>>16
            th=regs[MM+0x1d4]
            assert (tw,t2,th)==((1400,1400,794) if code==4 else
                (3360 if profile==2 else 4000,4000,2688 if profile==1 else 2268))
            packed=b''.join(struct.pack('<III',*entry) for entry in expected)
            results.append(dict(code=code,params=args,rows=rows,t1_width=tw,t2_width=t2,height=th,
                                writes=actual,reference_sha=sha(packed)))
    if profile==1:assert struct.unpack('<2I',y.mem_read(PRM+0x14,8))==(2,2)
    print('PASS RAWRS',phase,profile,'4 x 88 writes',flush=True)
    return dict(profile=profile,phase=phase,initial=initial,trials=results)
