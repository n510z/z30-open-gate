"""Drive the C1.20 UI task, including its two asynchronous completion callbacks."""
from pathlib import Path
import sys
dst=Path(__file__).resolve().parent
sys.path.insert(0,str(dst.parent/'bench20'))
import lifecycle as b
from lifecycle import *
if sys.flags.optimize:raise RuntimeError('Assertions required')
mux.out=dst
outer=0xc23a4f64
slot=0xc23a5504+39*4
control=0xc23a576c
keys=mem+0x9000
events_ui=[]
interrupts=[]
responses_ui=[]
def receive_ui():
    if g(0)==0xc23a6310:
        assert g(1)==32768
        interrupts.append(1)
        return 1
    if g(0)==0xc2a179e4:
        assert g(1)==1 and cam.r(UC_ARM_REG_LR)==0x10211271
        events_ui.append(['external',hex(g(0)),1])
        return 1
    return receive()
t._stub(cam,0x10199cdc,receive_ui)
# Backing storage for the four UI masks. No stubs for 10062ce4 or 10062acc.
for i in range(4):put(0xc18a74a0+8*i,256,mem+0xa000+32*i)
u.mem_write(0xc23a4f28,b'\x02')
u.mem_write(0xc23a4f3c,b'\x01')
# Host listener just returns after observing the response.
u.mem_write(keys,b'\x70\x47\x70\x47')
def observed():
    response=[hex(g(0)),getw(g(1))[0]]
    responses_ui.append(response)
    events_ui.append(['response',*response])
hook(keys,observed)
def mark(fn):
    if fn==0x1023288a:events_ui.append(['transition',read(outer,1)[0],g(0)])
    elif fn==0x102272e6:events_ui.append(['notify',hex(g(0)),read(g(1),1)[0]])
    elif fn in (0x101626aa,0x101626e4,0x101626f6):
        if g(1)==0x102272e7:events_ui.append(['request',hex(fn),hex(cam.r(UC_ARM_REG_LR))])
    else:events_ui.append(['task',hex(fn),read(outer,1)[0]])
for fn in (0x1023288a,0x102272e6,0x101626aa,0x101626e4,0x101626f6,0x1022e102,0x1022618e,0x1022e16a,0x102260c6,0x10225fa2):
    hook(fn,lambda fn=fn:mark(fn))
for fn in (0x10061a36,0x10061930,0x100619b0,0x10061aa6,0x10230ccc,0x10230d06,0x102272e6,
           0x10228544,0x10062ce4,0x10062acc,0x10062a6a,0x1023391a,0x101626f6):
    assert fn not in cam.services
def task(state_expected):
    assert interrupts==[1] and getw(control+0xb40)[0]==1,(interrupts,events_ui)
    interrupts.clear()
    call(0x10061a36)
    assert not interrupts and not getw(control+0xb40)[0]
    assert read(outer,1)[0]==state_expected,(events_ui,read(outer,1))
def press(fn,index):
    assert not interrupts and getw(slot,2)==(0,0)
    assert call(fn,mem+0x1000,keys+1)==0
    assert getw(slot+index*4)[0]==keys+1
    # While the request is still queued, the callback slot must not be replaced.
    assert call(fn,mem+0x1000,keys+3)==1
    assert getw(slot+index*4)[0]==keys+1 and interrupts==[1] and getw(control+0xb40)[0]==1
    events_ui.append(['duplicate_rejected',hex(fn),index])
def command_ui(api,reject=False):
    if reject:
        # Retain the negative tests of the inner interface from bench 20.
        return command(api,True)
    assert not wakes and not getw(box+12)[0]
    if api==0x101626aa:
        assert not read(outer,1)[0]
        assert call(0x10230d06,mem+0x1000,keys+1)==1
        assert not interrupts and getw(slot,2)==(0,0)
        events_ui.append(['idle_stop_rejected','0x10230d06',1])
        press(0x10230ccc,0)
        task(2)
    elif api==0x101626e4:
        assert responses_ui==[['0x4100027',0]]
        press(0x10230d06,1)
        task(5)
    else:
        assert api==0x101626f6
        # The C1.20 stop acknowledgment triggers the close request itself.
        task(6)
    assert wakes=={1} and getw(box+12)[0]==1
    drain()
b.command=command_ui
b.objects=[]
b.releases=[]
put(S+8,10)
x.cold()
run.session.alignment=65536
q.cold_input(4,full_sequence=True)
q.latency=2
cycles=[]
for v,n in [(1,36),(2,45),(1,54),(2,66)]:
    events_ui.clear()
    responses_ui.clear()
    b.available=True
    b.preview_first=len(cycles)<2
    screen=menu.choose_profile(v)
    run.prepare_attempt()
    record=start(2)
    task(3)
    assert responses_ui==[['0x4100027',0]] and getw(slot,2)==(0,0)
    z.idle()
    callbacks=legacy()
    mux.length=n
    mux.capture(v,record)
    task(0)
    assert responses_ui==[['0x4100027',0],['0x4100028',0]]
    assert getw(slot,2)==(0,0) and not wakes and not notices
    run.finish(v,'UI',n,0)
    cycles.append(dict(ui=events_ui.copy(),trace=trace.copy(),profile=v,menu=screen,frames=n,legacy=callbacks,
                       releases=b.releases.copy(),objects=b.objects.copy()))
    menu.reset_profile()
assert len(q.cold_log)==1 and q.power==q.cold_log[0]['power'] and not q.eventq
(dst/'controls.json').write_text(json.dumps(dict(build=build,cycles=cycles,attempts=run.attempts,
    clips=mux.clips,boot=q.cold_log[0],starts=q.records,stops=q.restores),indent=2))
