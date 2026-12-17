"""Run the C1.20 recorder, MOVFS and MOV writer in the R7 ARM lab.
Only local emulation. The virtual card receives the firmware's separate header and media writes.
"""
from pathlib import Path
import sys
out=Path(__file__).resolve().parent
sys.path.append(str(out.parent/'r7'))
from button import *
import menu,movie,drive,evidence
import numpy as np
from PIL import Image,ImageFont,ImageDraw
# Keep these native routines active instead of the smaller R7 lifecycle stubs.
keep={0x102ac296,0x102abe60,0x102acd86,0x102abe3e,0x102ad64e,0x10483a6a,0x10483c6a,0x102ae070,0x102bd568,0x102bd540,0x102ef37c,0x102ef39c,0x102ef254,0x102ec828,0x102eb970,0x102f03c8,0x102ca09c,0x102ca0d4}
stub=t._stub
t._stub=lambda cam,a,f:None if a in keep else stub(cam,a,f)
app_setup()
t._stub=stub
for k in keep:assert k not in cam.services
path=M+0x15000
u.mem_write(path,br'A:\DCIM\100NZ30\DSC_0001.~OV'.ljust(32,b'\0'))
# Keep emulated card buffers and host stacks outside all mode-5 regions.
u.mem_map(0x78000000,0x100000)
u.mem_map(0x70000000,0x6800000)
for p in (0x60000000,0x68000000):u.mem_map(p,0x800000)
for i in range(11):put(0xc1f4add8+32*i,0xffffffff)
def opened():
    r=movie.stub_open();put(g(1),81);return r
t._stub(cam,0x102eb8b6,opened)
put(0xc1810ef0,0);movie.success=True
def zero():
    p,b,n=(g(i) for i in range(3));assert n<=0x1000000
    u.mem_write(p,bytes([b&255])*n);return p
t._stub(cam,0x1045148c,zero)
def hook(a,f):
    u.hook_add(UC_HOOK_CODE,lambda uc,pc,n,ctx:f(),begin=a,end=a)
t._stub(cam,0x102ebcac,lambda:1)
import io,av
streams={81:io.BytesIO(),82:io.BytesIO()}
def wr():
    fd,p,n=g(0),g(1),g(2)
    assert n<0x800000
    assert streams[fd].tell()+n<0x1000000
    streams[fd].write(read(p,n))
    return 1
def seek():
    assert g(2)==g(3)==0
    streams[g(0)].seek(g(2));return 1
def dup():
    put(g(1),82);return 1
for a,f in [(0x102eba5c,wr),(0x102ebc7e,seek),(0x102ebcd2,dup)]:t._stub(cam,a,f)
def post():
    if g(0)==0xc1f4a138:
        fs.append(g(1));return 1
    return posted()
fs=[]
t._stub(cam,0x10199cdc,post)
# Synthetic storage availability, file naming, 60 s budget and cluster alignment.
def names():
    assert getw(g(0)+24)[0]==0xc29087d8
    put(getw(g(0)+8)[0]+0x10,0x40000000,0,alignment)
    put(g(0)+12,1,60000);put(g(0)+0x18,path+64);put(path+68,path)
hook(0x102a1f56,names)
ack=[];responses=[]
# Suspend MOVSR at its wait, dispatch MOVFS on a separate stack and require
# the matching callback from the ROM before restoring the waiting CPU context.
def signal():
    if g(0)==0xc1f696d4:ack.append(g(1))
    return 1
pending=[]
def wait():
    if g(0)!=0xc1f696d4 or g(1) not in (0x10000,0x20000,0x80000):return wait_flag()
    assert fs==[{0x10000:1,0x20000:8,0x80000:32}[g(1)]] and not pending
    pending.append((u.context_save(),g(1),g(2)))
    u.reg_write(UC_ARM_REG_SP,0x78020000)
    u.reg_write(UC_ARM_REG_LR,0x102cacb3)
    return fs.pop()
def resume():
    saved,mask,ptr=pending.pop()
    responses.append(mask)
    assert ack.pop()==mask
    u.context_restore(saved)
    if ptr:put(ptr,mask)
    return 1
def entry(uc,a,n,c):
    if pending:uc.reg_write(UC_ARM_REG_LR,0x78000201)
u.hook_add(UC_HOOK_CODE,entry,begin=0x102cacb2,end=0x102cacb2)
u.mem_write(0x78000200,b'\x70\x47')
t._stub(cam,0x78000200,resume)
t._stub(cam,0x10199e12,wait)
t._stub(cam,0x10199e04,signal)
t._stub(cam,0x10199b08,lambda:1)
t._stub(cam,0x10483e1a,malloc)
t._stub(cam,0x1021b2a0,lambda:0)
for q0,count,size in [(0xc1f696f4,20,0x3f4),(0xc1f69720,20,0x70),(0xc1f68c6c,60,32),(0xc1f68c98,20,0x3f0)]:
    call(0x104839bc,q0,2,count,size)
call(0x102adc30)
call(0x102acbda)
def bank_setup():
    # PC fixture supplies the bases, C1.20 supplies the lengths and lookup table.
    regions=[]
    for idx,base in enumerate((0x60000000,0x6c000000,0x6c400000,0x70000000,0x71000000)):
        call(0x102abdb8,idx,1,M+0x150f0)
        size=getw(M+0x150f0)[0]
        assert size and (not regions or base>=sum(regions[-1]))
        call(0x102abe2e,idx,base,size)
        assert base+size<=0x78000000
        for entry in reg.values():
            a=entry[4]
            if a:assert base+size<=a or a+entry[1]<=base
        regions.append([base,size])
    return regions
