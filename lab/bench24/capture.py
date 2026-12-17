"""Exercise C1.20 preview -> REC -> STOP in two profiles per boot."""
from dma import *
import monitor
start_profile=int(sys.argv[2])
assert revision=='r19' and start_profile in (1,2)
mux.out=mux.out/f'boot-{start_profile}'
mux.out.mkdir(exist_ok=True)
regs=(0x20068508,0x2006850c,0x20068814,0x2006123c,0x20069d00,0x20069e78,0x20069ed4)
writes=[]
sources=[]
def observed_write(uc,kind,p,n,val,ctx):
    assert n==4 and p in regs
    writes.append([hex(p),val,hex(cam.r(UC_ARM_REG_PC))])
for p in regs:
    u.hook_add(UC_HOOK_MEM_WRITE,observed_write,begin=p,end=p+3)
for pc in (0x1013bd78,0x100b0fce,0x100b0e6a,0x1013ae1e,0x101208b0):
    assert pc not in cam.services
    hook(pc,lambda pc=pc:sources.append([hex(pc),hex(g(0)),hex(cam.r(UC_ARM_REG_LR))]))
def snapshot(wide):
    unchanged()
    values=[getw(p)[0] for p in regs]
    y,h,resize=(190,3780,2688 if v==1 else 2268) if wide else (186,3174,794)
    assert values==[y<<16|56,h<<16|5600,y,h,h<<16,h<<16,resize],values
    return dict(zip(map(hex,regs),values))
put(S+8,10)
x.cold()
run.session.alignment=65536
q.cold_input(3+start_profile,full_sequence=True)
q.latency=2
provision()
b.available=True
rejections=[]
def reject(case):
    assert call(0x10230ccc,mem+0x1000,keys+1)==1,case
    assert not interrupts and not events_ui and not q.boot_calls and not q.eventq
    assert not getw(control+0xb40)[0] and getw(slot,2)==(0,0)
    assert not writes and not sources and not monitor.seq
    assert not any(getw(p)[0] for p in (running,enabled,clip,0xc26648b4,0xc26648d0))
    assert call(get,1,ctx)==start_profile
    rejections.append(case)
cycles=[]
for v in (start_profile,3-start_profile):
    b.preview_first=not cycles
    responses_ui.clear()
    events_ui.clear()
    screen=menu.choose_profile(v)
    if not cycles:
        reject('no callback')
        register()
        for off,data in geometry().items():
            for i in range(0,len(data),2):
                addr=q.image+off+i
                u.mem_write(addr,bytes(2))
                reject(hex(off+i))
                u.mem_write(addr,data[i:i+2])
        for addr,val in [(handle,0x110000),(banks+0x2f6c,1),(0xc26636b0,0x40),(enable,2),(fifo+32,1)]:
            assert not getw(addr)[0]
            put(addr,val)
            reject(hex(addr))
            assert getw(addr)[0]==val
            put(addr,0)
        other=call(0x100cc512,1,17,0x11a8000)
        assert other
        reject('pool 17 in use')
        assert call(0x100cc588,other,17)==1
    start_trace()
    run.prepare_attempt()
    record=start(1+start_profile)
    task(3)
    assert responses_ui==[['0x4100027',0]] and getw(slot,2)==(0,0)
    z.idle()
    assert getw(flags)[0]&0x1f==0x1f
    during=snapshot(True)
    dma=snapshot_dma(v)
    callbacks=legacy()
    n=36 if v==1 else 45
    mux.length=n
    mux.capture(v,record)
    task(0)
    assert responses_ui==[['0x4100027',0],['0x4100028',0]]
    assert getw(slot,2)==(0,0) and not wakes and not notices
    run.finish(v,'UI',n,0)
    after=snapshot(False)
    heights=([3174] if not cycles else [])+[3780,3174]
    assert [val for p,val,pc in writes if p=='0x2006123c']==[h for h in heights for _ in range(2)]
    assert [val>>16 for p,val,pc in writes if p=='0x2006850c']==[x for h in heights for x in (0,h)]
    assert [ptr for pc,ptr,lr in sources if pc=='0x1013bd78']==['0x55005300','0x55005340']*len(heights)
    for a in ('0x100b0fce','0x100b0e6a','0x101208b0','0x1013ae1e'):
        assert sum(pc==a for pc,ptr,lr in sources)==2*len(heights)
    cycles.append(dict(dma=dma,teardown=finish_dma(),profile=v,frames=n,ui=events_ui.copy(),acks=responses_ui.copy(),
        writes=writes.copy(),calls=sources.copy(),during=during,after=after,legacy=callbacks,
        menu=screen,trace=trace.copy(),objects=b.objects.copy(),releases=b.releases.copy()))
    writes.clear()
    sources.clear()
    menu.reset_profile()
assert len(q.cold_log)==1 and q.power==q.cold_log[0]['power'] and not q.eventq
report=dict(module=build['module'],boot=q.cold_log[0],starts=q.records,stops=q.restores,
    rejections=rejections,cycles=cycles,clips=mux.clips,attempts=run.attempts)
(mux.out/'capture.json').write_text(json.dumps(report,indent=2))
print('PASS',start_profile,len(rejections),'blocked, then 2 REC/STOP cycles')
