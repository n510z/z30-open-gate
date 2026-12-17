"""Link lab measurements to their source and to the unchanged R7 artifacts."""
from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parent
lab=root.parent
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def data(path):return json.loads(path.read_bytes())
assert not sys.flags.optimize
prev=lab/'r7/verified.json'
r7=data(prev)
for k,v in r7['files'].items():assert sha(lab/'Z30-R7'/k)==v,k
for k,v in r7['reports'].items():assert sha(lab/'r7'/(k+'.json'))==v,k
for k,v in r7['test_sources'].items():
    assert sha((lab if k.endswith('.ps1') else lab/'r7')/k)==v,k
print('PASS R7 hashes',len(r7['files']),len(r7['reports']),len(r7['test_sources']))
if sys.argv[1]=='inputs':sys.exit()
results=data(root/'checks.json')
assert results['report']==sha(root/'mux.json')
faults=[]
for v in (1,2):
    for k in ('missing_aud','unequal_pitch'):
        p=root/f'fault-{k}-{v}.json'
        assert data(p)==dict(profile=v,condition=k,encoder_fault=4096,controller_event=16384,encoder_state=[2,5],stop_request=2,media_written=False)
        faults.append(p)
items=[prev,lab/'check-bench8.ps1',*sorted(root.glob('*.py')),root/'mux.json',root/'checks.json',*faults]
for c in results['clips']:
    p=root/c['name']
    assert sha(p)==c['sha256']
    items.append(p)
summary=dict(scope='ARM lab only, virtual sensor, PC H.264, no physical camera test',module=r7['module'],
    frames=sum(len(c['counters']) for c in results['clips']),seeks=sum(len(c['seek_frames']) for c in results['clips']),
    faults=len(faults),files={p.relative_to(lab).as_posix():sha(p) for p in items})
assert (summary['frames'],summary['seeks'],summary['faults'])==(498,38,4)
target=root/'verified.json'
if sys.argv[1]=='save':target.write_text(json.dumps(summary,indent=2))
else:assert sys.argv[1]=='check' and data(target)==summary
print('PASS 498 frames, 38 random seeks, 4 fault cases, unchanged R7 build')
