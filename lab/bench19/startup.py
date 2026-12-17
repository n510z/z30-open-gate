"""Run the C1.20 movie request and both transition branches using the loaded card.
The external sensor data below is a minimal virtual fixture, not a Z30 dump.
"""
from session import *
import timing,button,sequence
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
    u.mem_write(p,bytes((mode,0,rate,0,0,kind)))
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
    if g(0)==0xc239b088 and cam.r(UC_ARM_REG_LR)==0x101fc2d7:
        posted.append([g(1),hex(cam.r(UC_ARM_REG_LR))])
        return 1
    if g(0)==0xc236cd78:
        notify_power.append(g(1))
        return 1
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
# TRON scheduling boundary. The emulator only schedules the message that the
# firmware actually posted. A yield without posted work cannot change modes.
descriptor=0xc239b4c0
scheduled=[]
suspended=[]
passes=0
latency=0
emit_error=False
def sleep():
    global passes
    if g(0)!=2 or suspended:return 0
    passes+=1
    if not eventq or passes<=latency:return 0
    assert eventq in ([1],[32])
    bit=eventq.pop()
    suspended.append(u.context_save())
    scheduled.append([bit,passes,hex(cam.r(UC_ARM_REG_LR))])
    u.reg_write(UC_ARM_REG_SP,0x78210000)
    u.reg_write(UC_ARM_REG_LR,0x100eff0f)
    timing.fail=emit_error
    return bit
def restore():
    global passes,emit_error
    passes=0
    emit_error=timing.fail=False
    u.context_restore(suspended.pop())
    if scheduled[-1][0]==1:capture_boot()
    return 0
def enter(uc,pc,n,ctx):
    if suspended:uc.reg_write(UC_ARM_REG_LR,0x78000401)
u.mem_map(0x78200000,65536)
u.hook_add(UC_HOOK_CODE,enter,begin=0x100eff0e,end=0x100eff0e)
u.mem_write(0x78000400,b'\x70\x47')
t._stub(cam,0x78000400,restore)
t._stub(cam,0x1021994a,sleep)
def clear_trace():
    global passes
    passes=0
    assert not eventq and not suspended
    for seq in (timing.wire,flow,switches,results,messages,scheduled):seq.clear()
def windows():
    return [list(struct.unpack_from('<HH',b,13)) for b in timing.wire if len(b)==24 and b[:5]==stock[:5]]
posted=[]
descriptor_checks=[]
def submit_preview(rate,branch,area=0):
    # Model only the parent movie request, outer descriptor and a board
    # property. Let Nikon construct +24..+53 and publish the 0x94 bytes.
    info,request,prop=info_area,request_area,prop_area
    entry=0xc1880d2c+28*31
    old=read(entry,28)
    assert rate in (4,5) and area in range(4)
    u.mem_write(info,bytes(0x3000))
    put(info,1,1)
    u.mem_write(info+0x4d4,bytes((area,2,rate)))
    u.mem_write(request,bytes(0x94))
    put(request,branch*2,192,1152,192,1536,192,0)
    put(entry,31,0,prop)
    put(prop+0x58,1,0,0)
    posted.clear()
    try:
        assert call(0x101f4dfa,31)==prop
        # Poison fields individually written by 1007529c. A missed write
        # cannot match a correct zero-valued field by accident.
        u.mem_write(request+0x24,b'\xfe'*6)
        assert call(0x1007529c,info,0,request+0x24)==1
    finally:
        u.mem_write(entry,old)
    fields=read(request+0x24,6)
    assert fields==bytes((5,2,0,3*(area%2),0,rate)),fields
    assert call(0x100f6d54,info)==4
    u.mem_write(descriptor,b'\xa5'*0x94)
    assert call(0x101fc2ba,request)==1
    assert read(descriptor,0x94)==read(request,0x94)
    assert posted==[[4096,'0x101fc2d7']],posted
    descriptor_checks.append(dict(fields=fields.hex(),parent=read(info+0x4d4,3).hex(),
        publication=posted[0],branch=branch,bytes=0x94))
    return read(descriptor,0x94)
def preview(rate,branch,line=490):
    global snapshot
    clear_trace()
    input_data(rate,line)
    u.mem_write(ev,bytes(0xa0))
    put(ev+0x2c,1)
    snapshot=submit_preview(rate,branch)
    call(0x101fba44)
    assert eventq==[1]
    call(0x100eff0e,eventq.pop())
    assert results==[0,0] and switches==[branch] and windows()==[[308,3174]]
    assert read(statep+0x5f,1)[0]==read(0xc239bbe4,1)[0]==rate
    assert [b for a,b in flow if a=='row']==[12,13]
    clear_trace()
restores=[]
def check_sequence(wide):
    if not multiframe:return None
    raw,lens=multiframe
    assert read(data,len(raw))==raw and read(lengths,len(lens))==lens
    return sequence.audit(timing.wire,raw,lens,wide)
def observe_phase(v,restore=False):
    # Observation only. No sensor calls or writes here.
    original=snapshot[0x29]
    target=original if restore else 6-v
    rows=[12,13] if restore else [20,21]
    expected=[308,3174] if restore else [2,3780]
    assert results==[0,0,0] and switches==[2] and windows()==[expected],(results,switches,windows(),scheduled)
    assert len(scheduled)==1 and scheduled[0][:2]==[32,latency+1]
    assert messages==[bytes((5,0,original,0,0,2)).hex()] and read(descriptor,0x94)==snapshot
    assert read(data,24)==stock and read(lengths,2)==bytes([24,0])
    assert read(statep+0x5f,1)[0]==read(0xc239bbe4,1)[0]==target
    assert flow==[['rate',target]]*3+[['command',4],['command',5],['command',6]]+[['row',x] for x in rows],flow
    count=getw(statep+0xa0)[0]
    line=struct.unpack('<H',read(statep+0xa8,2))[0]
    assert line==490 and count==(5876 if target==5 else 4902)
    assert getw(enabled)[0]==(0 if restore else v)
    log=restores if restore else records
    log.append(dict(producer=descriptor_checks[-1],sequence=check_sequence(not restore),choice=v,input=original,rate=target,window=expected,rows=rows,events=flow.copy(),
        transfers=len(timing.wire),statuses=results.copy(),schedule=scheduled.copy(),line_parameter=line,
        lines_per_period=count,period_us=count*line//72,descriptor_unchanged=True))
    clear_trace()
def confirm_start(conf,record):
    v=getw(enabled)[0]
    assert v in (1,2) and conf[1]==4-v and getw(flags)[0]&1
    observe_phase(v)
    assert sizes(2)==list(record[:2])
# Cold producer uses 0x101fba44 before any valid preview. The service
# boundary models board operations and SPI setup. Power sequence, header
# check, event/dispatcher, transfer and sensor row selection are ROM code.
power=[]
board=[]
notify_power=[]
boot_calls=[]
cold_log=[]
multiframe=None
def capture_boot():
    cold_log.append(dict(producer=descriptor_checks[-1],sequence=check_sequence(False) if not any(results) else None,power=power.copy(),board=board.copy(),notifications=notify_power.copy(),
        invocations=boot_calls.copy(),scheduled=scheduled.copy(),events=flow.copy(),windows=windows(),
        statuses=results.copy(),mapped=messages.copy(),ready=getw(ev+0x2c)[0],
        rate=read(statep+0x5f,1)[0],cached=read(0xc239bbe4,1)[0],
        descriptor_unchanged=read(descriptor,0x94)==snapshot,transfers=len(timing.wire)))
    clear_trace()
def cold_input(rate,line=490,full_sequence=False):
    global snapshot,multiframe
    assert not boot_calls and not cold_log and not getw(ev+0x2c)[0]
    assert not read(statep,1)[0] and not getw(statep+0xa0)[0]
    clear_trace()
    input_data(rate,line)
    if full_sequence:
        multiframe=sequence.fixture(stock)
        u.mem_write(data,multiframe[0])
        u.mem_write(lengths,multiframe[1])
    u.mem_write(image+0xe0014,bytes((16,0)))
    snapshot=submit_preview(rate,0)
    def ready_write(uc,kind,a,n,val,ctx):
        power.append([hex(cam.r(UC_ARM_REG_PC)),n,val])
    u.hook_add(UC_HOOK_MEM_WRITE,ready_write,begin=ev+0x2c,end=ev+0x2f)
    for a in [0x101fba44,0x10113e6c,0x1013fe06,0x10113b36,0x101139bc,0x10117804]:
        hook(a,lambda a=a:boot_calls.append([hex(a),hex(cam.r(UC_ARM_REG_LR))]))
    for a in [
            0x10125f92,0x10125f9c,0x10125fb0,0x10125fc0,0x10125f52,
            0x101260f0,0x10126104,0x1012629e,0x10126290,0x10126028,
            0x10126034,0x101262ee,0x101262d4,0x101262c6,0x101262e2,
            0x10126014,0x10125ff6,0x1012610e,0x1019d7d6]:
        t._stub(cam,a,lambda a=a:board.append([hex(a),g(0)]) or 0)
