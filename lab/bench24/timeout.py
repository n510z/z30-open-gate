"""A lost DMA completion must never allow reuse on the same boot."""
from dma import *
v=int(sys.argv[2])
assert v in (1,2)
mux.out=mux.out/'timeout'
mux.out.mkdir(exist_ok=True)
put(S+8,10)
x.cold()
run.session.alignment=65536
q.cold_input(3+v,full_sequence=True)
provision()
register()
q.latency=2
b.available=True
b.preview_first=v==1
screen=menu.choose_profile(v)
waits=[]
def timeout():
    if g(0)==0xc266365c and g(1)==0x6000000:
        assert g(3)==2000 and getw(handle)[0]==0x110000
        assert getw(enable)[0]&3==3
        waits.append([g(1),g(3),0])
        return 0
    return wait_flag()
t._stub(cam,0x10199eca,timeout)
start_trace()
run.prepare_attempt()
record=start(1+v)
task(3)
z.idle()
dma=snapshot_dma(v)
callbacks=legacy()
mux.length=36 if v==1 else 45
mux.capture(v,record)
task(0)
assert responses_ui==[['0x4100027',0],['0x4100028',0]]
assert waits==[[0x6000000,2000,0]]
run.finish(v,'timeout',mux.length,0)
teardown=finish_dma()
old=events_ui.copy()
for i in range(2):
    assert call(0x10230ccc,mem+0x1000,keys+1)==1
    assert not interrupts and events_ui==old and getw(slot,2)==(0,0)
    assert log==teardown
    idle_dma()
report=dict(module=build['module'],waits=waits,menu=screen,profile=v,frames=mux.length,legacy=callbacks,
    ui=events_ui,objects=b.objects,releases=b.releases,boot=q.cold_log[0],clips=mux.clips,
    starts=q.records,stops=q.restores,dma=dma,teardown=teardown,refusals=2)
(mux.out/f'timeout-{v}.json').write_text(json.dumps(report,indent=2))
print('PASS',v,'lost completion, STOP, two retried REC requests denied')
