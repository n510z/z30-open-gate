"""Independent verification of R19 inputs, virtual geometry and synthetic clips."""
import sys,json,hashlib
from pathlib import Path
if sys.flags.optimize:raise RuntimeError('Assertions required')
here=Path(__file__).resolve().parent
lab=here.parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
prior=lab/'bench23/verified.json'
for name,h in read(prior)['files'].items():assert sha(lab/name)==h,name
artifacts=[prior,lab/'check-bench24.ps1',*sorted(here.glob('*.py'))]
modules={}
for rev in ('r19',):
    folder=lab/rev
    manifest=folder/'verified.json'
    artifacts.append(manifest)
    m=read(manifest)
    modules[rev]=m['module']
    for k,h in m['files'].items():assert sha(lab/('Z30-'+rev.upper())/k)==h,k
    for k,h in m['reports'].items():assert sha(folder/(k+'.json'))==h,k
    for k,h in m['test_sources'].items():assert sha((lab if k.endswith('.ps1') else folder)/k)==h,k
    assert m['module']==m['files']['Z30/MODS/OG.PAT']
module=modules['r19']
assert module!=read(prior)['module']
old=read(lab/'r18/build.json')
build=read(lab/'r19/build.json')
assert old['rom']==build['rom'] and build['module']==module
assert sorted((a['site'],a['length']) for a in build['sites'])==sorted((a['site'],a['length']) for a in old['sites']+[dict(site='0x100b3650',length=8)])
artifacts.extend([lab/'port/check_cmos.py',lab/'bench19/check_native_mov.py'])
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
legacy=read(lab/'bench21/controls.json')['cycles'][0]['legacy']
normal=[308,3174]
acks=[['0x4100027',0],['0x4100028',0]]
success=[0,0,0]
failed=[0,0,2]
def report(path):
    artifacts.append(path)
    d=read(path)
    assert d['module']==module and d['boot']['statuses']==success
    assert d['boot']['power']==[['0x100efb30',4,1]] and d['boot']['windows']==[normal]
    assert len(d['clips'])==len(d['starts'])==2
    return d
def cycle(folder,c,start,clip,v):
    assert c['legacy']==legacy and start['choice']==v
    assert start['statuses']==success and start['rate']==6-v
    assert start['rows']==[20,21] and start['window']==[2,3780]
    assert start['sequence']['unchanged_followers']==33
    assert [a for k,f,a in c['ui'] if k=='transition']==[2,3,5,6,0]
    assert [[f,z] for k,f,z in c['ui'] if k=='response']==acks
    pkt,info,image=c['objects']
    assert c['releases']==[['0x10141b38',pkt],['0x10146c10',image],['0x10143cc2',info]]
    dma=c['dma']
    regions=[0x82600000,0x837a8000,0x84950000,0x85af8000]
    h=2688 if v==1 else 2268
    assert dma==dict(queue=[4,0,7,0,8,8],width=4000,height=h,pitch=6000,regions=regions,span=0x11a8000,last=[p+6000*h-1 for p in regions])
    assert all(end<limit for end,limit in zip(dma['last'],regions[1:]+[0x86ca0000]))
    log=c['teardown']
    assert [a[0] for a in log]==['0x10143f6e','0x100f3cd8','0x100b4332','0x100cb7f8','0x100b42ca',
        '0x100cb802','0x10074c8a','0x100b0368','0x100cb754','0x100cb7f8','0x100cb802','0x100cb512',
        '0x100f4fa8','0x1014405a']
    assert log[-2][2:]==[0,0x110000,[4,0,7,0,8,8]] and log[-1][1:]==['0x100b3669',0,0x110000,[0]*6]
    verify_clip(folder,clip,v,c['frames'])
for first in (1,2):
    folder=here/'r19'/f'boot-{first}'
    d=report(folder/'capture.json')
    offsets=[0xca0,0xcf0,0xf20,0xf70]
    bad=[hex(off+i) for off in offsets for i in range(0,10,2)]
    assert d['rejections']==['no callback']+bad+['0x5340','0x5342','0x5344','0x5346','0x534c','0xc266488c','0xc1dc177c','0xc26636b0','0x2006952c','0xc26637b4','pool 17 in use']
    for i,(c,start,stop,clip) in enumerate(zip(d['cycles'],d['starts'],d['stops'],d['clips'],strict=True)):
        v=(first,3-first)[i]
        assert c['menu']['selection'][0]==['N510Z Open Gate 0.19','On']
        assert stop['window']==normal and stop['rate']==first+3
        assert c['profile']==v and c['acks']==acks and c['frames']==(36 if v==1 else 45)
        for key,y,h,rh in [('during',190,3780,2688 if v==1 else 2268),('after',186,3174,794)]:
            assert c[key]==dict(zip(['0x20068508','0x2006850c','0x20068814','0x2006123c','0x20069d00','0x20069e78','0x20069ed4'],
                [y<<16|56,h<<16|5600,y,h,h<<16,h<<16,rh]))
        heights=([3174] if i==0 else [])+[3780,3174]
        assert [val for p,val,pc in c['writes'] if p=='0x2006123c']==[h for h in heights for _ in range(2)]
        assert [val>>16 for p,val,pc in c['writes'] if p=='0x2006850c']==[x for h in heights for x in (0,h)]
        assert [ptr for pc,ptr,lr in c['calls'] if pc=='0x1013bd78']==['0x55005300','0x55005340']*len(heights)
        cycle(folder,c,start,clip,v)
for v in (1,2):
    for case in ('raw','tg','once','persistent','late'):
        folder=here/'r19'/case
        d=report(folder/f'{case}-{v}.json')
        assert (d['profile'],d['revision'],d['case'])==(v,'r19',case)
        c=d['recording']
        check=d['checks']
        first=c['snapshot']
        last=c['retry']['snapshot']
        assert last['results']==success and last['commits']==[8,4] and last['cache']==4
        assert last['windows']==[normal] and not last['pending']
        assert [x['code'] for x in c['isp']]==[8,4] and all(len(x['writes'])==88 for x in c['isp'])
        if case=='once':
            assert first['cache']==4 and first['commits']==[8,4] and first['results']==failed+success
        else:
            assert first['cache']==8 and first['commits']==[8] and check['admitted']['cache']==4
            if case in ('raw','tg'):
                assert check['corrupted']==['0x2006850c' if case=='raw' else '0x2006123c']*2
                assert first['results']==success and check['stale']['results']==success*2
                assert check['admitted']['statuses']==success*3
            elif case=='persistent':
                assert first['results']==failed*2 and check['busy_bus']==check['changed_descriptor']
                assert check['admitted']['statuses']==failed*3+success
            else:
                assert first['waits']==100 and first['pending']==[32] and check['admitted']['statuses']==success
        for rec,start,clip in zip([c,c['retry']],d['starts'],d['clips'],strict=True):
            assert rec['leases']==rec['freed'] and len(rec['leases'])==6
            cycle(folder,rec,start,clip,v)
old_movies={m['file'].split('/',1)[1]:m['sha256'] for m in read(prior)['movies']}
assert len(movies)==len(old_movies)==24
assert old_movies=={m['file'].split('/',1)[1]:m['sha256'] for m in movies}
for v in (1,2):
    folder=here/'r19'/'timeout'
    artifacts.append(folder/f'timeout-{v}.json')
    d=read(artifacts[-1])
    assert d['module']==module and d['profile']==v
    assert d['waits']==[[0x6000000,2000,0]] and d['refusals']==2
    assert len(d['starts'])==len(d['clips'])==len(d['stops'])==1
    assert d['stops'][0]['window']==normal
    cycle(folder,d,d['starts'][0],d['clips'][0],v)
stats=dict(clips=len(movies),frames=sum(len(x['counters']) for x in movies),seeks=sum(len(x['seek_frames']) for x in movies),
           preflight_rejections=64,stop_fault_runs=12,matched_R18=24)
summary=dict(module=module,scope='C1.20 ARM simulation with synthetic drive, board, storage, and H.264 input',stats=stats,
             movies=movies,files={p.relative_to(lab).as_posix():sha(p) for p in artifacts})
manifest=here/'verified.json'
if action=='check':assert read(manifest)==summary
else:manifest.write_text(json.dumps(summary,indent=2))
print('PASS',action,stats)
