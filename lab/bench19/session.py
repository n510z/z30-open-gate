"""Run the C1.20 recorder, MOVFS and MOV writer in the R16 ARM lab.
Only local emulation. The virtual card receives the firmware's separate header and media writes.
"""
from pathlib import Path
import sys
out=Path(__file__).resolve().parent
sys.path.extend(str(out.parent/directory) for directory in ('bench8','r16'))
from button import *
import menu,movie,drive,evidence,control
import numpy as np
from PIL import Image,ImageFont,ImageDraw
# Keep these native routines active instead of the smaller R16 lifecycle stubs.
keep={0x10285d7e,0x10290392,0x1028fd4a,0x10285994,0x102853fe,0x102a1ec4,0x1028f402,0x1028f534,0x1028f504,0x102ac296,0x102abe60,0x102acd86,0x102abe3e,0x102ad64e,0x10483a6a,0x10483c6a,0x102ae070,0x102bd568,0x102bd540,0x102ef37c,0x102ef39c,0x102ef254,0x102ec828,0x102eb970,0x102f03c8,0x102ca09c,0x102ca0d4}
sd_backend=Path(sys.argv[0]).name=='storage.py'
if sd_backend:keep.update([0x102eb8b6,0x102eb8da])
def mode5():
    p=M+0xe000
    put(p,5,0,0)
    reg.clear()
    assert call(0x10140f3e,p)==1
    assert getw(0xc2664874,3)==(5,0,0)
    for k in (16,17,27,29,44,45,46,47,48,49,51,52):
        assert getw(pool_base+k*0x2f70,3)==(reg[k][4],reg[k][1],reg[k][2])
        assert getw(0xc2664734+k*4)[0]==reg[k][4]
control.register=mode5
stub=t._stub
t._stub=lambda cam,a,f:None if a in keep else stub(cam,a,f)
app_setup()
t._stub=stub
for k in keep:assert k not in cam.services
path=M+0x15000
u.mem_write(path,br'A:\DCIM\100NZ30\DSC_0001.~OV'.ljust(32,b'\0'))
# Private stack and message space outside the native pools.
u.mem_map(0x78000000,0x100000)
# Private ISP request map, disjoint from the codec task page allocator,
# TRON stacks and the sensor scheduler stack. Guard gaps are unmapped.
info_area,request_area,prop_area,job_area=0x78300000,0x78304000,0x78306000,0x78308000
for ptr,size in ((info_area,0x3000),(request_area,4096),(prop_area,4096),(job_area,4096)):
    u.mem_map(ptr,size)
# Board ID/revision input used by Nikon RAWRS, zero fixture as in bench16.
if not any(a<=0x4280000<=b for a,b,_ in u.mem_regions()):u.mem_map(0x4280000,4096)

pool_ids=(46,47,52,51,48,49)
assert reg[46][1]==0xc000000 and reg[16][4]<=reg[46][4] and sum(reg[46][j] for j in (4,1))<=reg[16][4]+reg[16][1]
stream_base=reg[46][4]
# Only the used prefix of the bitstream is backed, to avoid reserved emulated IO.
a=stream_base&~4095
u.mem_map(a,0x801000)
a=reg[47][4]&~4095
u.mem_map(a,((reg[49][4]+reg[49][1]+4095)&~4095)-a)
for i in range(11):put(0xc1f4add8+32*i,0xffffffff)
def opened():
    r=movie.stub_open()
    if r:put(g(1),81)
    return r
if not sd_backend:t._stub(cam,0x102eb8b6,opened)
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
# Profile initialization and the standard time ceiling are ROM code.
call(0x102901a0)
assert getw(0xc18c9de0,2)==(1,7501000)
assert call(0x10290392)==7501000
# Simulate the catalogue service only. File count comes from the native
# card/profile check. Do not change the request passed to the recorder.
def names():
    count=getw(g(0)+8)[0]
    assert count in (1,8)
    tab=g(0)+0x18
    assert tab==0xc29087d8
    put(tab,count)
    for i in range(count):
        item=path+32*i
        u.mem_write(item,(fr'A:\DCIM\100NZ30\DSC_{1+i:04d}.~OV').encode('ascii').ljust(32,b'\0'))
        put(tab+4+4*i,item)
    return 1
t._stub(cam,0x1028fd4a,names)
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
banks=0xc1f68bf8
allocations=0xc290ec74
def bank_setup():
    assert not any(getw(banks,10))
    assert not any(getw(allocations,40))
    return []
def native_banks():
    result=[]
    for i,k in enumerate(pool_ids):
        ok,base,size,key,handle=getw(allocations+20*i,5)
        assert ok==1 and key==k and handle
        start,length=getw(getw(handle+4)[0],2)
        assert base==start and length>=size
        assert reg[k][4]<=base and base+length<=reg[k][4]+reg[k][1]
        if i<5:assert getw(banks+8*i,2)==(base,size)
        result.append((base,length))
    for a,b in zip(sorted(result),sorted(result)[1:]):assert sum(a)<=b[0]
    return result
