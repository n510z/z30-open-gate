"""Execute the real Z30 codec task instead of assigning its state in the host."""
from session import *
import session,button
dev=0xc1808868
status=0xc1d6eaa8
job=0xc1d6eaec
task=0x102c9d68
encbox=0xc1f68c20
work=[];history=[];signals=set();suspended=[]
alloc=0x78040000
def block():
    global alloc
    b=alloc;alloc+=4096
    assert alloc<0x78100000
    return b
# SDK kernel services, driver calls and the hardware boundary.
for a in [0x104e7fd4,0x104e7f24,0x104e7e72,0x1021cd56,0x1021cd38,
          0x10211ef0,0x10211ee0,0x104e81a2,0x104e823a,0x102e9cc8,
          0x102dfba8,0x102dfbde,0x102dfab0,0x102dfb66]:
    t._stub(cam,a,lambda:0)
t._stub(cam,0x103967bc,block)
def notify():
    if g(0)==codec_endpoint:
        work.append(g(1));codec.append(g(1))
        return 1
    return post()
def done():
    if g(0)==status:signals.add(g(1))
    return signal()
def block_until():
    if g(0)!=status:return wait()
    mask=g(1)
    assert not suspended and work==[mask] and mask in (1,8,4,32),(work,mask)
    suspended.append((u.context_save(),mask,g(2)))
    u.reg_write(UC_ARM_REG_SP,0x78030000)
    u.reg_write(UC_ARM_REG_LR,task|1)
    return work.pop()
def finish():
    saved,mask,ptr=suspended.pop()
    assert signals=={mask}
    signals.remove(mask)
    if mask==32:assert read(dev,1)==b'\x04'
    else:history.append([mask,read(dev,1)[0]])
    u.context_restore(saved)
    if ptr:put(ptr,mask)
    return 1
def enter(uc,a,n,c):
    if suspended:uc.reg_write(UC_ARM_REG_LR,0x78000301)
u.hook_add(UC_HOOK_CODE,enter,begin=task,end=task)
u.mem_write(0x78000300,b'\x70\x47')
for a,fn in [(0x78000300,finish),(0x10199e12,block_until),(0x10199e04,done),(0x10199cdc,notify)]:
    t._stub(cam,a,fn)
def cold():
    assert not work and not signals and not suspended
    history.clear()
    call(0x102c928e)
    call(0x102acbc2)
    assert getw(dev+8)[0]==0x102acab5
    return bank_setup()
def ready(conf,record):
    global ring,frame_info,avc_writes,layout
    assert history==[[1,3]],history
    w,h=record[:2]
    cfg=getw(dev+0x24)[0]
    assert struct.unpack('<HH',read(cfg+2,4))==(w,h),(getw(cfg,3),w,h)
    layout=getw(job,8)
    base=layout[2];slot=layout[3]
    assert base==0xb2800000 and slot>=w*h*3//2
    assert layout[4:]==(base+slot,2*slot,base+3*slot,0x8000)
    assert getw(0xc1d6eb0c,2)==(base+slot,base+2*slot)
    assert base+slot*3+0x8000<=0xb8f7d000
    u.ctl_remove_cache(0x1013b07e,0x1013b0fc)
    assert row(6)==21
    imp,ring=allocate()
    assert ring[2]==slot and ring[0]+ring[1]<=imp[0] and imp[0]+imp[1]<=base
    frame=M+0x18000;u.mem_write(frame,bytes(256))
    assert call(0x10146a28,M+0x104d5,frame)
    pitch,plane,fw,fh=struct.unpack('<4H',read(frame+30,8))
    y,uv=getw(frame+44,2)
    assert (fw,fh)==(w,h) and y==ring[0] and uv-y+pitch*h//2<=slot
    frame_info=y,uv,pitch
    # Enqueue eight host frame descriptors backed by actual ring addresses.
    # No simulated write to the codec ready flag.
    for i in range(8):
        assert call(0x10126df6,getw(0xc26648d0)[0],i,M+0x1c000)
        addr,size=getw(M+0x1c000,2)
        assert addr==y+i*slot and size==slot
        put(0x78005000,w|(h<<16),addr,pitch,addr+uv-y,pitch)
        assert call(0x102c936e,0x78005000)
    avc_writes=[]
    token=u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,t,a,n,v,c:avc_writes.append([hex(a-0x24070000),n,v]),begin=0x24070000,end=0x24071fff)
    call(0x102dff5c,cfg,0,0,0)
    u.hook_del(token)
    assert len(avc_writes)==89
button.before_data=ready
def stopping():
    assert work==[2],work
    call(task,work.pop())
    history.append([2,read(dev,1)[0]])
    # Simulate completion interrupt through the callback registered by the driver.
    put(0x78008000,8)
    call(getw(dev+0x28)[0],0,0x78008000)
    assert work==[256],work
    call(task,work.pop())
    history.append([256,read(dev,1)[0]])
    event(encbox,128)
def retired():
    assert history==[[1,3],[8,4],[2,5],[256,6],[4,0]],history
    assert queue.count((encbox,256))==8
    for _ in range(8):event(encbox,256)
    assert not work and not signals and not suspended
