"""Admission must abort before recording if preview cannot complete its switch."""
import schedule as z, startup as q, mux, button, worker as x
from session import *
z.session.alignment=32768
bank_setup()
x.cold()
denials=[]
def deny(v,condition):
    button.code=1+v
    button.quality=0
    z.idle()
    z.trace.clear()
    call(0x10476298,0,M+0x1b000)
    z.step(APP,16)
    z.step(z.C,1)
    assert queue==[(z.C,16384)],queue
    z.step(APP)
    z.step(z.C,16384)
    event(z.E,2)
    z.step(z.C)
    z.step(APP,4096)
    z.step(z.C,2);z.step(APP)
    z.step(APP,8192)
    z.closedown(rejected=True)
    assert state()==[[0,0]]*4 and not queue and not responses and not events and not fs
    assert not any(getw(addr)[0] for addr in (enabled,clip,running,0xc26648d0))
    assert getw(0xc18dcf40,8)==(4000,2268,6,8,3976,2236,3976,2236)
    codes=[(a,b) for act,a,b in z.trace if act=='broadcast']
    assert codes[-1]==('0x43040104',1) and ('0x43040109',3) in codes
    denials.append(dict(v=v,case=condition,codes=codes,files=events.copy(),statuses=q.results.copy(),
        windows=q.windows(),scheduled=q.scheduled.copy(),waiting=q.eventq.copy(),sleeps=q.passes))
if __name__=='__main__':
    for v in (1,2):
        for condition in ('bad_timing','bad_tag','spi','timeout'):
            q.preview(3+v,v-1,(762 if v==1 else 636) if condition=='bad_timing' else 490)
            menu.choose_profile(v)
            if condition=='bad_tag':u.mem_write(q.data,b'Z')
            q.emit_error=condition=='spi'
            q.latency=100 if condition=='timeout' else 0
            deny(v,condition)
            if condition=='timeout':
                assert q.passes==100 and q.eventq==[32] and not q.windows()
                deny(v,'retry_pending')
                assert q.passes==100 and q.eventq==[32] and not q.windows()
                # Deliver the original delayed task. No new event is invented by the host.
                call(0x100eff0e,q.eventq.pop())
                assert q.windows()==[[308,3174]] and q.results==[0,0,0]
                q.latency=0
            elif condition=='spi':
                assert q.windows()==[[2,3780],[308,3174]] and q.results==[0,0,2,0,0,0]
            else:assert not q.eventq and not q.results and not q.windows()
            menu.reset_profile()
            assert read(q.statep+0x5f,1)[0]==read(0xc239bbe4,1)[0]==3+v
            if condition=='timeout':
                assert q.windows()==[[308,3174],[308,3174]] and not q.eventq
            print('PASS',v,condition)
    memlog=[]
    for fn in (0x10145b3a,0x1014696e,0x10145bae,0x101469e8):
        hook(fn,lambda fn=fn:memlog.append(hex(fn)))
    # Mimic the pool service refusing the second request after IMP was acquired.
    def shortage():
        if condition=='ring_unavailable':
            assert getw(0xc26648b4)[0] and not getw(0xc26648d0)[0]
            u.reg_write(UC_ARM_REG_R0,0)
    hook(0x1014698e,shortage)
    for v in (1,2):
        for condition in ('occupied_imp','ring_unavailable'):
            q.preview(3+v,v-1)
            if condition=='occupied_imp':
                assert call(0x10145b3a,q.descriptor,2)
                prev=getw(0xc26648b4)[0]
                assert prev
                original=region(0x28)
            memlog.clear()
            menu.choose_profile(v)
            deny(v,condition)
            denials[-1]['memory']=memlog.copy()
            if condition=='occupied_imp':
                assert not memlog and getw(0xc26648b4)[0]==prev and region(0x28)==original
                assert call(0x10145bae)
            else:
                assert memlog==['0x10145b3a','0x1014696e','0x10145bae'],memlog
                assert q.windows()==[[2,3780],[308,3174]]
            assert not getw(0xc26648b4)[0] and not getw(0xc26648d0)[0]
            menu.reset_profile()
            print('PASS',v,condition)
    (out/'denied.json').write_text(json.dumps(dict(module=build['module'],denials=denials),indent=2))
