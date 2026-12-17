"""Run the C1.20 movie request and both transition branches using the loaded card.
The external sensor data below is a minimal virtual fixture, not a Z30 dump.
"""
from session import *
import timing,button
statep=timing.state_ptr
image=drive.drive
data=image+0xe24c0
lengths=image+0xe36c0
p=0x7800d800
stock=struct.pack('<5B8xHH7x',129,0,0,12,33,308,3174)
wide=struct.pack('<5B8xHH7x',129,0,0,12,33,2,3780)
records=[]
flow=[]
for a in (0x10113604,0x101240c6,0x101243ec,0x10124400,0x102188f0):
    t._stub(cam,a,lambda:0)
t._stub(cam,0x10199eca,wait_flag)
hook(0x10139f44,lambda:flow.append(['command',g(0)]))
hook(0x1013ae1e,lambda:flow.append(['row',(g(0)-image-0x8d0)//80]))
hook(0x1013ee1e,lambda:flow.append(['rate',g(1)]))
def input_data(rate,line=490,packet=stock,kind=2,mode=5):
    u.mem_write(data,packet)
    put(lengths,len(packet))
    u.mem_write(p,bytes(96))
    u.mem_write(p,bytes((mode,0,rate,2,0,kind)))
    put(p+12,192,1536,192,1152,192,0)
    # Only these synthetic timing entries are available. The ROM selects the index.
    idx=call(0x1013ade4,6)
    for j in range(4):
        u.mem_write(image+0xe0180+idx*64+j*16,struct.pack('<8H',0,line,0,1,0,0,0,0))
def transition(rate,branch,line=490,fail=False):
    input_data(rate,line)
    before=read(p,96)
    flow.clear()
    timing.wire.clear()
    assert call(0x10117320,p)==0
    assert read(p,96)==before and read(statep,1)==bytes([6])
    first=read(statep+0x5f,1)[0]
    try:
        timing.fail=fail
        result=call(0x10117804,branch)
    finally:timing.fail=False
    assert read(data,24)==stock and getw(lengths)[0]==24 and read(p,96)==before
    packets=[b for b in timing.wire if len(b)==24 and b[:5]==stock[:5]]
    assert len(packets)==1,(packets,flow)
    window=struct.unpack_from('<HH',packets[0],13)
    rows=[b for a,b in flow if a=='row']
    assert flow.index(['command',4])<flow.index(['row',rows[0]])
    assert all(b==first for a,b in flow if a=='rate')
    cycles=struct.unpack('<H',read(statep+0xa8,2))[0]
    count=getw(statep+0xa0)[0]
    us=call(0x1013ed5e,statep)
    assert cycles==line and us==count*cycles//72
    return dict(input=rate,rate=first,branch=branch,rows=rows,window=list(window),
                period_us=us,lines_per_period=count,line_parameter=cycles,status=result,
                events=flow.copy(),transfers=len(timing.wire))
# The producers create their own 0x58-byte message on the ARM stack.
# Deliver their actual event value to the C1.20 dispatcher. No direct mode/row calls.
ev=0xc18a6300
eventq=[]
switches=[]
results=[]
messages=[]
def receive():
    if g(0)==0xc239baf0:
        eventq.append(g(1))
        return 0
    import worker
    return worker.notify()
t._stub(cam,0x10199cdc,receive)
for addr in (0x101b571a,0x1012f780,0x101f5204,0x101dca42,0x100efd22,0x101b57b4,
             0x101b57ea,0x10211ef0,0x101b57ac,0x10199e0a):
    t._stub(cam,addr,lambda:0)
hook(0x10117804,lambda:switches.append(g(0)))
hook(0x10117a9e,lambda:switches.append(2))
hook(0x100efa74,lambda:results.append(g(0)))
hook(0x10117320,lambda:messages.append(read(g(0),6).hex()))
def dispatch(rate,branch,alt,version='r9',normal=False):
    target=rate if normal else 9-rate
    input_data(rate)
    a=p+0x200
    # Synthetic external input. Only start condition 0x2c and descriptor are supplied.
    u.mem_write(ev,bytes(0xa0))
    put(ev+0x2c,1)
    u.mem_write(a,bytes(0x200))
    put(a,a+0x80,0,0)
    put(a+0x80,2*branch,192,1152,192,1536,192,0)
    u.mem_write(a+0xa4,bytes((5,2,0,2,0,rate)))
    before=read(a,0x180)
    assert not eventq
    for seq in (timing.wire,flow,switches,results,messages):seq.clear()
    producer=0x100f15a2 if alt else 0x100f0ed0
    assert call(producer,a,a+0x180)==0
    assert eventq==[32 if alt else 1] and messages==[bytes((5,0,rate,2,0,2)).hex()]
    mask=eventq.pop()
    assert flow==[['rate',rate if version=='r8' else target]] and not switches
    cached=read(0xc239bbe4,1)[0]
    call(0x100eff0e,mask)
    assert read(a,0x180)==before and not eventq and read(data,24)==stock
    assert results==([0,0,0] if alt else [0,0]) and switches==[2 if alt else branch]
    packets=[b for b in timing.wire if len(b)==24 and b[:5]==stock[:5]]
    assert len(packets)==1
    window=list(struct.unpack_from('<HH',packets[0],13))
    rows=[b for k,b in flow if k=='row']
    assert rows==([12,13] if normal else [20,21])
    assert window==([308,3174] if normal else [2,3780])
    assert flow.index(['command',4])<flow.index(['row',rows[0]])
    assert [b for k,b in flow if k=='rate']==[rate if version=='r8' else target,target,target]
    assert read(statep+0x5f,1)[0]==target
    cycles=struct.unpack('<H',read(statep+0xa8,2))[0]
    count=getw(statep+0xa0)[0]
    us=call(0x1013ed5e,statep)
    assert cycles==490 and us==count*cycles//72
    assert cached==(rate if version=='r8' else target)
    return dict(input=rate,rate=target,branch=branch,rows=rows,window=window,period_us=us,
        lines_per_period=count,line_parameter=cycles,status=results[-1],events=flow.copy(),
        transfers=len(timing.wire),producer=hex(producer),mask=mask,route=switches[0],
        cached=cached,statuses=results.copy(),message=messages[0])
def movie(conf,record):
    v=getw(enabled)[0]
    assert v in (1,2)
    assert not getw(flags)[0]&1
    requested=button.code+2
    assert requested==(4 if v==1 else 5)
    sample=dispatch(requested,len(records)%2,len(records)>=4)
    assert sample['status']==0 and sample['rate']==conf[1]+2==(5 if v==1 else 4)
    assert sample['window']==[2,3780] and sample['rows']==[20,21]
    assert sample['period_us']==(39989 if v==1 else 33360)
    assert sizes(2)==list(record[:2]) and getw(flags)[0]&1
    sample['choice']=v
    records.append(sample)
