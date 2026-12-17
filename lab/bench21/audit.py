"""Check outer and inner state machines against the R16 traces and decode each sample."""
import sys,json,hashlib
from pathlib import Path
if sys.flags.optimize:raise RuntimeError('Assertions required')
here=Path(__file__).resolve().parent
lab=here.parent
def read(f):return json.loads(f.read_bytes())
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
prior=lab/'bench20/verified.json'
for rel,want in read(prior)['files'].items():assert digest(lab/rel)==want,rel
action=sys.argv[1]
if action=='inputs':sys.exit()
assert action in ('save','check')
sys.path.insert(0,str(lab/'bench19'))
from check_native_mov import verify
inputs=[prior,here/'controller.py',here/'audit.py',lab/'check-bench21.ps1',here/'controls.json']
d=read(inputs[-1])
assert d['build']==read(lab/'r16/build.json')
assert d['build']['module']==read(prior)['module']
assert d['boot']['power']==[['0x100efb30',4,1]] and d['boot']['statuses']==[0,0,0]
checks=[]
for idx,((v,n),cycle,start,stop,attempt,clip) in enumerate(zip([(1,36),(2,45),(1,54),(2,66)],d['cycles'],d['starts'],d['stops'],d['attempts'],d['clips'],strict=True)):
    shape=(3840,2560,25000,1000,12) if v==1 else (3216,2160,30000,1001,15)
    assert cycle['profile']==v and cycle['frames']==n and cycle['menu']['applied']
    assert cycle['menu']['selection'][1][1]==('3840x2560 25p' if v==1 else '3216x2160 30p')
    assert cycle['legacy']==dict(pages=['Guide','Snake','LEVEL','Dendy test'],draw_or_alloc=[],view_kind=1)
    assert cycle['ui']==[
        ['idle_stop_rejected','0x10230d06',1],
        ['duplicate_rejected','0x10230ccc',0],
        ['task','0x1022e102',0],['transition',0,2],['request','0x101626aa','0x102285a9'],
        ['notify','0x415001a',0],['task','0x1022618e',2],['transition',2,3],['response','0x4100027',0],
        ['duplicate_rejected','0x10230d06',1],
        ['task','0x1022e16a',3],['transition',3,5],['request','0x101626e4','0x1022e19b'],
        ['notify','0x415001b',0],['task','0x102260c6',5],['transition',5,6],['request','0x101626f6','0x1022612f'],
        ['notify','0x415001c',0],['task','0x10225fa2',6],['transition',6,0],['response','0x4100028',0],
        ['external','0xc2a179e4',1]]
    trace=cycle['trace']
    assert [a for k,f,a in trace if k=='callback' and f=='0x10156366']==[f'000{i}' for i in (1,2,3,4,5,6,7,0)]
    assert ['half_closed','0x10' if idx<2 else '0x20',1] in trace
    req,info,buf=cycle['objects']
    assert len({0,req,info,buf})==4 and cycle['releases']==[['0x10141b38',req],['0x10146c10',buf],['0x10143cc2',info]]
    for phase,rate,rows,window in [(start,6-v,[20,21],[2,3780]),(stop,4,[12,13],[308,3174])]:
        assert phase['choice']==v and phase['input']==4 and phase['rate']==rate
        assert phase['rows']==rows and phase['window']==window and phase['statuses']==[0,0,0]
    assert attempt['result']==0 and attempt['returned']==n and attempt['profile']==v
    assert attempt['leases']==attempt['freed'] and len(attempt['leases'])==6
    assert attempt['frame_events']==[[i,6-v,i+2] for i in range(-1,n)]
    assert attempt['ui']['checked'] and attempt['acks']==[65536,131072,524288]
    assert clip['outstanding_at_stop']==(0 if idx<2 else 7)
    path=here/f'SYNTHETIC-Z30-MOVFS-{shape[0]}x{shape[1]}-{n}.mov'
    inputs.append(path)
    assert path.name==clip['file'] and digest(path)==clip['sha256']
    checks.append(verify(path,*shape,n))
summary=dict(module=d['build']['module'],cycles=len(checks),rejected=3*len(checks),
    decoded=sum(len(x['counters']) for x in checks),seeks=sum(len(x['seek_frames']) for x in checks),
    scope='C1.20 emulation, software UI requests. Virtual peripherals, synthetic source and H.264. No camera test.',
    movies=checks,files={p.relative_to(lab).as_posix():digest(p) for p in inputs})
manifest=here/'verified.json'
if action=='save':manifest.write_text(json.dumps(summary,indent=2))
else:assert read(manifest)==summary
print('PASS',action,{k:v for k,v in summary.items() if k not in ('movies','files','scope')})
