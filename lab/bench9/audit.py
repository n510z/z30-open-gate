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
if sys.argv[1]=='inputs':sys.exit()
report=here/'recovery.json'
r=data(report)
assert r['build']==data(lab/'r7/build.json')
inputs=[prior,lab/'check-bench9.ps1',report,*sorted(here.glob('*.py'))]
assert len(r['attempts'])==8 and len(r['clips'])==len(r['cases'])==4
checks=[]
for i,(case,c) in enumerate(zip(r['cases'],r['clips'],strict=True)):
    v=i%2+1
    n=45 if i<2 else 60
    w,h,num,den,gop=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
    assert case['recorder']==[w,h,den,num,0,gop] and case['choice']==v and case['coherent']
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
    attempts=8,retries=len(checks),released_pools=sum(len(a['freed']) for a in r['attempts']),
    frames=sum(len(x['counters']) for x in checks),seeks=sum(len(x['seek_frames']) for x in checks),
    clips=checks,files={f.relative_to(lab).as_posix():digest(f) for f in inputs})
assert (result['frames'],result['seeks'],result['released_pools'])==(210,16,48)
target=here/'verified.json'
if sys.argv[1]=='save':target.write_text(json.dumps(result,indent=2))
else:assert sys.argv[1]=='check' and data(target)==result
print('PASS 4 fault/retry pairs, 48 pool releases, 210 decoded frames and 16 seeks')
