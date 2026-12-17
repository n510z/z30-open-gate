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
    # Nikon allows 8 bytes for the extended size with co64 even on a
    # short file. Compute sample offsets from mdat independently of stco/co64.
    indices=[tag for tag,_,_ in atoms(child(b,*mdia,'minf','stbl')) if tag in (b'stco',b'co64')]
    assert len(indices)==1
    wide=indices[0]==b'co64'
    pos=top[-1][1]+8
    if wide:
        assert b[pos:pos+8]==bytes(8)
        pos+=8
    assert sum(sizes[3:])==len(b)-pos and len(sizes)==count+3
    offsets=[]
    for i,n in enumerate(sizes[3:]):
        offsets.append(pos)
        assert b[pos:pos+5]==b'\0\0\0\2\x09'
        assert int.from_bytes(b[pos+6:pos+10],'big')==n-10
        assert b[pos+10]&31==(5 if i in keys else 1)
        pos+=n
    assert pos==len(b)
    index=table(indices[0].decode('ascii'))
    assert ints(index[:8])==[0,len(keys)]
    fmt='>%d%s'%(len(keys),'Q' if wide else 'I')
    assert struct.unpack(fmt,index[8:])==tuple(offsets[i] for i in keys)
    return keys,offsets,indices[0].decode('ascii')

def counter(frame):
    a=frame.planes[0]
    y=np.frombuffer(a,dtype=np.uint8).reshape(-1,a.line_size)
    mid=frame.height//2
    assert y[mid,:8].max()<32 and y[mid,frame.width-8:frame.width].min()>215
    return sum(1<<i for i in range(8) if y[frame.height//4+40,frame.width//2-440+120*i]>128)
def verify(f,w,h,num,den,gop,count):
    raw=f.read_bytes()
    spec=(w,h,num,den,gop,count)
    keys,offsets,index=inspect(raw,*spec)
    # Verify that neither a bogus first chunk pointer nor a damaged
    # reserved word / sample prefix can sneak through decode-only checks.
    for at in (raw.index(index.encode('ascii'))+12,raw.index(b'mdat')+4):
        bad=bytearray(raw)
        bad[at]^=1
        try:inspect(bad,*spec)
        except AssertionError:pass
        else:raise AssertionError(('corrupt MOV accepted',f,at))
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
    return dict(index=index,name=f.name,sha256=digest(f),dimensions=[w,h],rate=[num,den],seek_frames=keys,counters=ids)
