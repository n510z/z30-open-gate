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
prev=lab/'r8/verified.json'
r8=data(prev)
for k,v in r8['files'].items():assert digest(lab/'Z30-R8'/k)==v,k
for k,v in r8['reports'].items():assert digest(lab/'r8'/(k+'.json'))==v,k
for k,v in r8['test_sources'].items():
    assert digest((lab if k.endswith('.ps1') else lab/'r8')/k)==v,k
if sys.argv[1]=='inputs':sys.exit()
report=here/'recovery.json'
r=data(report)
assert r['build']==data(lab/'r8/build.json')
inputs=[prior,prev,here/'profile-r7.json',here/'profile-r8.json',lab/'check-bench10.ps1',report,*sorted(here.glob('*.py'))]
assert len(r['attempts'])==8 and len(r['clips'])==len(r['cases'])==4
a,b=map(data,inputs[2:4])
assert a['module']==data(lab/'r7/verified.json')['module'] and b['module']==r8['module']==r['build']['module']
assert len(a['runs'])==len(b['runs'])==len(b['retry'])==4 and len(b['negative'])==10
assert len(r['startup'])==8 and len(b['sweeps'])==2
for i,rec in enumerate(r['startup']):
    idx=i%4
    v=idx//2+1
    branch=i%2
    rate=6-v
    assert rec['choice']==v and rec['branch']==branch and rec['input']==3+v and rec['rate']==rate
    assert rec['status']==0 and rec['line_parameter']==490 and rec['transfers']==15
    assert [rec['lines_per_period'],rec['period_us']]==[[5876,39989],[4902,33360]][v-1]
    assert rec['rows']==[20,21] and rec['window']==[2,3780]
    cmds=[4,5,6] if branch else [7,4,5,6]
    assert rec['events']==[['rate',rate]]*2+[['command',k] for k in cmds]+[['row',20],['row',21]]
    old=a['runs'][idx]
    assert old['input']==old['rate']==3+v and old['branch']==branch and old['rows']==rec['rows']
    assert old['window']==[308,3174] and not old['status']
    assert rec==dict(b['runs'][idx],choice=v)
    assert b['retry'][idx]['status']==(0 if branch else 2)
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
    startup_events=8,negative_requests=10,line_samples=48,attempts=8,retries=len(checks),released_pools=sum(len(a['freed']) for a in r['attempts']),
    frames=sum(len(x['counters']) for x in checks),seeks=sum(len(x['seek_frames']) for x in checks),
    clips=checks,files={f.relative_to(lab).as_posix():digest(f) for f in inputs})
assert (result['frames'],result['seeks'],result['released_pools'])==(210,16,48)
target=here/'verified.json'
if sys.argv[1]=='save':target.write_text(json.dumps(result,indent=2))
else:assert sys.argv[1]=='check' and data(target)==result
print('PASS 4 fault/retry pairs, 48 pool releases, 210 decoded frames and 16 seeks')
