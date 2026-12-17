"""Verify all test artifacts against the same resident, core and SDK mod."""
from pathlib import Path
import hashlib,json,sys
from edges import edges,live_flags
from evidence import clip
d=Path(__file__).resolve().parent
lab=d.parent
kit=lab/'Z30-R18'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def data(name):return json.loads((d/(name+'.json')).read_bytes())
assert not sys.flags.optimize
b=data('build')
assert not list(live_flags({x['site']:int(x['site'],16) for x in b['sites']}))
assert list(live_flags({'discarded':0x10061034}))==[('discarded','0x10061034','0x1006103e','beq')]
assert len(b['sites'])==43 and not list(edges({x['site']:int(x['site'],16) for x in b['sites']}))
assert b['module']==sha(kit/'Z30/MODS/OG.PAT') and b['core']==sha(kit/'Z30/WL.PATCH')
assert b['rom']==sha(kit/'EG209020.BIN')
old=json.loads((lab/'Z30-R4/manifest.json').read_bytes())
files={p.relative_to(kit).as_posix():sha(p) for p in kit.rglob('*') if p.is_file() and p.suffix.lower() not in ['.md']}
assert set(files)==set(old)-{'verify.py','README-RU.md'}
for name,h in files.items():
    if name not in ('Z30/WL.PATCH','Z30/MODS/OG.PAT'):assert h==old[name],name
assert sum(n.endswith('.YF4') for n in files)==17
assert data('fat')=={k:v for k,v in files.items() if k.startswith('Z30/')}
for report in ['results','disk-results','tasks','movie','button','menu','mux','limits']:
    assert data(report)['build']==b,report
for report in ['modes','drive','synthetic']:
    assert data(report)['module']==b['module'],report
assert data('results')['cases']==data('disk-results')['cases']
assert len(data('tasks')['cases'])==36 and all(i['restored'] for i in data('tasks')['cases'])
assert [i['changed'] for i in data('modes')['cases']]==[[],[],[],[27,44]]
assert data('movie')['failed_open_rejected'] and len(data('movie')['cases'])==2
assert [i['command'] for i in data('drive')['cases']]==[[308,3174],[2,3780],[2,3780]]
assert all(i['coherent'] for i in data('drive')['cases'])
for v,item in enumerate(data('menu')['cases'],1):
    assert item['without_apply'][:2]==[3840,2160] and item['reset'][1][1]=='Stock'
    assert len(item['after_apply'])==2 and all(x['choice']==v and x['restored'] for x in item['after_apply'])
ui=data('button')['cases']
assert len(ui)==12 and all(e['restored'] and e['codec']==[1,8,2,4] for e in ui)
assert [e['drain_events'] for e in ui]==[1,1,1,200,1,1]*2
for i,us in zip(data('drive')['cases'],[33360,39989,33360],strict=True):
    assert i['bus_error']==i['controls'][-1]['status']==2
    assert [t['period_us'] for t in i['timing']]==[us]*3
    assert [t['rate'] for t in i['controls'][:3]]==[6,4,5]
compat=data('compat/report')
assert compat['mods']==5 and len(compat['frames'])==43
assert compat['frames']==data('../port/r3/report')['frames']
assert len(data('synthetic')['clips'])==2
for item,case,rate in zip(data('synthetic')['clips'],data('drive')['cases'][1:],['25','30000/1001'],strict=True):
    path=d/'synthetic'/item['file']
    decoded=clip(path)
    assert sha(path)==item['sha256'] and item['frame_order'] and decoded['decoded']==item['decoded']==45
    assert decoded['rate']==item['rate']==rate and list(decoded['size'])==item['size']==case['recorder'][:2]
    assert item['wrap']==40 and not decoded['audio_tracks']
assert data('checks')['report']==sha(d/'mux.json') and data('limits')['passed']
for clip7,audit in zip(data('mux')['clips'],data('checks')['clips'],strict=True):
    assert sha(d/clip7['file'])==clip7['sha256']==audit['sha256']
    assert audit['counters']==list(range(45)) and clip7['decoded']==45
    assert clip7['worker']==[[1,3],[8,4],[2,5],[256,6],[4,0]] and len(clip7['avc_writes'])==89
    assert clip7['workspace'][2]==0xb2800000 and clip7['workspace'][3]==clip7['ring'][2]
    assert clip7['workspace'][6]+0x8000<=0xb8f7d000
(d/'verified.json').write_text(json.dumps(dict(scope='R18 ARM simulation only. No camera certification.',module=b['module'],files=files,
    reports={name:sha(d/(name+'.json')) for name in ['menu','tasks','button','drive','movie','modes','synthetic','results','disk-results','compat/report','build','fat','mux','checks','limits']},
    test_sources={p.name:sha(p) for p in [*sorted(d.glob('*.py')),d/'og.c',lab/'check-r18.ps1']}),indent=2))
print('PASS R18 ARM simulation. 43 sites, 12 UI request cycles, 36 task pairs, 43 UI frames, 2 native MOVFS clips and 2 host clips, 45 synthetic frames each, 25 FAT files, 17 photo looks.')
