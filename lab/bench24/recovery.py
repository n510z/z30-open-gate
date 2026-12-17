"""Inject device failures only at STOP. Compare two independently built SDK mods."""
from dma import *
import monitor
v=int(sys.argv[2])
case=sys.argv[3]
assert v in (1,2) and case in ('once','persistent','late','raw','tg')
assert revision=='r19'
mux.out=mux.out/case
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
cache=lambda:read(0xc18c74b0,1)[0]
def snap():
    z.idle()
    assert state()==[[0,0]]*4 and not fs and not pending and not x.live
    assert not any(getw(p)[0] for p in [enabled,running,clip,S,0xc26648b4,0xc26648d0])
    assert not wakes and not notices and not interrupts and getw(slot,2)==(0,0)
    assert read(outer,1)[0]==0 and read(root+0x13,2)==bytes(2)
    assert getw(0xc18dcf40,8)==(4000,2268,6,8,3976,2236,3976,2236)
    assert call(get,1,ctx)==v and read(q.descriptor,0x94)==q.snapshot
    bank_setup()
    return dict(cache=cache(),results=q.results.copy(),windows=q.windows(),pending=q.eventq.copy(),
        waits=q.passes,commits=[a['code'] for a in monitor.seq],choice=v,acks=responses_ui.copy())
def refuse():
    # A second listener must not even be registered while recovery is blocked.
    old=events_ui.copy()
    assert call(0x10230ccc,mem+0x1000,keys+1)==1
    assert events_ui==old and not getw(control+0xb40)[0]
    assert not call(setfn,1,3-v,ctx) and not call(setfn,2,0,ctx)
    assert call(get,1,ctx)==v
    return snap()
def prepare():
    start_trace()
    run.prepare_attempt()
    responses_ui.clear()
    events_ui.clear()
    record=start(v+1)
    task(3)
    assert responses_ui==[['0x4100027',0]] and cache()==8
    assert record[:2]==([3840,2560] if v==1 else [3216,2160])
    assert q.records[-1]['window']==[2,3780]
    return record
def stop(record,n):
    dma=snapshot_dma(v)
    callbacks=legacy()
    mux.length=n
    mux.capture(v,record)
    task(0)
    assert responses_ui==[['0x4100027',0],['0x4100028',0]]
    assert run.leases==run.freed and len(run.freed)==6 and len(run.returned)==n
    assert responses==[65536,131072,524288]
    assert [x[0] for x in run.buffers]==['0x10145b3a','0x1014696e','0x10145bae','0x101469e8']
    return dict(dma=dma,teardown=finish_dma(),snapshot=snap(),legacy=callbacks,frames=n,ui=events_ui.copy(),trace=trace.copy(),
        leases=run.leases.copy(),freed=run.freed.copy(),objects=b.objects.copy(),releases=b.releases.copy())
record=prepare()
inject=False
def faults():
    if inject:q.timing.fail=True
hook(0x100eff0e,faults)
if case=='once':q.emit_error=True
elif case=='persistent':inject=True
elif case=='late':q.latency=150
else:
    # Inject a stale physical shadow after the ROM has written its last
    # preview values. Preserve all three successful firmware replies.
    address=0x2006850c if case=='raw' else 0x2006123c
    stale=(3780<<16|5600) if case=='raw' else 3780
    target=(3174<<16|5600) if case=='raw' else 3174
    corrupted=[]
    def damage():
        if cam.r(UC_ARM_REG_LR)==0x100f0103 and len(corrupted)<2:
            assert getw(address)[0]==target
            put(address,stale)
            corrupted.append(hex(address))
    hook(0x100efa74,damage)
n=([36,48,60,36,36] if v==1 else [45,60,75,45,45])[('once','persistent','late','raw','tg').index(case)]
result=stop(record,n)
first=result['snapshot']
failure=[0,0,2]
success=[0,0,0]
normal=[308,3174]
checks={}
if case=='once':
    assert first['results']==failure+success and first['windows']==[normal,normal]
    assert first['cache']==4 and first['commits']==[8,4]
elif case=='persistent':
    assert first['results']==failure*2 and first['commits']==[8] and first['cache']==8
    checks['busy_bus']=refuse()
    assert q.results==failure*3 and q.windows()==[normal]*3 and cache()==8
    inject=False
    q.timing.fail=False
    # A new preview owner must not receive the old request.
    saved=read(q.descriptor,0x94)
    u.mem_write(q.descriptor+0x29,bytes([6-v]))
    assert call(0x10230ccc,mem+0x1000,keys+1)==1
    assert not interrupts and getw(slot,2)==(0,0) and cache()==8
    assert q.results==failure*3 and q.windows()==[normal]*3
    u.mem_write(q.descriptor,saved)
    checks['changed_descriptor']=snap()
elif case in ('raw','tg'):
    assert first['results']==success and first['commits']==[8] and first['cache']==8
    assert getw(address)[0]==stale and len(corrupted)==1
    checks['stale']=refuse()
    assert len(corrupted)==2 and q.results==success*2 and cache()==8
    assert getw(address)[0]==stale and q.windows()==[normal]*2
    checks['corrupted']=corrupted
else:
    assert first['waits']==100 and first['pending']==[32] and not first['windows']
    assert first['commits']==[8] and first['cache']==8
    checks['late']=refuse()
    # Mapper replies synchronously. Only the two task replies are pending.
    assert q.passes==100 and q.eventq==[32] and q.results==first['results']==[0] and not q.windows(),checks
    # Execute exactly the event already posted by C1.20 after the deadline.
    call(0x100eff0e,q.eventq.pop())
    assert q.results==success and q.windows()==[normal]
    q.latency=2
    checks['delivered']=snap()
if case!='once':
    # Press REC normally. Stop before servicing the resulting UI request
    # so that any native sensor retries can be distinguished from START.
    assert call(0x10230ccc,mem+0x1000,keys+1)==0
    assert cache()==4 and [a['code'] for a in monitor.seq]==[8,4]
    if case in ('raw','tg'):
        assert getw(address)[0]==target and q.results==success*3 and q.windows()==[normal]*3
    else:
        assert q.results==(success if case=='late' else failure*3+success)
        assert q.windows()==[normal]*(1 if case=='late' else 4)
    assert getw(slot,2)==(keys+1,0) and interrupts==[1]
    checks['admitted']=dict(cache=cache(),statuses=q.results.copy(),windows=q.windows())
    send=b.command
    def resume(api,reject=False):
        if reject or api!=0x101626aa:return send(api,reject)
        task(2)
        assert wakes=={1}
        drain()
    b.command=resume
result['isp']=monitor.finish(v)
q.clear_trace()
record=prepare()
n2=n+[3,6,9,3,3][('once','persistent','late','raw','tg').index(case)]
result['retry']=stop(record,n2)
run.finish(v,'repeat',n2,0)
assert len(q.records)==2 and len(q.restores)==1 and len(q.cold_log)==1
assert q.power==q.cold_log[0]['power'] and cache()==4
menu.reset_profile()
assert not q.eventq and not q.suspended
unchanged()
assert getw(0x2006850c)[0]==3174<<16|5600 and getw(0x2006123c)[0]==3174
report=dict(module=build['module'],revision=revision,menu=screen,profile=v,case=case,recording=result,
    checks=checks,clips=mux.clips,boot=q.cold_log[0],starts=q.records,stops=q.restores)
(mux.out/f'{case}-{v}.json').write_text(json.dumps(report,indent=2))
print('PASS',revision,v,case,checks.keys(),flush=True)
