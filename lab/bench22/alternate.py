"""Replay the healthy REC series from bench 21 with the R17 UI gate enabled."""
from panel import *
assert revision=='r17'
mux.out=mux.out/'alternate'
mux.out.mkdir(exist_ok=True)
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
(mux.out/'controls.json').write_text(json.dumps(dict(build=build,cycles=cycles,attempts=run.attempts,
    clips=mux.clips,boot=q.cold_log[0],starts=q.records,stops=q.restores),indent=2))
