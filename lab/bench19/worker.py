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
          0x103967e8,0x102dfba8,0x102dfbde,0x102dfab0,0x102dfb66]:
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
    if mask==32:assert read(dev,1)[0] in (4,6)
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
    global alloc
    alloc=0x78040000
    history.clear()
    call(0x102c928e)
    call(0x102acbc2)
    assert getw(dev+8)[0]==0x102acab5
    return bank_setup()
def ready(conf,record):
    global ring,frame_info,avc_writes,layout
    assert history==[[1,3]],history
    global regions
    regions=native_banks()
    w,h=record[:2]
    cfg=getw(dev+0x24)[0]
    assert struct.unpack('<HH',read(cfg+2,4))==(w,h),(getw(cfg,3),w,h)
    layout=getw(job,8)
    base=layout[2];slot=layout[3]
    assert base==0xb2800000 and slot>=w*h*3//2
    assert layout[4:]==(base+slot,2*slot,base+3*slot,0x8000)
    assert getw(0xc1d6eb0c,2)==(base+slot,base+2*slot)
    assert base+slot*3+0x8000<=0xb8f7d000
    import startup
    startup.confirm_start(conf,record)
    # Handles must already exist. Only query the ROM allocator's descriptors.
    assert getw(running)[0] and getw(0xc26648b4)[0] and getw(0xc26648d0)[0]
    imp,ring=region(0x28),region(0x44)
    assert ring[2]==slot and ring[0]+ring[1]<=imp[0] and imp[0]+imp[1]<=base
    frame=M+0x18000;u.mem_write(frame,bytes(256))
    assert call(0x10146a28,0xc239b4e5,frame)
    pitch,plane,fw,fh=struct.unpack('<4H',read(frame+30,8))
    y,uv=getw(frame+44,2)
    assert (fw,fh)==(w,h) and y==ring[0] and uv-y+pitch*h//2<=slot
    frame_info=y,uv,pitch
    begin(record)
    submit(0,9,w,h)
    avc_writes=[]
    token=u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,t,a,n,v,c:avc_writes.append([hex(a-0x24070000),n,v]),begin=0x24070000,end=0x24071fff)
    call(0x102dff5c,cfg,0,0,0)
    u.hook_del(token)
    assert len(avc_writes)==89
button.before_data=ready
def stopping(drain):
    assert work==[2],work
    call(task,work.pop())
    history.append([2,read(dev,1)[0]])
    # Simulate completion interrupt through the callback registered by the driver.
    put(0x78008000,8)
    call(getw(dev+0x28)[0],0,0x78008000)
    assert work==[256],work
    call(task,work.pop())
    history.append([256,read(dev,1)[0]])
    drain()
    event(encbox,128)
def retired():
    assert history==[[1,3],[8,4],[2,5],[256,6],[4,0]],history
    assert not queue,queue
    assert not work and not signals and not suspended
stats=0xc1f68d90
forwarded=[]
def accepted():
    assert g(0)==0x41a0081 and g(1)==0x7800b800
    forwarded.append(g(1))
    return 0
u.mem_write(0x78000380,b'\x70\x47')
t._stub(cam,0x78000380,accepted)
def submit(i,count,w,h):
    y,uv,pitch=frame_info
    # Firmware builds all 28 bytes of the image descriptor, including the
    # horizontal inset used later by the ARM encoder. Supply a virtual ISP event.
    msg,ctx,config,desc=0x78005000,0x7800b800,0x7800c000,0x7800b000
    put(msg+12,ctx);put(ctx+0x30c,desc);put(ctx+0x3a4,config)
    put(config+0x98,1);put(config+0x104,0)
    put(0xc1885fc0,0x78000381)
    for j in range(count):
        assert call(0x10146a6c,0xc239b4e5,i+j,desc,desc+256)
        addr,size=getw(desc+256,2)
        assert addr==y+(i+j)%ring[3]*ring[2] and size==ring[2]
        fmt,p1,p2,p3,rows,fw,fh,inset,top,res,base,second=struct.unpack('<10HII',read(desc+24,28))
        assert (fmt,p1,p2,p3,fw,fh,inset,top,res)==(2,pitch,pitch,pitch,w,h,128,0,0)
        assert base==addr and second-addr==((rows+4)*pitch+255)&~255 and second-addr==uv-y
        assert inset+w<=pitch and second+inset+pitch*h//2<=addr+size
        assert addr+inset not in live
        fill(addr,i+j,inset)
        live[addr+inset]=i+j
        call(0x100a69de,msg)
        assert len(forwarded)==i+j+1
    host_event(encbox,16)
    assert getw(stats+8)[0]==i+count,(getw(stats,6),queue,state())
live={}
samples=[]
batches=[]
groups=[]
def begin(record):
    global memory,cursor,group_size
    assert not live
    forwarded.clear();samples.clear();batches.clear();groups.clear()
    # Back the actual addresses returned by the R16 allocator, with guard pages outside.
    base,size,slot,depth=ring
    assert depth==40 and slot*depth<=size
    memory=np.empty((size+4095)&~4095,dtype=np.uint8)
    u.mem_map_ptr(base,memory.size,3,memory.ctypes.data)
    cursor,length,second,slen=getw(0xc1d6ed98,4)
    assert cursor+length==second==stream_base+0x8000000 and slen==0x4000000
    group_size=getw(0xc1d6eadc)[0]&65535
    assert record[-1]==group_size
    prepare(record)

def irq(code,mask,payload=0):
    assert not work
    p=0x78009000
    put(p,code,payload)
    call(getw(dev+0x28)[0],0,p)
    assert work==[mask],work
    call(task,work.pop())
    assert not work,work

def frame(i,w,h):
    lane=i//3%2
    cmd=getw(dev+0x34+4*lane)[0]
    assert cmd and getw(cmd)[0]==3
    size,y,uv=getw(cmd+4+12*(i%3),3)
    start,chroma,pitch=frame_info
    assert getw(cmd+80)[0]&65535==pitch
    assert live[y]==i and uv-y==chroma-start
    assert size==pitch*h*3//2 and uv+pitch*h//2<=y+ring[2],(i,size,pitch,h,y,uv,ring,hex(cmd))
    assert y==ring[0]+i%40*ring[2]+128

    return y,uv,pitch

def complete(i,parts,total,w,h):
    global cursor
    # Only raw NAL units and the accelerator's 196-byte per-picture response
    # come from the PC. The ARM callback builds the GOP, credits and tables.
    import schedule as z
    z.record_ui.next_frame(i,z.step)
    event(encbox,32)
    p=0x7800a000
    u.mem_write(p,bytes(196))
    put(p,len(parts))
    for j,b in enumerate(parts):
        assert cursor+len(b)<stream_base+0x800000
        u.mem_write(cursor,b)
        put(p+4+j*12,b[4]&31,len(b),cursor)
        cursor+=len(b)
    y,uv,pitch=frame(i,w,h)
    if i%3==0:batches.append([i//3%2,i,getw(dev+0x34+4*(i//3%2))[0]])
    assert call(0x10483c18,encbox+76,1,p+256)
    assert getw(getw(p+256)[0]+20,2)==(y-128,uv-128)
    irq(4,64,p)
    event(encbox,256)
    assert live.pop(y)==i
    assert getw(dev+72)[0]==i+1
    assert call(0x10483c6a,encbox+76,1)==len(live)
    if (i+1)%3==0:
        if i+1+6<=total:irq(2+i//3%2,128)
        if i+1+9<=total:submit(i+7,3,w,h)
        else:host_event(encbox,16)
    a,b,ms=getw(stats+8,3)
    assert a==i+1+len(live) and b==i+1 and getw(stats+20)[0]==b
    samples.append([i,y,uv,a,b,ms,len(live)])
    if b%group_size:
        assert not queue,queue
        return False
    account(b,group_size)
    return True

def account(b,n):
    global cursor
    desc=0xc1d7a594
    credit=getw(desc+4)[0]
    assert getw(desc)[0]==1 and getw(desc+0x3c8)[0]==n
    assert getw(0xc1d6edac)[0]==credit
    assert cursor+0x114==stream_base+sum(v for _,v in groups)+credit
    groups.append([b,credit])
    cursor+=0x114

def finish_frames(count):
    assert not live and len(samples)==len(forwarded)==count
    assert getw(dev+68,2)==(count,count)
    assert getw(0xc1d6ed7c,2)==(count%30,)*2
    assert getw(0xc1d6edc8,2)==(count%180,)*2
    assert getw(0xc1d6ed90)[0]==count
    assert getw(0xc1d6edc0)[0]==count
    assert getw(0xc1d6edbc)[0]==0
    assert sum(v for _,v in groups)==getw(0xc1d6edb8)[0]==cursor-stream_base
    assert all(not call(0x10483c6a,q,k) for q in (encbox+76,encbox+120) for k in (0,1))
    u.mem_unmap(ring[0],memory.size)
