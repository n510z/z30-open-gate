"""Validate the recovery traces, reference profile, source hashes and decoded outputs."""
from pathlib import Path
import sys,json,hashlib
here=Path(__file__).resolve().parent
lab=here.parent
sys.path.append(str(lab/'bench8'))
from check_mov import verify,digest
def data(f):return json.loads(f.read_bytes())
assert not sys.flags.optimize
prior=lab/'bench8/verified.json'
for rel,want in data(prior)['files'].items():
    assert digest(lab/rel)==want,rel
prev=lab/'r10/verified.json'
r10=data(prev)
for k,v in r10['files'].items():assert digest(lab/'Z30-R10'/k)==v,k
for k,v in r10['reports'].items():assert digest(lab/'r10'/(k+'.json'))==v,k
for k,v in r10['test_sources'].items():
    assert digest((lab if k.endswith('.ps1') else lab/'r10')/k)==v,k
if sys.argv[1]=='inputs':sys.exit()
report=here/'recovery.json'
r=data(report)
assert r['build']==data(lab/'r10/build.json')
inputs=[prior,prev,here/'profile-r7.json',here/'profile-r10.json',lab/'check-bench12.ps1',report,*sorted(here.glob('*.py'))]
assert len(r['attempts'])==8 and len(r['clips'])==len(r['cases'])==4
a,b=map(data,inputs[2:4])
assert a['module']==data(lab/'r7/verified.json')['module'] and b['module']==r10['module']==r['build']['module']
assert len(a['runs'])==len(b['runs'])==len(b['retry'])==4 and len(b['negative'])==10
inputs.extend([here/'denied.json',here/'guard.json'])
denied,guard=map(data,inputs[-2:])
assert denied['module']==guard['module']==r10['module']
assert [row[2] for row in guard['cases']]==[0,0,0,0,1,2]
assert len(denied['denials'])==10
for i,entry in enumerate(denied['denials']):
    case=['bad_timing','bad_tag','spi','timeout','retry_pending'][i%5]
    assert entry['case']==case and entry['v']==1+i//5 and entry['files']==[]
    assert entry['codes'][-1]==['0x43040104',1] and ['0x43040109',3] in entry['codes']
    if case=='spi':
        assert entry['statuses']==[0,0,2,0,0,0] and entry['windows']==[[2,3780],[308,3174]]
    else:
        assert not entry['windows'] and not entry['scheduled']
        assert entry['waiting']==([32] if i%5>=3 else [])
        if i%5>=3:assert entry['sleeps']==100
assert len(r['startup'])==len(r['restores'])==8 and len(b['sweeps'])==2
for i,(start,stop) in enumerate(zip(r['startup'],r['restores'],strict=True)):
    idx=i%4
    v=idx//2+1
    old=a['runs'][idx]
    assert old['input']==old['rate']==3+v and old['branch']==idx%2 and old['rows']==[20,21]
    assert old['window']==[308,3174] and old['status']==0
    for rec,on in ((start,True),(stop,False)):
        rate=6-v if on else 3+v
        rows=[20,21] if on else [12,13]
        assert rec['choice']==v and rec['input']==3+v and rec['rate']==rate
        assert rec['statuses']==[0,0,0] and rec['line_parameter']==490 and rec['transfers']==15
        assert [rec['lines_per_period'],rec['period_us']]==[[4902,33360],[5876,39989]][rate-4]
        assert rec['rows']==rows and rec['window']==([2,3780] if on else [308,3174])
        assert rec['events']==[['rate',rate]]*3+[['command',k] for k in (4,5,6)]+[['row',j] for j in rows]
        assert rec['descriptor_unchanged'] and len(rec['schedule'])==1
        bit,wait,lr=rec['schedule'][0]
        assert bit==32 and wait==(1 if i<4 else 4)
        assert 0xd0110000<=int(lr,16)<0xd0110000+(lab/'Z30-R10/Z30/MODS/OG.PAT').stat().st_size
    for key in ('window','rows','period_us','lines_per_period','rate','input'):
        assert start[key]==b['runs'][idx][key]
    assert b['retry'][idx]['status']==(0 if idx%2 else 2)
for sweep,limit in zip(b['sweeps'],[760,634],strict=True):
    assert len(sweep)==24
    assert all(us==n*k//72 and (n>=3780)==(k<=limit) for k,n,us in sweep)
    assert {limit,limit+2} <= {k for k,n,us in sweep}
checks=[]
for i,(case,c) in enumerate(zip(r['cases'],r['clips'],strict=True)):
    v=i%2+1
    n=45 if i<2 else 60
    w,h,num,den,gop=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
    assert case['recorder']==[w,h,den,num,0,gop] and case['choice']==v
    fault,ok=r['attempts'][2*i:2*i+2]
    assert fault['case']==('unequal_pitch' if i<2 else 'missing_aud')
    assert ok['case']==('retry_pitch' if i<2 else 'retry_nal')
    assert fault['returned']==(9 if i<2 else gop) and fault['polls']==(100 if i<2 else 0)
    assert ok['returned']==n and ok['polls']==0
    for run,result in ((fault,1),(ok,0)):
        assert run['profile']==v and run['result']==result and run['acks']==[65536,131072,524288]
        assert run['leases']==run['freed'] and [k for _,k in run['leases']]==[46,47,52,51,48,49]
        assert len(set(p for p,_ in run['leases']))==6
        assert run['banks']==r['attempts'][0]['banks'] and run['banks'][0][1]==192*1024*1024
        intervals=sorted(run['banks']+[[c['ring'][0],c['ring'][1]],[c['workspace'][2],c['workspace'][3]*3+32768]])
        assert all(sum(a)<=b[0] for a,b in zip(intervals,intervals[1:]))
        codes=[(int(p,16)-0x43040100,b) for t,p,b in run['trace'] if t=='broadcast']
        assert codes==[(0,0)]+([(9,3),(10,0)] if result else [])+[(1,0),(2,0),(3,0),(2,0),(4,result)]
        pending=[];signals=set()
        for tag,a,b in run['trace']:
            if tag=='wait':pending.append((a,b))
            if tag=='signal':
                assert (a,b) in pending and (a,b) not in signals
                signals.add((a,b))
            if tag=='resume':
                assert pending.pop()==(a,b)
                signals.remove((a,b))
        assert not pending and not signals
    assert c['worker']==[[1,3],[8,4],[2,5],[256,6],[4,0]] and len(c['avc_writes'])==89
    assert c['decoded']==n and len(c['samples'])==n and c['samples'][-1][-1]==0
    assert c['workspace'][0]==ok['banks'][0][0]
    path=here/c['file']
    assert digest(path)==c['sha256']
    checks.append(verify(path,w,h,num,den,gop,n))
    inputs.append(path)
result=dict(scope='Bench only. No physical sensor, hardware encoder or SD card.',module=r['build']['module'],
    autonomous_starts=8,guard_cases=6,automatic_restores=8,rejections=10,negative_requests=10,line_samples=48,attempts=8,retries=len(checks),released_pools=sum(len(a['freed']) for a in r['attempts']),
    frames=sum(len(x['counters']) for x in checks),seeks=sum(len(x['seek_frames']) for x in checks),
    clips=checks,files={f.relative_to(lab).as_posix():digest(f) for f in inputs})
assert (result['frames'],result['seeks'],result['released_pools'])==(210,16,48)
target=here/'verified.json'
if sys.argv[1]=='save':target.write_text(json.dumps(result,indent=2))
else:assert sys.argv[1]=='check' and data(target)==result
print('PASS 8 automatic starts and restores, 10 rejected starts, 4 fault/retry pairs, 48 pool releases, 210 decoded frames and 16 seeks')
