"""Verify all test artifacts against the same resident, core and SDK mod."""
from pathlib import Path
import hashlib,json,sys
from edges import edges
from evidence import clip
d=Path(__file__).resolve().parent
lab=d.parent
kit=lab/'Z30-R5'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def data(name):return json.loads((d/(name+'.json')).read_bytes())
assert not sys.flags.optimize
b=data('build')
assert len(b['sites'])==32 and not list(edges({x['site']:int(x['site'],16) for x in b['sites']}))
assert b['module']==sha(kit/'Z30/MODS/OG.PAT') and b['core']==sha(kit/'Z30/WL.PATCH')
assert b['rom']==sha(kit/'EG209020.BIN')
old=json.loads((lab/'Z30-R4/manifest.json').read_bytes())
files={p.relative_to(kit).as_posix():sha(p) for p in kit.rglob('*') if p.is_file() and p.suffix.lower() not in ['.md']}
for name,h in files.items():
    if name not in ('Z30/WL.PATCH','Z30/MODS/OG.PAT'):assert h==old[name],name
assert sum(n.endswith('.YF4') for n in files)==17
assert data('fat')=={k:v for k,v in files.items() if k.startswith('Z30/')}
for report in ['results','disk-results','tasks','movie']:
    assert data(report)['build']==b,report
for report in ['modes','drive','synthetic']:
    assert data(report)['module']==b['module'],report
assert data('results')['cases']==data('disk-results')['cases']
assert len(data('tasks')['cases'])==36 and all(i['restored'] for i in data('tasks')['cases'])
assert [i['changed'] for i in data('modes')['cases']]==[[],[],[],[27,44]]
assert data('movie')['failed_open_rejected'] and len(data('movie')['cases'])==2
assert [i['command'] for i in data('drive')['cases']]==[[308,3174],[2,3780],[2,3780]]
assert all(i['coherent'] for i in data('drive')['cases'])
compat=data('compat/report')
assert compat['mods']==5 and len(compat['frames'])==43
assert compat['frames']==data('../port/r3/report')['frames']
assert len(data('synthetic')['clips'])==2
for item in data('synthetic')['clips']:
    path=d/'synthetic'/item['file']
    assert sha(path)==item['sha256'] and item['frame_order'] and clip(path)['decoded']==43
(d/'verified.json').write_text(json.dumps(dict(scope='R5 ARM simulation only. No camera certification.',module=b['module'],files=files),indent=2))
print('PASS R5 ARM simulation. 32 sites, 36 task pairs, 43 UI frames, 2 synthetic clips, 25 FAT files, 17 photo looks.')
