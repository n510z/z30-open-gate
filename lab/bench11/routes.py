from pathlib import Path
import sys,json
here=Path(__file__).resolve().parent
version=sys.argv[1] if len(sys.argv)>1 else 'r9'
assert version in ('r8','r9') and not sys.flags.optimize
sys.path[1:1]=[str(here.parent/'bench8'),str(here.parent/version)]
import startup as q
from session import *
assert d.name==version
records=[]
for i in range(8):
    v=i//2%2+1
    menu.choose_profile(v)
    assert cfg(4-v) and getw(enabled)[0]==v
    sample=q.dispatch(v+3,i%2,i>=4,version)
    assert sample['cached']==(v+3 if version=='r8' else 6-v)
    records.append(sample)
    menu.reset_profile()
guard=[];cycles=[]
if version=='r9':
    for v in (1,2):
        for alt in (False,True):
            menu.choose_profile(v)
            before=q.dispatch(3+v,0,alt,normal=True)
            assert getw(enabled)[0]==0
            assert cfg(4-v) and getw(enabled)[0]==v
            during=q.dispatch(3+v,0,alt)
            n=len(q.timing.wire)
            menu.reset_profile()
            retained=[read(a,1)[0] for a in (q.statep+0x5f,0xc239bbe4)]
            assert getw(enabled)[0]==0 and len(q.timing.wire)==n and retained==[6-v]*2
            after=q.dispatch(3+v,1,alt,normal=True)
            cycles.append(dict(v=v,before=before,during=during,reset_codes=retained,after=after))
    for ptr in (0,0xc8500000,q.image):
        put(0xc18e5000,ptr)
        reg.clear()
        put(M+0xe000,5,0,0)
        assert call(0x10140f3e,M+0xe000)==1
        virtual=ptr==q.image
        assert reg[27][4]==(0xafa64000 if virtual else 0xf236ac00)
        assert reg[44][1]==(0x25464000 if virtual else 0x2e97d000)
        for v in (1,2):
            menu.choose_profile(v)
            assert cfg(4-v)
            active=getw(enabled)[0]
            assert active==(v if virtual else 0)
            if not virtual:assert getw(0xc18dcf40,8)==(4000,2268,6,8,3976,2236,3976,2236)
            guard.append([hex(ptr),v,active,reg[27][4],reg[44][1]])
            menu.reset_profile()
(here/f'routes-{version}.json').write_text(json.dumps(dict(module=build['module'],runs=records,guard=guard,cycles=cycles),indent=2))
print('PASS',version,len(records),'event routes,',len(guard),'virtual memory guard cases')
