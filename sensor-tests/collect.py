"""Inspect your own stock camera MOV/MP4. No camera, file or setting is modified."""
from pathlib import Path
import argparse, hashlib, json, statistics
from fractions import Fraction
import av
import numpy as np

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def inspect(path,count):
    if path.suffix.lower() not in ('.mov','.mp4') or not path.is_file():
        raise ValueError('Select an existing local MOV or MP4')
    checksum=digest(path)
    reference=Path(__file__).resolve().with_name('synthetic-sha256.json')
    known=checksum in json.loads(reference.read_bytes())
    frames=[]
    pts=[]
    with path.open('rb') as src, av.open(src,format='mov',options={'enable_drefs':'0'}) as m:
        if not m.streams.video:raise ValueError('No video stream')
        s=m.streams.video[0]
        ctx=s.codec_context
        result=dict(sha256=checksum,origin='known lab sample' if known else 'unverified',
            codec=ctx.name,stream_width=ctx.width,stream_height=ctx.height,
            fps=str(s.average_rate) if s.average_rate else None,
            container_frame_count=s.frames or None,time_base=str(s.time_base),
            duration_seconds=float(s.duration*s.time_base) if s.duration else None)
        for f in m.decode(s):
            if f.pts is not None:pts.append(Fraction(f.pts)*f.time_base)
            y=f.to_ndarray(format='gray')
            rows=y.mean(axis=1)
            frames.append(dict(pts=f.pts,width=f.width,height=f.height,
                brightness=round(float(rows.mean()),3),
                row_step_p99=round(float(np.percentile(np.abs(np.diff(rows)),99)),3) if len(rows)>1 else None))
            if len(frames)>=count:break
    if not frames:raise ValueError('No decodable frames')
    diff=[float(b-a)*1000 for a,b in zip(pts,pts[1:])]
    valid=len(pts)==len(frames) and len(frames)>1
    result.update(decoded=len(frames),sample=frames,
        increasing_pts=all(d>0 for d in diff) if valid else None,
        median_frame_ms=round(statistics.median(diff),4) if valid else None,
        max_frame_ms=round(max(diff),4) if valid else None,
        note='First frames only. Adjacent row brightness also depends on scene and lighting. No inference of AF, sensor readout, camera model or SD reliability.')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('movie',type=Path)
    p.add_argument('report',type=Path)
    p.add_argument('--frames',type=int,default=60)
    a=p.parse_args()
    if not 1<=a.frames<=600:p.error('Use 1 to 600 frames')
    if a.report.suffix.lower()!='.json':p.error('Use a new .json file')
    if a.report.exists():p.error('Report exists')
    info=inspect(a.movie,a.frames)
    with a.report.open('x',encoding='utf8') as out:json.dump(info,out,indent=2)
    print({k:v for k,v in info.items() if k!='sample'})
