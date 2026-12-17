"""Passively observe the module-driven RAWRS requests. No motor calls or writes."""
from session import *
CACHE=0xc18c74b0
module=0xd0110000
end=module+(kit/'Z30/MODS/OG.PAT').stat().st_size
seq=[]
active=None
def lr():return cam.r(UC_ARM_REG_LR)
def inside(v):return module<=v<end
def watch(fn):
    global active
    if not inside(lr()):return
    if fn==0x10074ce6 and not active:
        assert seq and seq[-1]['code']==8
        assert getw(g(2),6)==(0,)*6 and all(getw(g(2)+24,2))
        return
    if fn==0x100b0368 and not active:
        assert (g(0),g(1))==(0x300,1)
        return
    if fn==0x100f6d54:
        assert not active
        info=g(0)
        assert inside(info) and inside(info+0x2ce3)
        active=dict(info=info,steps=[],events=len(events),cache=read(CACHE,1)[0],
                    phase=getw(enabled)[0],live=getw(running)[0],writes=[])
        rate=read(info+0x4d6,1)[0]
        assert rate in (4,5) and rate==read(0xc239bbe4,1)[0]
        assert read(info,1)==b'\1' and read(info+0x4d4,2)==b'\0\2'
        active['rate']=rate
    assert active
    active['steps'].append([hex(fn),hex(lr())])
    if fn==0x100f694c:
        assert g(1)==0 and g(2)==active['info']+0x2ce0
        active['code']=g(0)
    if fn==0x10074ce6:
        info=active['info']
        assert getw(g(0)+0x144)[0]==info and getw(g(2)+4,7)==(0,)*7
        active['size']=list(struct.unpack('<HH',read(info+0x2ce0,4)))
    if fn==0x100b0368:assert (g(0),g(1))==(2,1)
    if fn==0x100b2b8e:
        assert g(0)==2 and getw(g(1)+4,7)==(0,)*7
        active['request']=getw(g(1))[0]
def programmer():
    # Discard independent comparison calls which enter at 100b2670.
    if lr()!=0x100b2bc5:return
    assert active and active['request']==g(0)
    arg=read(g(0),20)
    assert arg[0]==active['code'] and not arg[1] and int.from_bytes(arg[4:8],'little')==1
    assert arg[8:12]==b'\xff'*4
    active['programmer_lr']=hex(lr())
    active['args']=arg.hex()
def mmio(uc,kind,addr,n,val,ctx):
    global active
    if not active:return
    assert 'programmer_lr' in active
    if addr==0x20068100:
        assert val==4 and n==4 and lr()==0x100b2cb7
        assert read(CACHE,1)[0]==active['code']
        assert len(active['writes'])==88
        active['commit']=[hex(addr),val,hex(lr())]
        seq.append(active)
        active=None
    elif 0x20069d00<=addr<=0x20069f00:
        assert n==4 and addr%4==0
        active['writes'].append([addr,n,val])
for fn in (0x100f6d54,0x100f694c,0x100f6ce0,0x10074ce6,0x100b0368,0x100b2b8e):
    hook(fn,lambda fn=fn:watch(fn))
hook(0x100b2670,programmer)
u.hook_add(UC_HOOK_MEM_WRITE,mmio,begin=0x20068100,end=0x20069f03)
def reset():
    assert not active
    seq.clear()
def finish(v):
    assert not active and len(seq)==2
    first,last=seq
    assert first['code']==8 and first['phase']==v and first['live'] and first['cache'] in (0,4)
    assert first['events']==0 and first['size']==[4000,2688 if v==1 else 2268]
    assert last['code']==4 and not last['phase'] and not last['live'] and last['cache']==8
    assert last['events']==len(events) and last['size']==[1400,794]
    assert read(CACHE,1)==b'\4'
    return seq.copy()
