"""Read-only R23 or R22 replay. No camera, firmware, SDK or external executables."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

if sys.flags.optimize:
    raise SystemExit("Re-run without -O and unset PYTHONOPTIMIZE")
args = argparse.ArgumentParser(description=__doc__)
args.add_argument("--video", action="store_true", help="also decode, seek and check YUV markers (PyAV, NumPy)")
args.add_argument("--r22",action="store_true",help="replay original R22 instead")
opts=args.parse_args()
video=opts.video
rev="r22" if opts.r22 else "r23"
lab = Path(__file__).resolve().parent / "lab"
here = lab / ("bench29" if opts.r22 else "bench30")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


record = read(here / "verified.json")
build = read(lab / rev / "build.json")
module = build["module"]
assert module == record["module"] == record["files"]["Z30-"+rev.upper()+"/Z30/MODS/OG.PAT"]
assert module != read(lab / "bench28/verified.json")["module"]
assert len(build["sites"]) == len({s["site"] for s in build["sites"]}) == 44
assert build["sites"] == read(lab / "r19/build.json")["sites"]
for p in [lab / rev / "og.c", lab / rev / "build.json", lab / rev / "menu-offsets.json",
          *sorted((lab / rev).glob("*.py")), *sorted(here.glob("*.py"))]:
    assert sha(p) == record["files"][p.relative_to(lab).as_posix()], p
if video:
    sys.path.insert(0, str(lab / "bench19"))
    from check_native_mov import verify
    import av
    import numpy as np
from copy import deepcopy

# The lab module itself is not distributed. Use its recorded length to check caller ranges.
module_length = 34376 if opts.r22 else 34472
legacy = read(lab / "bench21/controls.json")["cycles"][0]["legacy"]
assert legacy["pages"] == ["Guide", "Snake", "LEVEL", "Dendy test"]
movies = []
frames = rejected = 0
def validate(jobs,H,slot):
    # 30 prefilled. After picking slot 0 it is requeued before the last 10
    # are appended. Require the actual slot order in the submitted batches.
    order=list(range(30))+[0]+list(range(30,40))+list(range(1,30))
    assert [j['output'] for j in jobs]==order[:len(jobs)]
    assert len({j['desc'] for j in jobs})==40
    heads=[j['head'] for j in jobs[:4]]
    assert len(set(heads))==4
    assert len(set(j['sent'] for j in jobs))==len(jobs)
    for i,j in enumerate(jobs):
        src=0x82600000+i%4*0x11a8000
        assert j['frame']==i and j['head']==heads[i%4] and j['next']==heads[(i+1)%4]
        k=j['output']
        assert j['src']==src and j['y']==0x8a600080+k*slot
        assert j['submission']==[j['desc']+24,1,0,0x1009ed8f]
        assert c['created'][k][:2]==[k,j['desc']]
        assert m['samples'][i][:3]==[i,j['y'],j['uv']]
        assert j['uv']-j['y']==((h+20)*3984+255)&~255
        assert j['y'] not in [a['y'] for a in jobs[max(i-8,0):i]]
        assert j['sent']==j['received'] and j['ack']==0x42180801
        assert j['selector']==int(first==1)
        assert j['sync']==[0x42180810]*(first-1)
        assert j['secondary']==[[0x203c0048,4000<<16|H,0x1011bf52]]*(first-1)
        assert j['registers']==[[72,4000<<16|H,0x1011bf52],[768,2,0x1011c2fe],
            [784,src,0x1011c396],[780,6000,0x1011c408],[8,1,0x1011bc7c]]

def markers(f,i):
    def yuv(col):
        result=[]
        for k,p in enumerate(f.planes):
            img=np.frombuffer(p,np.uint8).reshape(-1,p.line_size)
            r,c=(128,col) if not k else (64,col//2)
            result.append(int(img[r-4:r+4,c-4:c+4].mean()))
        return result
    expected=[48+48*(i%4),64+32*(i%4),192-32*(i%4),48+32*(i//4%5),96,160]
    actual=yuv(240)+yuv(440)
    assert max(abs(a-b) for a,b in zip(actual,expected))<=5,(i,actual,expected)
def reject(fn,*args):
    try:fn(*args)
    except AssertionError:
        global rejected
        rejected+=1
        return
    raise AssertionError('undetected corruption')
for first in (1,2):
    folder=here/f'boot-{first}'
    capture=folder/'capture.json'
    assert sha(capture)==record['files'][capture.relative_to(lab).as_posix()]
    d=read(capture)
    if not opts.r22:
        assert d['s112_requests']==[[0x57000040,16]]*5
        assert sha(here/'sensor-modes-s22.json')==record['files']['bench30/sensor-modes-s22.json']
        for j,cy in enumerate(d['cycles']):
            heights=([3174] if not j else [])+[3780,3174]
            assert [v for addr,v,pc in cy['writes'] if addr=='0x2006123c']==[v for h in heights for v in (2,h)]
    assert d['module']==module and d['boot']['statuses']==[0,0,0]
    assert len(d['starts'])==len(d['stops'])==len(d['clips'])==len(d['cycles'])==2
    for v,c,m in zip((first,3-first),d['cycles'],d['clips']):
        w,h,num,den,gop,n,H,slot=(3840,2560,25000,1000,12,48,2688,15418368) if v==1 else (3216,2160,30000,1001,15,60,2268,13028352)
        assert v==c['profile'] and c['legacy']==legacy
        assert c['acks']==[['0x4100027',0],['0x4100028',0]]
        assert c['during']['0x2006123c']==3780 and c['after']['0x2006123c']==3174
        assert c['teardown'][-1][2:]==[0,0x110000,[0]*6]
        assert m['ring']==[0x8a600000,40*slot,slot,40]
        assert c['blocked']==[0xc1885e74]+[0xc2346624+k for k in [0,16,36,40,32,64,96,128]]
        if v==first:
            assert c['delayed']==[c['created'][n-40+i][1] for i in range(3)]
            states=([(37,3,3),(38,2,3),(39,1,3),(39,1,2),(39,1,1),(39,1,0)] if first==1 else
                    [(37,3,3),(37,3,2),(37,3,1),(37,3,0),(38,2,0),(39,1,0)])
            expected=[]
            for j,(available,held,pending) in enumerate(states):
                actions=['STOP',*('LLFFF' if first==1 else 'FFFLL')]
                for event in ([actions[j],'REC denied'] if j<5 else [actions[j]]):
                    expected.append([event,[available,held,0,pending],0x2c0000])
            expected.append(['retry with busy DMA',[0,0,0,0],0])
            assert c['delay_trace']==expected
        else:
            assert c['delayed']==c['delay_trace']==[]
        owners=c['ownership']
        assert [r[0] for r in owners]==['create','clear','free']
        assert all(0xd0110000<=r[1]<0xd0110000+module_length for r in owners)
        assert [r[2:] for r in owners]==[[k,[k,0,0,0],0x2c0000] for k in (0,40,0)]
        jobs=c['jobs']
        assert n==len(jobs)==c['frames']==m['decoded']
        assert len(c['created'])==40 and len(m['samples'])==n
        validate(jobs,H,slot)
        for field in ('head','src','y','received','registers','ack','output','desc','uv','submission'):
            bad=deepcopy(jobs)
            if field=='registers':bad[40][field][3][1]=5999
            elif field=='submission':bad[40][field][3]=0x100a6a07
            elif field=='received':bad[40][field]=bad[36][field]
            else:bad[40][field]^=128
            reject(validate,bad,H,slot)
        path=folder/f'SYNTHETIC-Z30-MOVFS-{w}x{h}-{n}.mov'
        assert sha(path)==sha(lab/'bench28'/folder.name/path.name)
        assert path.name==m['file'] and m['sha256']==sha(path)
        assert sha(path)==record['files'][path.relative_to(lab).as_posix()]
        frames+=n
        if not video:continue
        check=verify(path,w,h,num,den,gop,n)
        with av.open(str(path)) as cont:
            for i,f in enumerate(cont.decode(video=0)):
                markers(f,i)
                if i==0:
                    reject(markers,f,1)
                    reject(markers,f,4)
            assert i==n-1
        check['file']=path.relative_to(here).as_posix()
        movies.append(check)

assert frames == record['stats']['frames'] == 216
assert rejected == (48 if video else 40)
if video:
    assert movies == record['movies']
    assert sum(len(m['seek_frames']) for m in movies) == 16
    print('PASS 216 frames decoded, 16 seeks and YUV markers')
print('PASS',rev.upper(),'/ 44 sites / 2 boot traces / 4 synthetic MOV hashes /', rejected, 'negative tests')

