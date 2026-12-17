"""Independent verification of R19 inputs, virtual geometry and synthetic clips."""
import sys,json,hashlib
from pathlib import Path
if sys.flags.optimize:raise RuntimeError('Assertions required')
here=Path(__file__).resolve().parent
lab=here.parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
prior=lab/'bench25/verified.json'
for name,h in read(prior)['files'].items():assert sha(lab/name)==h,name
artifacts=[prior,lab/'check-bench26.ps1',*sorted(here.glob('*.py'))]
module=read(prior)['module']
assert module==sha(lab/'Z30-R19/Z30/MODS/OG.PAT')
action=sys.argv[1]
if action=='inputs':sys.exit()
assert action in ('check','save')
sys.path.insert(0,str(lab/'bench19'))
from check_native_mov import verify
import av,numpy as np
from copy import deepcopy
legacy=read(lab/'bench21/controls.json')['cycles'][0]['legacy']
movies=[]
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
    except AssertionError:return
    raise AssertionError('undetected corruption')
for first in (1,2):
    folder=here/f'boot-{first}'
    artifacts.append(folder/'capture.json')
    d=read(artifacts[-1])
    assert d['module']==module and d['boot']['statuses']==[0,0,0]
    assert len(d['starts'])==len(d['stops'])==len(d['clips'])==len(d['cycles'])==2
    for v,c,m in zip((first,3-first),d['cycles'],d['clips']):
        w,h,num,den,gop,n,H,slot=(3840,2560,25000,1000,12,48,2688,15418368) if v==1 else (3216,2160,30000,1001,15,60,2268,13028352)
        assert v==c['profile'] and c['legacy']==legacy
        assert c['acks']==[['0x4100027',0],['0x4100028',0]]
        assert c['during']['0x2006123c']==3780 and c['after']['0x2006123c']==3174
        assert c['teardown'][-1][2:]==[0,0x110000,[0]*6]
        assert m['ring']==[0x8a600000,40*slot,slot,40]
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
        assert sha(path)==sha(lab/'bench25'/folder.name/path.name)
        assert path.name==m['file'] and m['sha256']==sha(path)
        artifacts.append(path)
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
for i in (0,1):assert movies[i]['sha256']==movies[3-i]['sha256']
stats=dict(clips=len(movies),frames=sum(len(x['counters']) for x in movies),
           seeks=sum(len(x['seek_frames']) for x in movies),negative_tests=12*len(movies))
summary=dict(module=module,scope='C1.20 ARM input and YUV output queues, recording callback. Synthetic pixels, software transform, host H.264.',stats=stats,
    movies=movies,files={p.relative_to(lab).as_posix():sha(p) for p in artifacts})
manifest=here/'verified.json'
if action=='check':assert read(manifest)==summary
else:manifest.write_text(json.dumps(summary,indent=2))
print('PASS',action,stats)
