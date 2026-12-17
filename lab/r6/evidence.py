"""Read-only checks on a real clip or a Wonder Lantern WLS1 v3 log.
A matching file format alone cannot prove sensor coverage, AF or camera identity.
"""
from pathlib import Path
from fractions import Fraction
import json,struct,sys
profiles={(3840,2560):Fraction(25),(3216,2160):Fraction(30000,1001)}
def clip(path):
    import av
    with av.open(str(path)) as c:
        if not c.streams.video:raise ValueError('No video stream')
        v=c.streams.video[0];v.codec_context.options={'err_detect':'explode'}
        wh=v.width,v.height
        rate=profiles.get(wh)
        if not rate:raise ValueError(f'Unexpected size {wh}')
        if v.codec_context.name!='h264':raise ValueError('Expected AVC video')
        if v.average_rate!=rate:raise ValueError(f'Average frame rate {v.average_rate} instead of {rate}')
        count=0;last=start=None
        for f in c.decode(v):
            if (f.width,f.height)!=wh or f.is_corrupt or f.pts is None:raise ValueError(f'Invalid frame {count}')
            pts=f.pts*f.time_base
            if not count:start=pts
            if last is not None and pts<=last:raise ValueError(f'Non-increasing time at frame {count}')
            if abs(pts-start-count/rate)>v.time_base:raise ValueError(f'Time discontinuity at {count}')
            count+=1;last=pts
        if count<2 or (v.frames and count!=v.frames):raise ValueError(f'Frame count {count}, expected {v.frames}')
        return dict(size=wh,rate=str(rate),decoded=count,audio_tracks=len(c.streams.audio),
                    scope='Decode, geometry and presentation times only. No camera, AF or sensor inference.')
def spi(data):
    if len(data)!=32+4096*32:raise ValueError('Wrong WLS1 length')
    magic,ver,total,cap,n,seg=struct.unpack_from('<4s5I',data)
    if (magic,ver,cap,n)!=(b'WLS1',3,4096,32):raise ValueError('Need WLS1 v3')
    out=[];missing=0
    for idx in range(max(1,total-cap+1),total+1):
        stored,segment,length,buf=struct.unpack_from('<IHH24s',data,32+((idx-1)%cap)*n)
        if stored!=idx:missing+=1;continue
        if length!=24 or buf[:5]!=b'\x81\x00\x00\x0c\x21':continue
        start,lines=struct.unpack_from('<HH',buf,13)
        out.append(dict(index=idx,segment=segment,start=start,lines=lines))
    return dict(last_segment=seg,missing=missing,overwritten=max(0,total-cap),mode_packets=out,
                scope='Logged serial commands only. No proof of row readout or signal quality.')
if __name__=='__main__':
    if len(sys.argv)<2:raise SystemExit('Pass input MOV/MP4 or WL-SPI.BIN files')
    for name in sys.argv[1:]:
        p=Path(name)
        result=spi(p.read_bytes()) if p.suffix.lower()=='.bin' else clip(p)
        print(p.name,json.dumps(result,indent=2))
