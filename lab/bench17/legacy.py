"""Exercise R4 callbacks while a real ARM recording context is live, with movie view simulated."""
import startup as q
from session import *
from probe_mod import draws,ticks,ready_banner
from tests.test_mod_sdk import _Z30_NATIVES
def legacy():
    assert len(draws)==4 and len(ticks)==1 and getw(running)[0] and getw(clip)[0]
    cells=[(addr,1) for addr in (ready_banner.TARGET,ready_banner.VIEW_KIND,ready_banner.UI_SERVICE_PHASE)]
    cells.extend((addr,4) for addr in ready_banner.OVERLAY_BUSY)
    save=[read(a,n) for a,n in cells]
    for (addr,n),value in zip(cells,[2,1,1]+[0]*len(ready_banner.OVERLAY_BUSY)):
        u.mem_write(addr,value.to_bytes(n,'little'))
    marks=[]
    def watch_native(uc,addr,n,c):
        marks.append(hex(addr))
    hooks=[u.hook_add(UC_HOOK_CODE,watch_native,begin=k,end=k) for k in
           (ready_banner.RECT,_Z30_NATIVES['image_pool_alloc'],_Z30_NATIVES['vg_image'])]
    def snapshot():
        return (getw(0xc26648b4)[0],getw(0xc26648d0)[0],getw(0xc18dcf40,8),getw(enabled),
            getw(flags),getw(clip),getw(running),read(ctrl,120),read(0xc18e4ebc,0xc0),
            read(0xc1d6eaec,32),tuple(queue),len(q.timing.wire))
    initial=snapshot()
    result=[]
    try:
        for page_addr,draw in zip(pages[:4],draws,strict=True):
            _,_,_,items,getter,setter,context=getw(page_addr,7)
            name=read(getw(items+4)[0],24).split(b'\0')[0].decode()
            old=call(getter,1,context)
            assert call(setter,1,1,context) and call(getter,1,context)==1
            if name=='Dendy test':call(*ticks[0])
            call(*draw)
            assert call(setter,1,old,context) and call(getter,1,context)==old
            assert snapshot()==initial
            result.append(name)
    finally:
        for h in hooks:u.hook_del(h)
        for (a,n),value in zip(cells,save):u.mem_write(a,value)
    assert result==['Guide','Snake','LEVEL','Dendy test'] and not marks
    return dict(pages=result,draw_or_alloc=marks,view_kind=1)
