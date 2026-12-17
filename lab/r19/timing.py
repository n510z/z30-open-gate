"""Synthetic CMOS command and exposure inputs. The ARM SPI transport runs through
byte-to-word expansion. Only the bus lock and hardware transfer are stubbed here.
The line period is a hypothesis, never a measured Z30 parameter.
"""
from native import *
wire=[]
fail=False
def send():
    ptr,_,n,m=getw(g(1),4)
    assert n==m<=192
    wire.append(bytes(struct.unpack('<%dH'%n,read(ptr,2*n))))
    return int(fail)
t._stub(cam,0x101d42f0,lambda:0)
t._stub(cam,0x100c611e,send)
state_ptr=0xc18e4ebc
msg=0xc239bbc0
def transfer(request,expected,error=False):
    global fail
    wire.clear()
    u.ctl_remove_cache(0x1019d868,0x1019d8e2)
    try:
        fail=error
        status=call(0x10139f44,4,request)
    finally:fail=False
    assert wire==[expected] and status==(2 if error else 0),(status,wire)
    return status
def probe(drive,v,code,kind=6,policy=0,tv=1152,error=False):
    global fail
    u.mem_write(state_ptr,bytes(0xc0))
    u.mem_write(state_ptr,bytes([kind]))
    put(state_ptr+0x10,192,tv)
    u.mem_write(state_ptr+0x5f,bytes([code,0]))
    u.mem_write(msg,bytes(64))
    put(msg+8,192,tv)
    u.mem_write(msg+0x24,bytes([code]))
    u.mem_write(msg+0x38,bytes([policy]))
    idx=call(0x1013ade4,kind)
    tab=drive+0xe0180+idx*64+16
    u.mem_write(tab,struct.pack('<8H',0,490,0,1,0,0,0,0))
    original=read(msg,64)
    wire.clear()
    try:
        fail=error
        ret=call(0x10117c30,msg)
    finally:fail=False
    assert read(msg,64)==original and getw(state_ptr+0x10,2)==(192,tv)
    eligible=kind==6 and not policy and code in (4,5) and v
    rate=(5 if v==1 else 4) if eligible else code
    assert read(state_ptr+0x5f,2)==bytes([rate,policy])
    assert ret==(2 if error else 0)
    assert len(wire)==(1 if error else 2)
    count=getw(state_ptr+0xa0)[0]
    line=struct.unpack('<H',read(state_ptr+0xa8,2))[0]
    us=call(0x1013ed5e,state_ptr)
    assert line==490 and us==count*line//72
    if kind==6 and not policy:
        assert us=={4:33360,5:39989,6:41704}[rate]
    return dict(input=code,rate=rate,kind=kind,policy=policy,tv=tv,count=count,
        line=line,period_us=us,status=ret,packets=[x.hex() for x in wire])
