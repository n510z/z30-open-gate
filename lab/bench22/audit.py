"""R16/R17 restoration regression checks. Validate sources, control traces and decoded pixels."""
import sys,json,hashlib
from pathlib import Path
if sys.flags.optimize:raise RuntimeError('Assertions required')
here=Path(__file__).resolve().parent
lab=here.parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
prior=lab/'bench21/verified.json'
for name,h in read(prior)['files'].items():assert sha(lab/name)==h,name
artifacts=[prior,lab/'check-bench22.ps1',*sorted(here.glob('*.py'))]
modules={}
for rev in ('r16','r17'):
    folder=lab/rev
    manifest=folder/'verified.json'
    artifacts.append(manifest)
    m=read(manifest)
    modules[rev]=m['module']
    for k,h in m['files'].items():assert sha(lab/('Z30-'+rev.upper())/k)==h,k
    for k,h in m['reports'].items():assert sha(folder/(k+'.json'))==h,k
    for k,h in m['test_sources'].items():assert sha((lab if k.endswith('.ps1') else folder)/k)==h,k
    assert m['module']==m['files']['Z30/MODS/OG.PAT']
assert modules['r16']==read(prior)['module']!=modules['r17']
old=read(lab/'r16/build.json')
build=read(lab/'r17/build.json')
assert build['rom']==old['rom']
assert sorted((a['site'],a['length']) for a in build['sites'])==sorted([(a['site'],a['length']) for a in old['sites']]+[('0x10230ccc',8)])
action=sys.argv[1]
if action=='inputs':sys.exit()
assert action in ('check','save')
sys.path.insert(0,str(lab/'bench19'))
from check_native_mov import verify
movies=[]
def verify_clip(folder,clip,v,n):
    shape=(3840,2560,25000,1000,12) if v==1 else (3216,2160,30000,1001,15)
    path=folder/f'SYNTHETIC-Z30-MOVFS-{shape[0]}x{shape[1]}-{n}.mov'
    assert path.name==clip['file'] and clip['sha256']==sha(path)
    assert path not in artifacts and n==clip['decoded']
    artifacts.append(path)
    check=verify(path,*shape,n)
    check['file']=path.relative_to(here).as_posix()
    movies.append(check)
baseline=read(lab/'bench21/controls.json')
folder=here/'r17/alternate'
artifacts.append(folder/'controls.json')
alt=read(artifacts[-1])
assert alt['build']==build and alt['clips']==baseline['clips']
for cycle,ref,clip in zip(alt['cycles'],baseline['cycles'],alt['clips'],strict=True):
    assert cycle['menu']['selection'][0]==['N510Z Open Gate 0.17','On']
    assert {**cycle,'menu':ref['menu']}==ref
    verify_clip(folder,clip,cycle['profile'],cycle['frames'])
failed=[0,0,2]
success=[0,0,0]
normal=[308,3174]
acks=[['0x4100027',0],['0x4100028',0]]
for v in (1,2):
    for rev,case in [('r16','once'),('r17','once'),('r17','persistent'),('r17','late')]:
        folder=here/rev
        artifacts.append(folder/f'{case}-{v}.json')
        d=read(artifacts[-1])
        assert (d['profile'],d['revision'],d['case'],d['module'])==(v,rev,case,modules[rev])
        assert d['boot']['power']==[['0x100efb30',4,1]] and d['boot']['statuses']==success
        rec=d['recording']
        check=d['checks']
        first=rec['snapshot']
        idx=('once','persistent','late').index(case)
        n=([36,48,60] if v==1 else [45,60,75])[idx]
        assert rec['frames']==n and first['choice']==v
        if rev=='r16':
            assert first['cache']==8 and first['results']==failed and first['commits']==[8]
            assert check==dict(manual_reset=True)
            recordings=[rec]
        else:
            recordings=[rec,rec['retry']]
            assert rec['retry']['frames']==n+3*(idx+1)
            assert [x['code'] for x in rec['isp']]==[8,4]
            assert all(len(x['writes'])==88 for x in rec['isp'])
            last=rec['retry']['snapshot']
            assert last['results']==success and last['commits']==[8,4] and last['cache']==4
            assert last['windows']==[normal] and not last['pending']
            assert len(d['stops'])==1 and d['stops'][0]['rate']==v+3
            if case=='once':
                assert first['cache']==4 and first['commits']==[8,4]
                assert first['results']==failed+success and first['windows']==[normal,normal]
            else:
                assert first['cache']==8 and first['commits']==[8]
                assert check['admitted']['cache']==4
                if case=='persistent':
                    assert first['results']==failed*2
                    assert check['busy_bus']==check['changed_descriptor']
                    assert check['busy_bus']['results']==failed*3 and check['busy_bus']['cache']==8
                    assert check['admitted']['statuses']==failed*3+success
                else:
                    assert first==check['late'] and first['waits']==100 and first['pending']==[32]
                    assert not first['windows'] and first['results']==[0]
                    assert check['delivered']['windows']==check['admitted']['windows']==[normal]
                    assert check['delivered']['results']==check['admitted']['statuses']==success
        for start,c,clip in zip(d['starts'],recordings,d['clips'],strict=True):
            assert start['window']==[2,3780] and start['rate']==6-v and start['statuses']==success
            assert c['legacy']==baseline['cycles'][0]['legacy']
            assert c['leases']==c['freed'] and len(c['leases'])==6
            pkt,info,image=c['objects']
            assert c['releases']==[['0x10141b38',pkt],['0x10146c10',image],['0x10143cc2',info]]
            assert c['snapshot']['acks']==acks
            assert [[f,z] for k,f,z in c['ui'] if k=='response']==acks
            assert [a for k,f,a in c['ui'] if k=='transition']==[2,3,5,6,0]
            verify_clip(folder,clip,v,c['frames'])
summary=dict(modules=modules,matched_baseline=4,scope='C1.20 lab. Virtual SPI, storage and sensor. Synthetic H.264.',
             movies=movies,files={p.relative_to(lab).as_posix():sha(p) for p in artifacts})
for rev in modules:
    reports=[c for c in movies if c['file'].startswith(rev+'/')]
    summary[rev]=dict(clips=len(reports),frames=sum(len(x['counters']) for x in reports),
                      seeks=sum(len(x['seek_frames']) for x in reports))
manifest=here/'verified.json'
if action=='check':assert read(manifest)==summary
else:manifest.write_text(json.dumps(summary,indent=2))
print('PASS',action,summary['r16'],summary['r17'])
