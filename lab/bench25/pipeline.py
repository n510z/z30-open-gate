"""C1.20 RAWRS consumers and ISP request, with a software test device."""
from pathlib import Path
import sys
here25=Path(__file__).resolve().parent
sys.path.insert(0,str(here25.parent/'bench24'))
from dma import *
from unicorn.arm_const import UC_ARM_REG_SP
import numpy as np
import zlib
from fractions import Fraction

node=0x78500000
isp=node+0x4000
settings=node+0x1000
span=0x11a8000
raw=np.empty(4*span,dtype=np.uint8)
u.mem_map_ptr(regions[0],raw.size,3,raw.ctypes.data)
u.mem_map(node,0x10000)
u.mem_map(0x4281000,4096)
u.mem_map(0x20380000,0x80000)
joblog=[]
mmio_writes=[]
acks=[]
secondary=[]
sync=[]
def second_queue():
    # Auxiliary TRON queue has no worker on the bench. Accept its sync request.
    if g(0)!=0xc1d7fb48:return
    payload=getw(g(1),7)
    assert payload==(0,0,0,0x100c9ad7,0x42180810,0,0)
    sync.append(payload[4])
    u.reg_write(UC_ARM_REG_R0,1)
    u.reg_write(UC_ARM_REG_PC,0x1011afd7)
hook(0x1011afd2,second_queue)
# Peripheral clock/reset services on a board without physical controllers.
for fn in (0x10122a32,0x10122a7a,0x1021890e,0x101ff680):
    if fn not in cam.services:t._stub(cam,fn,lambda:0)
offsets=(0x48,0x300,0x310,0x30c,8)
def observe(uc,kind,a,n,value,data):
    if a==0x203c0048:secondary.append([a,value,cam.r(UC_ARM_REG_PC)])
    if a-0x20380000 in offsets:
        mmio_writes.append([a-0x20380000,value,cam.r(UC_ARM_REG_PC)])
u.hook_add(UC_HOOK_MEM_WRITE,observe,begin=0x20380000,end=0x203fffff)
hook(0x100c9e7c,lambda:acks.append(g(0)))

def prepare25(record):
    global H,h,w,left,top,canvas
    joblog.clear()
    w,h,den,num=record[:4]
    H=snapshot_dma(1 if w==3840 else 2)['height']
    left,top=(4000-w)//2,(H-h)//2
    assert left%2==0 and top%2==0
    raw.fill(0xa5)
    # Synthetic pair of samples in 3 bytes. Last byte holds two 4-bit
    # test channels. Packing and center crop are NOT sensor claims.
    canvas=np.full((H,2000,3),0xd7,np.uint8)
    image=mux.test_chart(w,h,Fraction(num,den))
    roi=canvas[top:top+h,left//2:(left+w)//2]
    roi[:,:,:2]=image.reshape(h,w//2,2)
    roi[:,:,2]=0x88
    u.mem_write(node,bytes(0x10000))
    put(0xc1885e78,node+0x8800)
    put(node+0x64,1)
    put(node+0x12c,fifo)
    put(node+0x144,settings)
    put(isp+12,node)
    put(0xc1809078,node+0x9000,node+0xa000)
    put(node+0xa004,1)
    # Compare preview selector against record_ui.next_frame with identical test data.
    u.mem_write(settings,bytes(read(info_area,0x2d48)))
    assert getw(settings+4)[0]==1
    put(settings+4,selector)
    rate=bytes(read(0xc239bbe4,1))
    assert rate==bytes([5 if w==3840 else 4]),rate
    u.mem_write(settings+0x4d6,rate*2)

def produce(i,p):
    base=p-regions[0]
    buf=raw[base:base+H*6000].reshape(H,2000,3)
    buf[:]=canvas
    roi=buf[top:top+h,left//2:(left+w)//2]
    for bit in range(8):
        col=w//4-240+60*bit
        roi[h//4:h//4+80,col:col+40,:2]=220 if (i>>bit)&1 else 24
    lane=regions.index(p)
    roi[100:164,100:164]=[48+48*lane,48+48*lane,(12-lane*2)*16+4+2*lane]
    # Add a second code, changing even when the same slot is reused.
    roi[100:164,200:264]=[48+32*(i//4%5)]*2+[0xa6]
    return zlib.crc32(buf)

def device():
    # Wait boundary. Read only what the ARM has just programmed.
    assert not acks and not result
    dims,fmt,src,stride,go=[getw(0x20380000+a)[0] for a in offsets]
    assert [r[:2] for r in mmio_writes]==list(map(list,zip(offsets,[dims,fmt,src,stride,go]))),mmio_writes
    assert (dims,fmt,stride,go)==((4000<<16)|H,2,6000,1)
    assert sync==[0x42180810]*(1-selector),sync
    assert secondary==[[0x203c0048,dims,0x1011bf52]]*(1-selector),secondary
    assert src in regions and src==expected and stride*H<=span
    # Read by ISP bus address. No chart access or frame synthesis here.
    data=read(src,(dims&65535)*stride)
    crc=zlib.crc32(data)
    assert crc==sent_crc
    pixels=np.frombuffer(data,np.uint8).reshape(H,stride//3,3)
    cropped=pixels[top:top+h,left//2:(left+w)//2]
    start,second,pitch=x.frame_info
    dst=x.memory[target-start:target-start+x.ring[2]]
    dst.fill(128)
    rows=dst[:pitch*h].reshape(h,pitch)
    rows[:,:inset25]=245
    rows[:,inset25+w:]=8
    rows[:,inset25:inset25+w].reshape(h,w//2,2)[:]=cropped[:,:,:2]
    plane=dst[second-start:second-start+pitch*h//2].reshape(h//2,pitch)[:,inset25:inset25+w]
    plane[:,::2]=cropped[::2,:,2]<<4
    plane[:,1::2]=cropped[::2,:,2]&240
    result.append(crc)
    return 0
t._stub(cam,0x1011b04c,device)

def dispatch():
    # Run the real request on a separate stack at the TRON send boundary.
    assert through(0x1009dfc2,0x1021157c,isp)==0xc1d7f9dc
    request=getw(g(1),7)
    assert request==(0,0,0,0x100c9e7d,0x42180801,0xc236bbcc,0),request
    parent=u.context_save()
    put(node+0xb000,*request)
    u.reg_write(UC_ARM_REG_SP,node+0x10000)
    u.reg_write(UC_ARM_REG_LR,0x10020001)
    u.reg_write(UC_ARM_REG_R0,node+0xb000)
    u.emu_start(0x100c9b21,0x10020000,count=300000)
    assert cam.r(UC_ARM_REG_PC)==0x10020000
    assert acks==[request[4]] and result==[sent_crc]
    u.context_restore(parent)
    lr=cam.r(UC_ARM_REG_LR)
    u.reg_write(UC_ARM_REG_R0,1)
    u.emu_start(lr,0x10020000,count=300000)
    assert cam.r(UC_ARM_REG_PC)==0x10020000 and g(0)==0

result=[]
def transfer(y,i,inset):
    global target,inset25,expected,sent_crc
    assert i==len(joblog) and counts()==[4,0,7,0,8,8]
    target,inset25=y,inset
    head=call(0x100f4f12,0,fifo)
    assert head and head==call(0x100f4f12,1,fifo)
    expected=getw(head+0x34)[0]
    assert expected==regions[i%4]==getw(0x20069850+4*(i%4))[0]
    sent_crc=produce(i,expected)
    result.clear()
    acks.clear()
    mmio_writes.clear()
    sync.clear()
    secondary.clear()
    dispatch()
    assert getw(0xc23469bc+8)[0]==head
    assert counts()==[4,0,7,0,7,7]
    # Simulate the producer's completion event, use ROM queue operations.
    nxt=call(0x100f53ee,0,fifo)
    assert call(0x100f5378,0,fifo)==head
    assert counts()==[4,0,7,0,8,8]
    assert nxt==call(0x100f4f12,0,fifo) and getw(nxt+0x34)[0]==regions[(i+1)%4]
    assert read(expected+H*6000,64)==b'\xa5'*64
    joblog.append(dict(frame=i,head=head,next=nxt,src=expected,y=y+inset,
        selector=selector,secondary=secondary.copy(),sync=sync.copy(),sent=sent_crc,received=result[0],registers=mmio_writes.copy(),ack=acks[0]))

x.prepare=prepare25
x.fill=transfer
start_profile=int(sys.argv[2])
selector=int(start_profile==1)
assert revision=='r19' and start_profile in (1,2)
mux.out=here25/f'boot-{start_profile}'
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
register()
cycles=[]
for v in (start_profile,3-start_profile):
    b.preview_first=not cycles
    responses_ui.clear()
    events_ui.clear()
    screen=menu.choose_profile(v)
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
    n=48 if v==1 else 60
    mux.length=n
    mux.capture(v,record)
    assert len(joblog)==n and read(info_area,0x2d48)==b.info_snapshot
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
    cycles.append(dict(jobs=joblog.copy(),dma=dma,teardown=finish_dma(),profile=v,frames=n,ui=events_ui.copy(),acks=responses_ui.copy(),
        writes=writes.copy(),calls=sources.copy(),during=during,after=after,legacy=callbacks,
        menu=screen,trace=trace.copy(),objects=b.objects.copy(),releases=b.releases.copy()))
    writes.clear()
    sources.clear()
    menu.reset_profile()
assert len(q.cold_log)==1 and q.power==q.cold_log[0]['power'] and not q.eventq
report=dict(module=build['module'],boot=q.cold_log[0],starts=q.records,stops=q.restores,
    cycles=cycles,clips=mux.clips,attempts=run.attempts)
(mux.out/'capture.json').write_text(json.dumps(report,indent=2))
print('PASS',start_profile,'2 REC/STOP cycles with ISP inputs')
