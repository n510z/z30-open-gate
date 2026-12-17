"""PC generated YUV and H.264. The Z30 ARM recorder handles NAL framing and all MOV atoms."""
from session import *
import session,worker
from fractions import Fraction
import re
def encode(record,source):
    w,h,den,num,_,group=record
    codec=av.CodecContext.create('libx264','w')
    codec.width=w;codec.height=h;codec.pix_fmt='yuv420p'
    codec.time_base=Fraction(den,num);codec.framerate=Fraction(num,den)
    codec.options={'preset':'ultrafast','crf':'16','threads':'1','tune':'zerolatency','x264-params':f'aud=1:repeat-headers=1:scenecut=0:slices=1:keyint={group}'}
    codec.open()
    buf=[]
    for i,f in enumerate(source):
        f.pts=i;f.time_base=codec.time_base;f.pict_type=0
        pkt,=codec.encode(f)
        parts=[p for p in re.split(b'\x00\x00\x00?\x01',bytes(pkt)) if p and p[0]&31!=6]
        tags=[p[0]&31 for p in parts]
        assert tags==([9,7,8,5] if not buf else [9,1]),(tags,i)
        buf.append([b'\x00\x00\x00\x01'+part for part in parts])
        if len(buf)==group:
            yield buf
            buf=[]
    assert not codec.encode()
    if buf:yield buf
def send_group(buf):
    assert 1<=len(buf)<=60
    desc=0x78010000;data=0x60000000
    u.mem_write(desc,bytes(0x3f4))
    _,sps,pps,_=buf[0]
    put(desc+0x3cc,len(buf),1,data+6,len(sps),0,0,data+6+len(sps),len(pps),0,0)
    for i,parts in enumerate(buf):
        b=b''.join(parts)
        # Exercise split descriptors through an actual 4-byte length field.
        split=8 if i==2 else (len(b)//2 if i==3 else len(b))
        u.mem_write(data,b[:split])
        nextpart=0x68000000+data-0x60000000 if split!=len(b) else 0
        if nextpart:u.mem_write(nextpart,b[split:])
        put(desc+12+16*i,data,split,nextpart,len(b)-split)
        data+=len(b)
    assert data<0x60800000
    # Supply the driver's completed group to its real ARM callback. Nikon
    # performs queue transfer, framing, file IO requests and release of bytes.
    total=data-0x60000000
    put(desc+4,1,total)
    call(0x102c93fe,total,len(buf),0xc1d6ed98)
    assert getw(0xc1d6edac)[0]==total
    cb=getw(worker.dev+8)[0]
    assert cb==0x102acab5
    call(cb,0x420b0003,desc+4)
    event(worker.encbox,64)
    event(0xc1f690a0,16);host_event(0xc1f690a0,256)
    assert fs==[2]
    call(0x102cacb2,fs.pop())
    assert getw(0xc1f69920+4)[0]==0
    event(0xc1f690a0,512)
    assert not queue and not worker.work and not getw(0xc1d6edac)[0]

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
    return np.array(a)

def yuv(record,ring,y,uv,pitch,frame_count):
    w,h,den,num=record[:4];fps=Fraction(num,den)
    chart=test_chart(w,h,fps)
    slot=np.full(ring[2],128,dtype='uint8')
    luma=slot[:pitch*h].reshape(h,pitch)[:,:w]
    luma[:,:]=chart
    assert frame_count>ring[3]==40
    for i in range(frame_count):
        assert call(0x10126df6,getw(0xc26648d0)[0],i,M+0x1c000)
        addr,size=getw(M+0x1c000,2)
        assert addr==ring[0]+i%ring[3]*ring[2] and size==len(slot)
        assert addr+size<=ring[0]+ring[1]
        # Distinct counter blocks enable a decoded-frame order check at wraparound.
        for bit in range(6):
            left=w//2-360+120*bit
            luma[h//4:h//4+80,left:left+80]=220 if (i>>bit)&1 else 24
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
    assert obj==0x70000800 and getw(obj+0x430,4)==tuple(record[:4])
    assert getw(obj+0x4d4)[0]==session.alignment
    count=45;groups=[]
    for group in encode(record,yuv(record,ring,y,uv,pitch,count)):
        send_group(group)
        groups.append(len(group))
        assert getw(obj+0x464)[0]==sum(groups)
    assert sum(groups)==count and getw(0xc1f698c0)[0]==count
    stop_ui()
    assert shut(ui=True,frames=count,elapsed=int(1000*count/fps),completion=worker.stopping,retire=worker.retired)==1
    assert responses==[65536,131072,524288] and not fs and not pending
    assert [e[0] for e in events]==['open','close'] and events[-1][1]==82
    assert getw(S)[0]==getw(clip)[0]==0
    release()
    # The host joins the two storage extents. No header edits or PC muxer.
    header=streams[82].getvalue();media=streams[81].getvalue()
    assert len(header)==session.alignment and media[4:8]==b'mdat'
    assert len(media)==int.from_bytes(media[:4],'big')
    dest=out/f'SYNTHETIC-Z30-MOVFS-{w}x{h}.mov'
    dest.write_bytes(header+media)
    result=evidence.clip(dest)
    assert result['decoded']==count
    print('PASS',w,h,fps,groups,flush=True)
    result.update(groups=groups,ack=responses.copy(),header=len(header),media=len(media),file=dest.name,
                  sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),ring=ring,worker=worker.history.copy(),workspace=worker.layout,avc_writes=worker.avc_writes)
    clips.append(result)
def run(v):
    session.alignment=32768 if v==1 else 65536
    for f in streams.values():f.seek(0);f.truncate()
    responses.clear();events.clear();ack.clear()
    put(S+8,10)
    banks=worker.cold()
    case=drive.trace(v,capture)
    case['banks']=banks
    return case
clips=[]
if __name__=='__main__':
    cases=[run(v) for v in (1,2)]
    (out/'mux.json').write_text(json.dumps(dict(build=build,cases=cases,clips=clips,
        scope='ARM MOVFS with simulated storage. Synthetic YUV, libx264, virtual sensor, no device IO.'),indent=2))
