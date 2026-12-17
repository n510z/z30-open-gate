"""Independent atom, index, decoder, seek and image checks for the native mux test."""
import sys,json,struct,hashlib
from pathlib import Path
import av,numpy as np
from fractions import Fraction
root=Path(__file__).resolve().parent
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def atoms(b,start=0,end=None):
    if end is None:end=len(b)
    while start<end:
        size,tag=struct.unpack_from('>I4s',b,start)
        assert 8<=size<=end-start
        yield tag,start,size
        start+=size
    assert start==end
def child(b,*keys):
    a=0;end=len(b)
    for k in keys:
        (tag,off,n),=[item for item in atoms(b,a,end) if item[0]==k.encode()]
        a=off+8;end=off+n
    return b[a:end]
def ints(b):return list(struct.unpack('>%dI'%(len(b)//4),b))
def inspect(b,w,h,num,den,gop,count):
    top=list(atoms(b))
    assert [a[0] for a in top]==[b'ftyp',b'moov',b'free',b'mdat']
    assert child(b,'ftyp')[:4]==b'qt  '
    track=('moov','trak')
    tkhd=child(b,*track,'tkhd')
    assert ints(tkhd[-8:])==[w<<16,h<<16]
    mdia=(*track,'mdia')
    assert ints(child(b,*mdia,'mdhd')[12:20])==[num,count*den]
    table=lambda tag:child(b,*mdia,'minf','stbl',tag)
    stsd=table('stsd')
    assert stsd[12:16]==b'avc1' and struct.unpack_from('>HH',stsd,40)==(w,h)
    assert child(stsd[94:],'avcC')[0]==1
    assert ints(table('stts'))==[0,1,count,den]
    keys=list(range(0,count,gop))
    assert ints(table('stss'))==[0,len(keys),*[i+1 for i in keys]]
    sizes=ints(table('stsz'))
    assert sizes[:3]==[0,0,count]
    pos=top[-1][1]+8
    offsets=[]
    for i,n in enumerate(sizes[3:]):
        offsets.append(pos)
        assert b[pos:pos+5]==b'\0\0\0\2\x09'
        assert int.from_bytes(b[pos+6:pos+10],'big')==n-10
        assert b[pos+10]&31==(5 if i in keys else 1)
        pos+=n
    assert pos==len(b)
    assert ints(table('stco'))==[0,len(keys),*[offsets[i] for i in keys]]
    return keys,offsets
def counter(frame):
    a=frame.planes[0]
    y=np.frombuffer(a,dtype=np.uint8).reshape(-1,a.line_size)
    mid=frame.height//2
    assert y[mid,:8].max()<32 and y[mid,frame.width-8:frame.width].min()>215
    return sum(1<<i for i in range(8) if y[frame.height//4+40,frame.width//2-440+120*i]>128)
def verify(f,w,h,num,den,gop,count):
    keys,offsets=inspect(f.read_bytes(),w,h,num,den,gop,count)
    with av.open(str(f)) as c:
        v,=c.streams.video
        assert len(c.streams)==1 and v.frames==count and v.duration==count*den
        assert v.average_rate==Fraction(num,den) and v.time_base==Fraction(1,num)
        packets=[(p.pos,p.pts,p.is_keyframe) for p in c.demux(v) if p.size]
        assert packets==[(p,i*den,i in keys) for i,p in enumerate(offsets)]
    with av.open(str(f)) as c:
        v=c.streams.video[0]
        v.codec_context.options={'err_detect':'explode'}
        ids=[]
        for i,x in enumerate(c.decode(v)):
            assert not x.is_corrupt and x.pts==i*den and (x.width,x.height)==(w,h)
            ids.append(counter(x))
        assert ids==list(range(count))
        for i in reversed(keys):
            c.seek(i*den,stream=v)
            x=next(c.decode(v))
            assert x.pts==i*den and counter(x)==i
    print('PASS',f.name,count,'frames, seek',keys)
    return dict(name=f.name,sha256=digest(f),dimensions=[w,h],rate=[num,den],seek_frames=keys,counters=ids)
if __name__=='__main__':
    assert not sys.flags.optimize
    r=json.loads((root/'mux.json').read_bytes())
    assert r['build']==json.loads((root.parent/'r7/build.json').read_bytes())
    kit=root.parent/'Z30-R7'
    for k,file in [('rom','EG209020.BIN'),('core','Z30/WL.PATCH'),('module','Z30/MODS/OG.PAT')]:
        assert digest(kit/file)==r['build'][k]
    results=[]
    for case,clip,count,fmt in zip(r['cases'],r['clips'],[60,60,189,189],[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)]*2,strict=True):
        w,h,num,den,gop=fmt
        assert case['recorder']==[w,h,den,num,0,gop] and case['coherent']
        assert clip['ack']==[65536,131072,524288] and clip['ring'][3]==40
        path=root/clip['file']
        assert digest(path)==clip['sha256']
        assert clip['outstanding_at_stop']==(7 if count==189 else 0)
        assert clip['worker']==[[1,3],[8,4],[2,5],[256,6],[4,0]]
        assert len(clip['avc_writes'])==89 and clip['decoded']==count
        assert clip['groups']==[gop]*(count//gop)+([count%gop] if count%gop else [])
        base,extent,stride,depth=clip['ring']
        assert stride*depth<=extent and depth==40
        assert [(lane,idx) for lane,idx,_ in clip['batches']]==[(i%2,i*3) for i in range(count//3)]
        assert len(clip['samples'])==count
        for j,(i,y,uv,submitted,returned,ms,live) in enumerate(clip['samples']):
            assert j==i and y==base+(i%depth)*stride+128 and y+w*h<=uv and uv+w*h//2<=y-128+stride
            assert returned==i+1 and submitted==returned+live and 0<=live<=9
            if returned%3==0:assert abs(ms-1000*den*returned/num)<=1
        assert submitted==count and live==0
        assert [end for end,cost in clip['credits']]==list(np.cumsum(clip['groups']))
        assert all(276<cost<0x800000 for _,cost in clip['credits'])
        results.append(verify(path,*fmt,count))
    (root/'checks.json').write_text(json.dumps(dict(clips=results,report=digest(root/'mux.json'),
        scope='Synthetic video without audio. Does not validate camera hardware.'),indent=2))
