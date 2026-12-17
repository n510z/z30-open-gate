"""Cooperative TRON event waits for UI, controller, recorder and encoder."""
from worker import *
import worker,record_ui
C=0xc1f68ea0
R=0xc1f690a0
E=encbox
UIFLAG=0xc290ed2c
RFLAG=0xc1f696d4
EFLAG=0xc1f68c54
tracked={UIFLAG:{1,2,4,8,16},RFLAG:{1,2,4,8},EFLAG:{1,4,8}}
ready_flags=set()
waiting={}
wire=[]
messages=[]
trace=[]
current=None
u.mem_map(0x78100000,0x20000)
def listen():
    assert g(0)==0 and g(3)==11
    wire.append((g(1),getw(g(2),11)))
    return 1
def broadcast():
    assert g(0)==0 and g(1) in wire[0][1],hex(g(1))
    messages.append((g(1),g(2)))
    return 1
t._stub(cam,0x104b8fd0,listen)
t._stub(cam,0x104b908e,broadcast)
call(0x102a1c6a,0x10286d0f)
assert wire==[(0x102a1bc5,tuple(range(0x43040100,0x4304010b)))]
def deliver():
    while messages:
        key,data=messages.pop(0)
        trace.append(['broadcast',hex(key),data])
        call(wire[0][0],key,data)
def signal_flag():
    pair=g(0),g(1)
    if pair[1] in tracked.get(pair[0],()):
        assert pair not in ready_flags,pair
        ready_flags.add(pair)
        trace.append(['signal',hex(pair[0]),pair[1]])
        return 1
    return signal()
def block_flag():
    pair=g(0),g(1)
    if pair[1] not in tracked.get(pair[0],()):return wait()
    assert current in (APP,C) and current not in waiting
    trace.append(['wait',hex(pair[0]),pair[1]])
    waiting[current]=(u.context_save(),cam.r(UC_ARM_REG_LR),g(2),pair)
    u.reg_write(UC_ARM_REG_LR,0x10020001)
    return 1
worker.wait=block_flag
worker.signal=signal_flag

def step(box,bits=None):
    global current
    assert not current
    current=box
    if bits is not None:
        assert (box,bits) in queue and box not in waiting,(box,bits,queue)
        queue.remove((box,bits))
        pc=mailbox[box]|1
        u.reg_write(UC_ARM_REG_SP,0x78110000 if box==APP else 0x78120000)
        u.reg_write(UC_ARM_REG_LR,0x10020001)
        for j in range(4):u.reg_write(UC_ARM_REG_R0+j,bits if not j else 0)
        trace.append(['enter',hex(box),bits])
    else:
        saved,pc,ptr,pair=waiting.pop(box)
        assert pair in ready_flags,(pair,ready_flags,queue)
        ready_flags.remove(pair)
        u.context_restore(saved)
        if ptr:put(ptr,pair[1])
        u.reg_write(UC_ARM_REG_R0,1)
        trace.append(['resume',hex(pair[0]),pair[1]])
    u.emu_start(pc,0x10020000,count=700000)
    assert cam.r(UC_ARM_REG_PC)==0x10020000
    current=None
    deliver()
def idle():
    assert not waiting and not ready_flags and not messages and not queue,(waiting,ready_flags,queue)
def start(stock,q):
    idle()
    record_ui.configure(stock,q)
    call(0x10476298,0,M+0x1b000)
    step(APP,16)
    assert requested(ctrl)==[0,stock,q]
    step(C,1)
    assert read(ctrl,120)==read(rec,120)
    event(R,1)
    step(C)
    assert read(ctrl,120)==read(enc,120)
    event(E,1)
    step(C)
    step(APP)
    idle()
    assert [k[0] for k in state()]==[1,1,1,1]
    conf=list(struct.unpack('<BBHH2xIIB',read(enc+0x78,17)))
    record=list(getw(rec+0xe0,6))
    worker.ready(conf,record)
    record_ui.first_frame(step)
    event(E,32)
    assert history==[[1,3],[8,4]]
    return conf,record
drive.start_ui=start

def request():
    call(0x1047629c)
    step(APP,32)
    step(C,2)
    event(E,2)
    assert state()[1]==[1,1]
# Host does not model the ancillary image, clock and catalogue services.
for a in [0x10287ed6,0x10287e54,0x1028ff4a]:t._stub(cam,a,lambda:0)
def closedown(rejected=False):
    p=0x7800d000
    u.mem_write(p,bytes(36))
    call(0x104762a0,p)
    step(APP,64)
    step(C,4)
    event(R,2)
    host_event(R,256)
    step(C)
    step(APP)
    step(C,8)
    event(R,4)
    step(C)
    step(APP)
    assert not getw(S)[0] and not getw(clip)[0] and (not responses if rejected else responses[-1]==524288)
    call(0x104762a4)
    step(APP,128)
    step(C,4) # Already closed. Controller acknowledges without a second drain.
    step(APP)
    step(C,16)
    event(E,4)
    while (E,256) in queue:event(E,256)
    if rejected:assert not worker.history and not worker.work and not worker.suspended
    else:worker.retired()
    step(C)
    event(R,8)
    step(C)
    step(APP)
    idle()
    assert state()==[[0,0]]*4
    bank_setup()
def shutdown(frames,elapsed,completion,requested_frames):
    assert getw(stats+8,2)==(frames,frames)
    assert abs(getw(stats+60)[0]-elapsed)<=1 and getw(stats+0x64)[0]==requested_frames
    assert state()[1][0]==2
    completion()
    step(C)
    step(APP)
    assert state()[3][0]==2
    closedown()
