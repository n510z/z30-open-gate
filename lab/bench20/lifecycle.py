"""C1.20 movie control queue and image completion. Virtual devices only."""
import sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'bench19'))
import recovery as run, startup as q, worker as x, schedule as z, record_ui as ui, mux
from session import *
from legacy import legacy
assert not sys.flags.optimize
mux.out=here
root=0xc18a6810
packet=0xc239dda8
box=0xc239c324
mem=0x78400000
u.mem_map(mem,0x10000)
put(box,mem,92,32,0,0)
# One 0x2d48 movie info object and no optional attachments in this fixture.
put(0xc2664680,0x2d48,0)
wakes=set()
notices=[]
trace=[]
def receive():
    if g(0)==0xc239c2f0:
        assert g(1)==1
        wakes.add(1)
        return 1
    if g(0)==0xc23a480c:
        assert g(1)==1
        return 1
    if g(0)==0xc2351374:
        assert g(1)==131072 and cam.r(UC_ARM_REG_LR)==0x10220031
        trace.append(['external',hex(cam.r(UC_ARM_REG_LR)),g(1)])
        return 1
    return q.receive()
t._stub(cam,0x10199cdc,receive)
t._stub(cam,0x10199bc6,lambda:1)
t._stub(cam,0x1021cd76,lambda:1)
def notice():
    if g(0) in range(0x4170000,0x4170004):
        notices.append((g(0),g(1)))
        trace.append(['event',hex(g(0)),g(1)])
    return 1
t._stub(cam,0x1028f66a,notice)
def drain():
    for _ in range(8):
        if not wakes:break
        call(0x101520d6,wakes.pop())
    assert not wakes and getw(box+12)[0]==0
def command(api,reject=False):
    put(mem+0x1000,0)
    assert not wakes and not getw(box+12)[0]
    result=call(api,mem+0x1000,0)
    trace.append(['api',hex(api),result])
    assert result==int(reject)
    if reject:
        assert not wakes and not getw(box+12)[0]
        return
    assert getw(box+12)[0]==1 and wakes=={1}
    drain()
def relay():
    while notices:
        call(0x1015a93c,*notices.pop(0))
        drain()
def monitor(a):
    if a in (0x10141b38,0x10143cc2,0x10146c10):
        releases.append([hex(a),g(0)])
    if a in (0x10156366,0x10156b44):
        assert mem<=g(0)<mem+92*32 and getw(g(0))[0]==a+1
        trace.append(['callback',hex(a),read(g(0)+8,2).hex()])
    else:
        trace.append(['call',hex(a),hex(cam.r(UC_ARM_REG_LR))])
for a in (0x10156366,0x10156b44,0x10155fa2,0x10143bb0,0x10143c10,0x101418b6,
          0x10141b38,0x10143cc2,0x10476298,0x1047629c,0x104762a0,0x104762a4,
          0x10146bde,0x10146c10,0x1021d946,0x101639b2,0x10156968,0x1015df9e):
    assert a not in cam.services
    hook(a,lambda a=a:monitor(a))
def cleanup_check(fn):
    if cam.r(UC_ARM_REG_LR)==0x10220fc5:
        assert fn==0x101469e8 and not getw(0xc26648d0)[0]
        trace.append(['empty_ring',hex(fn),0])
    else:old_check(fn)
old_check=run.record_call
run.record_call=cleanup_check
def start(stock):
    global info_snapshot
    z.idle()
    trace.clear()
    releases.clear()
    objects.clear()
    assert not getw(root+0x108)[0] and not read(root+0x13,1)[0]
    # Device settings input; deliberately poison the former direct request.
    ui.configure(stock)
    u.mem_write(M+0x1b000,b'\xee'*0x90)
    assert read(info_area+0x4d5,2)==bytes((2,stock+2))
    u.mem_write(info_area+0x4d7,bytes((stock+2,1)))
    info_snapshot=read(info_area,0x2d48)
    ui.info_area=mem+0x4000
    u.mem_write(ui.info_area,info_snapshot)
    put(job_area+0x144,info_area)
    command(0x101626f6,True)
    command(0x101626aa)
    command(0x101626aa,True)
    assert call(0x101626c8,mem+0x1000)==1
    assert read(root+0x13,2)==b'\x01\x00'
    u.mem_write(root+3,bytes([6]))
    pending_preview(True)
    assert getw(root+0x124)[0]==1
    call(0x101607de,0x4190012,job_area)
    assert wakes and getw(box+12)[0]==1
    drain()
    assert getw(0xc2908aa8)[0]==packet and queue==[(APP,16)]
    assert read(packet+5,5)==bytes((2,stock+2,stock+2,0,1))
    assert getw(root+0x108)[0]!=info_area and read(getw(root+0x108)[0]+0x4d5,4)==info_snapshot[0x4d5:0x4d9]
    objects.extend([getw(packet)[0],getw(root+0x108)[0]])
    assert all(objects) and len(set(objects))==2 and info_area not in objects
    assert read(root+0x13,1)[0]==2
    z.step(APP,16)
    assert requested(ctrl)==[0,stock,0]
    z.step(z.C,1)
    assert read(ctrl,120)==read(rec,120)
    event(z.R,1)
    z.step(z.C)
    assert read(ctrl,120)==read(enc,120)
    event(z.E,1)
    z.step(z.C)
    z.step(APP)
    relay()
    z.idle()
    assert read(root+0x13,1)[0]==3 and getw(root+0x118)[0]==0
    assert [k[0] for k in state()]==[1,1,1,1]
    conf=list(struct.unpack('<BBHH2xIIB',read(enc+0x78,17)))
    record=list(getw(rec+0xe0,6))
    x.ready(conf,record)
    ui.first_frame(z.step)
    event(z.E,32)
    assert x.history==[[1,3],[8,4]]
    return record
def request():
    command(0x101626aa,True)
    assert call(0x101626c8,mem+0x1000)==0
    command(0x101626e4)
    assert queue==[(APP,32)] and read(root+0x13,1)[0]==4
    z.step(APP,32)
    z.step(z.C,2)
    event(z.E,2)
    assert state()[1]==[1,1]
z.request=request
images=0xc235150c
def render():
    assert g(0)==mem+0x3018 and g(1)==0xc239de38
    trace.append(['render',hex(g(0)),hex(g(1))])
    return 1
t._stub(cam,0x1009f884,render)
t._stub(cam,0x100765a4,lambda:0)
t._stub(cam,0x100771e4,lambda:0)
def pending_preview(starting=False):
    assert not getw(root+0x88)[0]
    put(job_area+12,1)
    put(job_area+0x270,int(starting))
    put(root+0x88,job_area)
    assert call(0x1015df9e,ui.info_area,0)==18
    assert not getw(root+0x88)[0]
def close():
    relay()
    assert read(root+0x13,1)[0]==5
    command(0x101626f6)
    assert read(root+0x13,1)[0]==6
    for mask in (1,2,8,16):
        call(0x10156b62,mask)
        assert not wakes and not queue
    call(0x10156b62,4)
    drain()
    assert queue==[(0xc2351340,1048576)]
    task=getw(0xc1885f78)[0]
    assert task==0xc239de38
    objects.append(getw(root+0x104)[0])
    assert objects[-1] and not getw(images+8)[0]
    if available:
        put(mem+0x2000,0,mem+0x3000)
        assert call(0x101884be,images,mem+0x2000)
    call(0x1021d9e2,queue.pop()[1])
    drain()
    assert not getw(images+8)[0] and not getw(0xc1885f78)[0]
    assert getw(task+40)[0]==int(available)
    assert queue==[(APP,64 if available else 128)]
    z.step(APP,64 if available else 128)
    z.step(z.C,4)
    event(z.R,2)
    host_event(z.R,256)
    z.step(z.C)
    z.step(APP)
    if available:
        z.step(z.C,8)
        event(z.R,4)
        z.step(z.C)
        z.step(APP)
        assert not getw(S)[0] and not getw(clip)[0] and responses[-1]==524288
        relay()
        assert queue==[(APP,128)] and read(root+0x13,1)[0]==7
        z.step(APP,128)
        z.step(z.C,4)
        z.step(APP)
    z.step(z.C,16)
    event(z.E,4)
    while (z.E,256) in queue:event(z.E,256)
    x.retired()
    z.step(z.C)
    event(z.R,8)
    z.step(z.C)
    z.step(APP)
    assert notices==[(0x4170003,0)] and read(root+0x13,1)[0]==7
    if preview_first:pending_preview()
    else:relay()
    mask=getw(root+0x118)[0]
    assert mask==(16 if preview_first else 32)
    assert len(releases)==1 and not wakes and read(root+0x13,1)[0]==7
    trace.append(['half_closed',hex(mask),len(releases)])
    if preview_first:relay()
    else:
        pending_preview()
        drain()
    z.idle()
    assert state()==[[0,0]]*4
    assert getw(root+0x104,6)==(0,)*6 and read(root+0x13,2)==bytes(2)
    assert releases==[['0x10141b38',objects[0]],['0x10146c10',objects[2]],['0x10143cc2',objects[1]]],(objects,releases)
    bank_setup()
z.closedown=close
if __name__=='__main__':
    put(S+8,10)
    x.cold()
    run.session.alignment=65536
    v=int(sys.argv[1])
    assert v in (1,2)
    q.cold_input(3+v,full_sequence=True)
    screen=menu.choose_profile(v)
    q.latency=2
    cycles=[]
    objects=[]
    releases=[]
    for available,n in ((False,48 if v==1 else 60),(True,60 if v==1 else 75),(True,54 if v==1 else 66)):
        preview_first=len(cycles)==1
        run.prepare_attempt()
        record=start(v+1)
        callbacks=legacy()
        mux.length=n
        mux.capture(v,record,expect_failure=not available)
        run.finish(v,'cached' if available else 'empty',n,int(not available))
        assert read(info_area,0x2d48)==info_snapshot
        cycles.append(dict(trace=trace.copy(),objects=objects.copy(),releases=releases.copy(),callbacks=callbacks,
            record=record,available=available,frames=n))
    menu.reset_profile()
    assert len(q.cold_log)==1 and len(q.records)==len(q.restores)==3
    assert q.power==q.cold_log[0]['power'] and not q.eventq
    (here/f'cycles-{v}.json').write_text(json.dumps(dict(build=build,menu=screen,cycles=cycles,attempts=run.attempts,
        clips=mux.clips,boot=q.cold_log[0],starts=q.records,stops=q.restores),indent=2))
