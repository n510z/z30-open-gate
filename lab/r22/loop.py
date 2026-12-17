"""Synthetic end-to-end bench. Nikon computes the mode, sizes and ring addresses.
No hardware codec, optical model or actual clock. Python supplies test bars and libx264.
"""
from drive import *
import evidence, av, numpy as np
from PIL import Image,ImageFont,ImageDraw
from fractions import Fraction
out=d/'synthetic'
out.mkdir(exist_ok=True)
results=[]
def test_chart(w,h,fps):
    a=Image.new('L',(w,h),36)
    draw=ImageDraw.Draw(a)
    for col in range(12):
        draw.rectangle((col*w//12,0,(col+1)*w//12-1,h//6),fill=16+col*19)
        draw.rectangle((col*w//12,h*5//6,(col+1)*w//12-1,h-1),fill=225-col*19)
    for j in range(1,9):
        draw.rectangle((10*j,10*j,w-1-10*j,h-1-10*j),outline=235 if j%2 else 16,width=4)
    for i,title in enumerate(['N510Z   /   ARM TEST',f'{w} x {h}    {fps} fps','SYNTHETIC   /   NO CAMERA']):
        font=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',[110,146,105][i])
        draw.text((w//2,h//2+(i-1)*190),title,fill=221 if i!=2 else 150,anchor='mm',font=font)
    return np.array(a)
def capture(v,record):
    w,h,den,num=record[:4];fps=Fraction(num,den)
    imp,ring=allocate()
    assert getw(running)[0] and not getw(clip)[0]
    assert metadata()[:4]==[w,h,w,h]
    buf=M+0x18000;u.mem_write(buf,bytes(256))
    assert call(0x10146a28,M+0x104d5,buf)
    pitch,plane,fw,fh=struct.unpack('<4H',read(buf+30,8))
    y,uv=getw(buf+44,2)
    assert (fw,fh)==(w,h) and y==ring[0] and uv-y+pitch*h//2<=ring[2]
    writes=avc(3840,2160,num//den);assert len(writes)==89
    open_file()
    assert getw(clip)[0] and getw(running)[0]
    name=out/f'SYNTHETIC-ARM-{w}x{h}.mov'
    chart=test_chart(w,h,fps)
    slot=np.full(ring[2],128,dtype='uint8')
    luma=slot[:pitch*h].reshape(h,pitch)[:,:w]
    luma[:,:]=chart
    frame_count=ring[3]+5
    with av.open(str(name),'w') as c:
        c.metadata['comment']='SYNTHETIC. Host CPU encoder. No physical camera.'
        stream=c.add_stream('libx264',rate=fps)
        stream.width=w;stream.height=h;stream.pix_fmt='yuv420p'
        stream.options={'preset':'ultrafast','threads':'2','crf':'16'}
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
            for pkt in stream.encode(f):c.mux(pkt)
        for pkt in stream.encode():c.mux(pkt)
    stop_ui();assert shut(ui=True,frames=frame_count,elapsed=int(1000*frame_count/fps))==1
    close_file(1);release()
    result=evidence.clip(name)
    assert result['decoded']==frame_count
    with av.open(str(name)) as c:
        for i,f in enumerate(c.decode(video=0)):
            ydata=np.frombuffer(f.planes[0],dtype=np.uint8).reshape(-1,f.planes[0].line_size)
            code=sum(1<<bit for bit in range(6) if ydata[h//4+40,w//2-320+120*bit]>128)
            assert code==i,(code,i)
    result.update(file=name.name,frame_order=True,wrap=ring[3],slot=ring[2],sha256=hashlib.sha256(name.read_bytes()).hexdigest())
    results.append(result)
    print('PASS SYNTHETIC',w,h,fps,'frame counter 0..',frame_count-1,flush=True)
app_setup()
for v in (1,2):trace(v,capture)
(d/'synthetic.json').write_text(json.dumps(dict(module=build['module'],scope='Native ARM configuration and events, simulated requests, host YUV bars and libx264, synthetic clock, no hardware.',clips=results),indent=2))
