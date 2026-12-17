"""Failure at the TRON readiness boundary of the RAWRS virtual controller."""
import schedule as z, startup as q, worker as x, button, mux
from session import *
assert not sys.flags.optimize
v=int(sys.argv[1])
assert v in (1,2)
z.session.alignment=32768
put(S+8,10)
x.cold()
q.preview(3+v,0)
menu.choose_profile(v)
waits=[]
commits=[]
def wait_isp():
    if g(0)==0xc266365c:
        assert g(1)==0x200000 and g(3)==2000
        ready=len(waits) not in (0,2,6)
        waits.append([read(0xc18c74b0,1)[0],int(ready)])
        if not ready:return 0
    return wait_flag()
def commit(uc,kind,a,n,val,ctx):
    assert n==4 and val==4
    commits.append([len(waits),read(0xc18c74b0,1)[0],getw(0x20069ed4)[0]])
u.hook_add(UC_HOOK_MEM_WRITE,commit,begin=0x20068100,end=0x20068103)
t._stub(cam,0x10199eca,wait_isp)
clears=[]
# GCC may tail-call the Nikon reset helper from retire(). Inspect the
# immediately preceding basic block instead of assuming a generated LR.
from unicorn import UC_HOOK_BLOCK
last_block=None
def reached(uc,address,size,user):
    global last_block
    if address==0x102ca11e:
        clears.append([hex(last_block),*getw(S,6)])
    last_block=address
u.hook_add(UC_HOOK_BLOCK,reached)
button.code=v+1;button.quality=0
call(0x10476298,0,M+0x1b000)
z.step(APP,16);z.step(z.C,1)
assert queue==[(z.C,16384)] and not commits
z.step(APP)
z.step(z.C,16384);event(z.E,2);z.step(z.C)
z.step(APP,4096);z.step(z.C,2);z.step(APP);z.step(APP,8192)
z.closedown(rejected=True)
assert waits==[[0,0]] and not events and not responses and not commits
assert z.trace[-3]==['broadcast','0x43040104',1]
assert q.windows()==[[2,3780],[308,3174]] and not any(getw(k)[0] for k in
    [enabled,clip,running,0xc26648b4,0xc26648d0,0xc18c74b0])
assert len(clears)==1 and clears[0][1:]==[0,0,10,1,1,0] and not any(getw(S,6))
assert 0xd0110000<=int(clears[0][0],16)<0xd0110000+(kit/'Z30/MODS/OG.PAT').stat().st_size
q.clear_trace()
mux.out=out/'waits'
mux.out.mkdir(exist_ok=True)
rh=2688 if v==1 else 2268
for i in range(2):
    for seq in responses,events,ack,x.history,z.trace:seq.clear()
    for f in streams.values():f.seek(0);f.truncate()
    _,record=z.start(v+1,0)
    assert commits==([[2,8,rh]] if not i else [[2,8,rh],[4,4,794],[5,8,rh]])
    mux.length=45 if not i else 60
    mux.capture(v,record)
    q.observe_phase(v,True)
    assert state()==[[0,0]]*4 and not queue and not getw(running)[0]
    if not i:
        # The file closed. The scaler did not acknowledge the return to preview.
        assert commits==[[2,8,rh]] and read(0xc18c74b0,1)==b'\x08'
        assert not call(setfn,1,0,ctx) and not call(setfn,2,0,ctx)
        assert call(get,1,ctx)==v
assert waits==[[0,0],[0,1],[8,0],[8,1],[4,1],[8,1]]
assert commits==[[2,8,rh],[4,4,794],[5,8,rh],[6,4,794]]
# An earlier storage error must not be hidden by cleanup, even if
# the status has exactly the same value as in the empty statistics case.
assert not any(getw(S,6))
put(S+12,1,1)
old=len(clears)
for seq in responses,events,ack,x.history,z.trace:seq.clear()
call(0x10476298,0,M+0x1b000)
z.step(APP,16);z.step(z.C,1)
assert queue==[(z.C,16384)]
z.step(APP);z.step(z.C,16384);event(z.E,2);z.step(z.C)
z.step(APP,4096);z.step(z.C,2);z.step(APP);z.step(APP,8192)
z.closedown(rejected=True)
assert not events and not responses and len(clears)==old and getw(S+12,2)==(1,1)
assert waits[-1]==[4,0] and len(waits)==7 and len(commits)==4
menu.reset_profile()
(out/f'rs-fault-{v}.json').write_text(json.dumps(dict(module=build['module'],profile=v,
    waits=waits,commits=commits,clears=clears,prior_error=getw(S+12,2),clips=mux.clips),indent=2))
print('PASS RAWRS wait timeout, stop deferred and automatic recovery',v)
