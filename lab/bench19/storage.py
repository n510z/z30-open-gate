"""Storage errors are injected only at the SD boundary of the ARM bench."""
import recovery as run, startup as sensor, worker as x, mux, schedule as z, button, movie
from session import *
assert not sys.flags.optimize
put(S+8,10)
x.cold()
# Use the native file OS adapter. Only the underlying SD open/close
# operation fails. Leave response words and all controller queues to ARM.
def open_sd():
    if fault=='open':return 0xffffffff
    return 81
def close_sd():
    assert g(0)==82
    events.append(('close',g(0)))
    return 1 if fault=='close' else 0
def open_log():
    name=read(g(0),32).split(b'\0')[0].decode('ascii')
    assert g(1)==S+0x478 and g(0)==g(1)+0x64
    events.append(('open',1,name))
def forbid_fd():
    assert fault!='open'
for a in (0x102eba5c,0x102ebcac,0x102ebc7e,0x102ebcd2,0x102eb8da):hook(a,forbid_fd)
assert sd_backend and not {0x102eb8b6,0x102eb8da}.intersection(cam.services)
hook(0x102eb8b6,open_log)
t._stub(cam,0x102ea01e,open_sd)
t._stub(cam,0x102ea032,close_sd)
def rejected(v):
    z.record_ui.configure(v+1)
    call(0x10476298,0,M+0x1b000)
    z.step(APP,16);z.step(z.C,1);event(z.R,1)
    assert queue==[(z.R,4096)] and not getw(clip)[0]
    assert getw(S,2)==(1,1) and getw(S+0x168,2)==(0,1) and not getw(0xc1810ef0)[0]
    z.step(z.C);event(z.E,1);z.step(z.C);z.step(APP)
    conf=list(struct.unpack('<BBHH2xIIB',read(enc+0x78,17)))
    record=list(getw(rec+0xe0,6))
    x.ready(conf,record)
    z.record_ui.first_frame(z.step);event(z.E,32)
    event(z.R,4096)
    assert state()[2]==[1,3] and queue==[(z.C,16384)]
    z.step(z.C,16384);event(z.E,2)
    # No codec output arrives. Normal periodic ticks until the native stop limit.
    for i in range(200):
        assert not x.work
        host_event(z.E,16)
    assert x.work==[2] and state()[1]==[2,1]
    x.stopping(lambda:None)
    z.step(z.C)
    z.step(APP,4096);z.step(z.C,2);z.step(APP);z.step(APP,8192)
    z.closedown()
    assert not any(getw(S+0x478+32,2)) and not getw(S+0x478+44)[0]
    assert len(events)==1 and events[0][0]=='open'
    assert not any(f.getvalue() for f in streams.values())
    assert not any(getw(S,5)) and getw(x.dev+68,2)==(0,0)
    assert all(not call(0x10483c6a,q,k) for q in (z.E+76,z.E+120) for k in (0,1))
    assert len(run.returned)==len(x.live)==9
    x.live.clear()
    u.mem_unmap(x.ring[0],x.memory.size)
    run.finish(v,'open',9,1)
    run.attempts[-1]['stop_ticks']=200
    return record
for v in (1,2):
    run.session.alignment=32768 if v==1 else 65536
    sensor.preview(3+v,v-1)
    menu.choose_profile(v)
    for kind in ('open','close'):
        run.prepare_attempt()
        fault=kind
        if kind=='open':record=rejected(v)
        else:
            _,record=z.start(v+1,0)
            mux.length=45
            mux.capture(v,record,expect_failure=True)
            run.finish(v,kind,mux.length,1)
        run.attempts[-1]['events']=events.copy()
        assert not any(getw(S,5)) and not getw(clip)[0] and not getw(running)[0]
        assert call(get,1,ctx)==v and not pending and not fs
        fault=''
        run.prepare_attempt()
        _,retry=z.start(v+1,0)
        assert retry==record and run.attempts[-1]['banks']==x.regions
        mux.length=48 if kind=='open' else 51
        mux.capture(v,retry)
        run.finish(v,'retry_'+kind,mux.length,0)
        run.attempts[-1]['events']=events.copy()
    menu.reset_profile()
(out/'storage.json').write_text(json.dumps(dict(build=build,attempts=run.attempts,clips=mux.clips,
    startup=sensor.records,restores=sensor.restores,scope='Emulated SD open/close failures. No physical camera.'),indent=2))
