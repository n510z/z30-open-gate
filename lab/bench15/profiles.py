from pathlib import Path
import sys,json
here=Path(__file__).resolve().parent
version=sys.argv[1] if len(sys.argv)>1 else 'r13'
assert version in ('r7','r13') and not sys.flags.optimize
sys.path[1:1]=[str(here.parent/'bench8'),str(here.parent/version)]
import startup as q
from session import *
assert d.name==version
runs=[];sweeps=[];negative=[];retry=[]
for v in (1,2):
    rate=3+v
    for branch in (0,1):
        menu.choose_profile(v)
        assert cfg(4-v) and getw(enabled)[0]==v and not getw(flags)[0]
        rec=q.transition(rate,branch)
        assert rec['rate']==(rate if version=='r7' else 9-rate)
        assert rec['window']==([308,3174] if version=='r7' else [2,3780])
        assert rec['rows']==[20,21] and not rec['status']
        runs.append(rec)
        menu.reset_profile()
    if version=='r7':continue
    menu.choose_profile(v)
    assert cfg(4-v) and getw(enabled)[0]==v
    for name,req,kind,packet in [
        ('bad_tag',rate,2,b'Z'+q.stock[1:]),('bad_length',rate,2,q.stock+b'X'),
        ('other_window',rate,2,q.wide),('other_rate',6,2,q.stock),('other_size',rate,1,q.stock)]:
        q.input_data(req,packet=packet,kind=kind)
        before=read(q.p,96)
        assert call(0x10117320,q.p)==0
        after=read(q.statep+0x5f,1)[0]
        assert after==req and read(q.p,96)==before and read(q.data,len(packet))==packet
        negative.append([v,name,req,after])
    for fail in (True,False):
        sample=q.transition(rate,1,fail=fail)
        assert sample['status']==(2 if fail else 0)
        retry.append(sample)
    sweep=[]
    for line in (420,490,570,610,*range(628,644,2),648,*range(750,772,2)):
        rec=q.transition(rate,1,line)
        assert rec['rate']==9-rate and rec['window']==[2,3780] and not rec['status']
        sweep.append([line,rec['lines_per_period'],rec['period_us']])
    assert all(a[1]>b[1] for a,b in zip(sweep,sweep[1:]))
    print('last >=3780 and first below',v,max(a for a in sweep if a[1]>=3780),min(a for a in sweep if a[1]<3780))
    sweeps.append(sweep)
    menu.reset_profile()
(here/f'profile-{version}.json').write_text(json.dumps(dict(module=build['module'],runs=runs,
    negative=negative,retry=retry,sweeps=sweeps,scope='Virtual fixture. Counts do not prove physical readout.'),indent=2))
print('PASS',version,len(runs),'initial transitions,',len(negative),'negative requests,',sum(map(len,sweeps)),'line samples')
