"""Open Gate REC with changing free space. No controller or sensor start on rejection."""
import recovery as run, startup as sensor, worker, schedule as z, mux, record_ui as ui
from session import *
v=int(sys.argv[1])
assert not sys.flags.optimize and v in (1,2)
put(S+8,10)
worker.cold()
run.session.alignment=65536
sensor.cold_input(3+v,full_sequence=True)
menu.choose_profile(v)
run.prepare_attempt()
ui.large_files=False
ui.configure(v+1)
starts=[]
hook(0x102a1190,lambda:starts.append(hex(cam.r(UC_ARM_REG_LR))))
cases=[]
for space in (0,4096):
    ui.blocks=space
    z.idle()
    z.trace.clear()
    call(0x10476298,0,M+0x1b000)
    z.step(APP,16)
    assert queue==[(APP,16384)] and ui.decisions[-1]['status']==[0,16]
    assert ui.decisions[-1]['limit']==0 and ui.lookups[-1]==space
    z.step(APP,16384)
    assert state()==[[0,0]]*3+[[2,0]]
    p=0x7800d000
    u.mem_write(p,bytes(36))
    call(0x104762a0,p)
    z.step(APP,64)
    call(0x104762a4)
    z.step(APP,128)
    z.idle()
    assert state()==[[0,0]]*4 and call(get,1,ctx)==v
    assert not any((starts,run.leases,run.buffers,ui.kicks,sensor.boot_calls,sensor.eventq,
                    sensor.windows(),events,responses,worker.history,worker.work))
    assert not any(getw(a)[0] for a in (enabled,clip,running,0xc26648b4,0xc26648d0,sensor.ev+0x2c))
    cases.append(dict(ui=ui.decisions[-1],trace=z.trace.copy(),state=state(),files=events.copy()))
# Keep the menu, preview and controller state. Change only free-block telemetry.
ui.blocks=32768
z.trace.clear()
conf,record=z.start(v+1,0)
assert len(starts)==1 and len(sensor.boot_calls)==6 and len(ui.kicks)==1
assert ui.decisions[-1]['status']==[1,0] and ui.decisions[-1]['limit']==30000
mux.out=out/'capacity'
mux.out.mkdir(exist_ok=True)
mux.length=60
mux.capture(v,record)
run.finish(v,'low_space_retry',mux.length,0)
assert len(mux.clips)==1 and call(get,1,ctx)==v
menu.reset_profile()
(out/f'capacity-{v}.json').write_text(json.dumps(dict(module=build['module'],profile=v,denied=cases,
    retry=run.attempts[0],boot=sensor.cold_log[0],clip=mux.clips[0]),indent=2))
print('PASS native free-space checks, same-profile retry',v)
