"""PC generated YUV and H.264. The Z30 ARM recorder handles NAL framing and all MOV atoms."""
from session import *
import session,worker,schedule
from fractions import Fraction
import re
def encode(record,source):
    w,h,den,num,_,group=record
    codec=av.CodecContext.create('libx264','w')
    codec.width=w;codec.height=h;codec.pix_fmt='yuv420p'
    codec.time_base=Fraction(den,num);codec.framerate=Fraction(num,den)
    codec.options={'preset':'ultrafast','crf':'16','threads':'1','tune':'zerolatency','x264-params':f'aud=1:repeat-headers=1:scenecut=0:slices=1:keyint={group}'}
    codec.open()
    for i,f in enumerate(source):
        f.pts=i;f.time_base=codec.time_base;f.pict_type=0
        pkt,=codec.encode(f)
        parts=[p for p in re.split(b'\x00\x00\x00?\x01',bytes(pkt)) if p and p[0]&31!=6]
        tags=[p[0]&31 for p in parts]
        assert tags==([9,7,8,5] if i%group==0 else [9,1]),(tags,i)
        yield [b'\x00\x00\x00\x01'+part for part in parts]
    assert not codec.encode()
def send_group(tail=False):
    event(worker.encbox,64)
    event(0xc1f690a0,16);host_event(0xc1f690a0,256)
    assert fs==[2]
    call(0x102cacb2,fs.pop())
    assert getw(0xc1f69920+4)[0]==0
    event(0xc1f690a0,512)
    assert queue==([(worker.encbox,128)] if tail else []) and not worker.work and not getw(0xc1d6edac)[0],(queue,worker.work)

def test_chart(w,h,fps):
    a=Image.new('L',(w,h),36)
    draw=ImageDraw.Draw(a)
    for col in range(12):
        draw.rectangle((col*w//12,0,(col+1)*w//12-1,h//6),fill=16+col*19)
        draw.rectangle((col*w//12,h*5//6,(col+1)*w//12-1,h-1),fill=225-col*19)
    for j in range(1,9):
        draw.rectangle((10*j,10*j,w-1-10*j,h-1-10*j),outline=235 if j%2 else 16,width=4)
    for i,title in enumerate(['N510Z   /   MOVFS TEST',f'{w} x {h}    {fps} fps','SYNTHETIC   /   NO CAMERA']):
        font=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',[110,146,105][i])
        draw.text((w//2,h//2+(i-1)*190),title,fill=221 if i!=2 else 150,anchor='mm',font=font)
    draw.rectangle((0,h//2-60,7,h//2+60),fill=16)
    draw.rectangle((w-8,h//2-60,w-1,h//2+60),fill=232)
    return np.array(a)

def prepare(record):
    global chart
    w,h,den,num=record[:4]
    chart=test_chart(w,h,Fraction(num,den))
def fill(y,i,inset):
    h,w=chart.shape
    start,chroma,pitch=worker.frame_info
    slot=worker.memory[y-start:y-start+worker.ring[2]]
    slot.fill(128)
    rows=slot[:pitch*h].reshape(h,pitch)
    rows[:,:inset]=245
    rows[:,inset+w:]=8
    luma=rows[:,inset:inset+w]
    luma[:,:]=chart
    for bit in range(8):
        left=w//2-480+120*bit
        luma[h//4:h//4+80,left:left+80]=220 if (i>>bit)&1 else 24
worker.prepare=prepare
worker.fill=fill
def yuv(record,frame_count):
    w,h,den,num=record[:4];fps=Fraction(num,den)
    for i in range(frame_count):
        y,uv,pitch=worker.frame(i,w,h)
        assert read(y-128,128)==bytes([245])*128 and read(y+w,16)==bytes([8])*16
        slot=np.frombuffer(read(y,uv-y+pitch*h//2),dtype=np.uint8)
        luma=slot[:pitch*h].reshape(h,pitch)[:,:w]
        f=av.VideoFrame(w,h,'yuv420p');f.time_base=1/fps;f.pts=i
        for j,p in enumerate(f.planes):
            dest=np.frombuffer(p,dtype=np.uint8).reshape(-1,p.line_size)
            dest[:,:]=128
            if j==0:dest[:h,:w]=luma
            else:dest[:h//2,:w//2]=slot[uv-y:uv-y+pitch*h//2].reshape(h//2,pitch)[:,j-1:w:2]
        yield f

def capture(v,record):
    w,h,den,num=record[:4];fps=Fraction(num,den)
    assert worker.history==[[1,3],[8,4]]
    ring=worker.ring
    y,uv,pitch=worker.frame_info
    assert getw(running)[0] and getw(clip)[0] and metadata()[:4]==[w,h,w,h]

    assert not pending and not fs and responses==[65536]
    assert getw(0xc1f6986c)[0]&65535==1
    obj=getw(S+0x478+0x2c)[0]
    assert obj==worker.regions[3][0]+0x800 and getw(obj+0x430,4)==tuple(record[:4])
    assert getw(obj+0x4d4)[0]==session.alignment
    count=length;groups=[]
    remaining=7 if count%worker.group_size else 0
    for i,parts in enumerate(encode(record,yuv(record,count))):
        if i==count-remaining:
            assert len(worker.live)==remaining and getw(worker.stats+8)[0]==count
            schedule.request()
            host_event(worker.encbox,16)
            assert state()[1]==[1,1] and not worker.work
        if count-remaining<i<count:assert state()[1]==[1,1] and not worker.work
        if worker.complete(i,parts,count,w,h):
            send_group()
            groups.append(worker.group_size)
            assert getw(obj+0x464)[0]==sum(groups)
    def drain():
        tail=count%worker.group_size
        if tail:
            assert queue==[(worker.encbox,64),(worker.encbox,128)],queue
            worker.account(count,tail)
            send_group(True)
            groups.append(tail)
        assert sum(groups)==count and getw(0xc1f698c0)[0]==count
        assert getw(obj+0x464)[0]==count
        worker.finish_frames(count)
    if not remaining:
        schedule.request()
        host_event(worker.encbox,16)
    schedule.shutdown(count,int(1000*count/fps),lambda:worker.stopping(drain))
    assert responses==[65536,131072,524288] and not fs and not pending
    assert [e[0] for e in events]==['open','close'] and events[-1][1]==82
    assert getw(S)[0]==getw(clip)[0]==0
    release()
    # The host joins the two storage extents. No header edits or PC muxer.
    header=streams[82].getvalue();media=streams[81].getvalue()
    assert len(header)==session.alignment and media[4:8]==b'mdat'
    assert len(media)==int.from_bytes(media[:4],'big')
    dest=out/f'SYNTHETIC-Z30-MOVFS-{w}x{h}-{count}.mov'
    dest.write_bytes(header+media)
    result=evidence.clip(dest)
    assert result['decoded']==count
    print('PASS',w,h,fps,groups,flush=True)
    result.update(outstanding_at_stop=remaining,samples=worker.samples.copy(),batches=worker.batches.copy(),credits=worker.groups.copy(),groups=groups,ack=responses.copy(),header=len(header),media=len(media),file=dest.name,
                  sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),ring=ring,worker=worker.history.copy(),workspace=worker.layout,avc_writes=worker.avc_writes)
    clips.append(result)
def run(v,n=189):
    global length
    length=n
    session.alignment=32768 if v==1 else 65536
    for f in streams.values():f.seek(0);f.truncate()
    responses.clear();events.clear();ack.clear()
    put(S+8,10)
    banks=worker.cold()
    case=drive.trace(v,capture)
    case['banks']=worker.regions
    worker.bank_setup()
    return case
clips=[]
if __name__=='__main__':
    cases=[run(v,n) for n in (60,189) for v in (1,2)]
    (out/'mux.json').write_text(json.dumps(dict(build=build,cases=cases,clips=clips,
        scope='ARM MOVFS with simulated storage. Synthetic YUV, libx264, virtual sensor, no device IO.'),indent=2))
