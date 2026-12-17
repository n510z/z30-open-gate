"""Exercise the native error messages, shutdown and subsequent REC on one CPU."""
import schedule as z, startup
import mux,worker as x,session
from worker import *
import monitor

def broken(v,record):
    w,h=record[:2]
    total=record[-1]
    for i,parts in enumerate(mux.encode(record,mux.yuv(record,total))):
        if i==0:
            parts[0]=parts[0][:4]+bytes([0x0a])+parts[0][5:]
        if i==total-1:
            z.record_ui.next_frame(i,z.step)
            event(encbox,32)
            p=0x7800a000
            put(p,2,9,6,x.cursor,1,len(parts[1]),x.cursor+6)
            u.mem_write(x.cursor,b''.join(parts))
            irq(4,64,p)
            event(encbox,256)
        else:
            assert not x.complete(i,parts,total,w,h)
    assert getw(dev+68,2)==(total,total)
    assert getw(0xc1d7a594)[0]==0
    error('missing_aud',v)
def bad_pitch(v,record):
    desc=0x7800b000
    addr=getw(desc+44)[0]
    # Obtain a tenth descriptor from the native allocator and corrupt only
    # the second pitch. Reuse the virtual ISP event context from start-up.
    assert call(0x10146a6c,0xc239b4e5,9,desc,desc+256)
    assert addr!=getw(desc+44)[0]
    a,b=struct.unpack('<HH',read(desc+26,4))
    assert a==b==3984
    u.mem_write(desc+28,struct.pack('<H',b-16))
    call(0x100a69de,0x78005000)
    host_event(encbox,16)
    assert getw(dev+68,2)==(9,0)
    error('unequal_pitch',v)
def error(kind,v):
    assert queue==[(encbox,4096)],queue
    assert not fs and not x.work and not x.groups and streams[81].getvalue()==bytes(4)+b'mdat'+bytes(8)
    event(encbox,4096)
    host_event(encbox,16)
    assert queue==[(0xc1f68ea0,16384)] and state()[1]==[2,5] and x.work==[2]
    z.step(z.C,16384)
    event(z.E,2)
    x.stopping(lambda:None)
    z.step(z.C)
    assert queue==[(APP,4096),(APP,8192)] and state()[1]==[3,5]
    z.step(APP,4096)
    z.step(z.C,2);z.step(APP)
    z.step(APP,8192)
    assert state()[3][0]==2 and not queue
    z.closedown()
    assert not getw(0xc26648b4)[0] and not getw(0xc26648d0)[0]
    assert not getw(S)[0] and not getw(clip)[0]
    assert [k[0] for k in events]==['open','close']
    assert responses==[65536,131072,524288]
    assert getw(dev+68,2)==(0,0) and not queue and not x.work
    assert not getw(running)[0] and not getw(enabled)[0]
    assert call(get,1,ctx)==v and menu.lines()[1][1]==opts[v]
    expected=9 if kind=='unequal_pitch' else x.group_size
    assert len(returned)==expected
    assert len(delays)==(100 if kind=='unequal_pitch' else 0)
    assert all(not call(0x10483c6a,q,k) for q in (encbox+76,encbox+120) for k in (0,1))
    # Retire only the host-side map after the device queues and handles are empty.
    x.live.clear()
    u.mem_unmap(x.ring[0],x.memory.size)
    finish(v,kind,expected,1)

leases=[]
freed=[]
returned=[]
delays=[]
attempts=[]
buffers=[]
def record_call(fn):
    lr=cam.r(UC_ARM_REG_LR)
    assert 0xd0110000<=lr<0xd0110000+(kit/'Z30/MODS/OG.PAT').stat().st_size,hex(lr)
    buffers.append([hex(fn),hex(lr),getw(0xc26648b4)[0],getw(0xc26648d0)[0]])
for fn in (0x10145b3a,0x1014696e,0x10145bae,0x101469e8):
    hook(fn,lambda fn=fn:record_call(fn))
hook(0x102ac89e,lambda:delays.append(g(0)))
hook(0x102acad4,lambda:returned.append(g(1)))
def lease():
    for i,k in enumerate(pool_ids):
        h=getw(allocations+20*i+16)[0]
        assert h
        leases.append([h,k])
hook(0x1028f534,lease)
def free():
    if g(1) not in pool_ids:return
    assert not getw(S)[0] and responses==[65536,131072,524288]
    assert state()[0][0]==state()[1][0]==state()[2][0]==0
    freed.append([g(0),g(1)])
hook(0x100cc588,free)
def prepare_attempt():
    monitor.reset()
    z.idle()
    bank_setup()
    assert not x.work and not fs and not pending and not x.signals and not x.suspended
    for seq in (responses,events,ack,x.history,z.trace,leases,freed,returned,delays,buffers):seq.clear()
    for f in streams.values():f.seek(0);f.truncate()
def finish(v,case,n,code):
    z.idle()
    assert leases==freed and len(leases)==6
    assert getw(0xc18dcf40,8)==(4000,2268,6,8,3976,2236,3976,2236)
    assert not getw(0xc26648d0)[0] and not getw(0xc26648b4)[0]
    assert state()==[[0,0]]*4 and not x.live and not getw(enabled)[0]
    assert len(returned)==n and z.trace[-3]==['broadcast','0x43040104',code],z.trace[-4:]
    assert all(delay==30 for delay in delays)
    open_waits=[]
    for action,a,b in z.trace:
        if action=='wait':open_waits.append((a,b))
        if action=='resume':assert open_waits.pop()==(a,b)
    assert not open_waits
    bank_setup()
    startup.observe_phase(v,True)
    assert [k[0] for k in buffers]==['0x10145b3a','0x1014696e','0x10145bae','0x101469e8']
    ih,rh=buffers[2][2:]
    assert ih and rh and [k[2:] for k in buffers]==[[0,0],[ih,0],[ih,rh],[0,rh]]
    attempts.append(dict(frame_events=z.record_ui.frames.copy(),ui=z.record_ui.decisions[-1],kick=z.record_ui.kicks[-1],auto_rawrs=monitor.finish(v),buffers=buffers.copy(),profile=v,case=case,returned=n,leases=leases.copy(),freed=freed.copy(),
        banks=x.regions,trace=z.trace.copy(),polls=len(delays),result=code,acks=responses.copy()))
    print('PASS',v,case,n,'returned, polls',len(delays),'status',code,flush=True)
def series(v,kind):
    session.alignment=32768 if v==1 else 65536
    prepare_attempt()
    def exercise(selected,record):
        {'pitch':bad_pitch,'nal':broken}[kind](selected,record)
        prepare_attempt()
        # No new menu action, boot, bank registration or codec reset.
        conf,retry=z.start(2 if v==1 else 3,0)
        assert retry==record and x.regions==attempts[-1]['banks']
        assert call(get,1,ctx)==selected and getw(enabled)[0]==v
        assert startup.records[-1]['rows']==[20,21]
        mux.length=45 if kind=='pitch' else 60
        mux.capture(v,retry)
        finish(v,'retry_'+kind,mux.length,0)
    startup.latency=0 if kind=='pitch' else 3
    startup.preview(3+v,int(kind=='nal'))
    screen=menu.choose_profile(v)
    conf,record=z.start(2 if v==1 else 3,0)
    exercise(v,record)
    menu.reset_profile()
    return dict(choice=v,menu=screen,recorder=record)
if __name__=='__main__':
    assert not sys.flags.optimize
    put(S+8,10)
    cold()
    cases=[series(v,k) for k in ('pitch','nal') for v in (1,2)]
    (out/'recovery.json').write_text(json.dumps(dict(build=build,cases=cases,attempts=attempts,
        clips=mux.clips,startup=startup.records,restores=startup.restores,scope='Single emulated CPU. Simulated device inputs, card and H.264.'),indent=2))
