"""Check the exact descriptors delivered by the SDK to every normal layout."""
from native import *
def check(m):
    expected={}
    for a in (0x11572a04,0x11572b74+(m-2)*0x170):
        for i,ptr in enumerate(getw(a,80)):
            if ptr:expected[i]=getw(ptr,6)
    register(m)
    assert reg.keys()==expected.keys()
    changed=[i for i,v in expected.items() if v!=reg[i]]
    if m!=5:
        assert not changed
        select(1);assert not call(setfn,2,0,ctx)
    else:
        assert changed==[27,44]
        start=expected[44][4];end=start+expected[44][1]
        assert start==reg[44][4] and start+reg[44][1]==reg[27][4]
        assert reg[27][4]+reg[27][1]<=end
        for i,v in expected.items():
            if i!=44 and v[4]:assert v[4]+v[1]<=start or v[4]>=end
        for i in changed:assert reg[i][1]==reg[i][2]*(reg[i][3] or 2)
    print('PASS layout',m,'changed',changed)
    return dict(layout=m,descriptors=len(reg),changed=changed)
result=[]
snap=u.context_save()
# Each scenario starts from the clean post-loader RAM snapshot, no fake register setup.
state=read(card.RAM_LO,card.RAM_HI-card.RAM_LO)
for m in (2,3,4,5):
    if result:
        u.context_restore(snap);u.mem_write(card.RAM_LO,state)
    result.append(check(m))
(d/'modes.json').write_text(json.dumps(dict(core=build['core'],module=build['module'],cases=result),indent=2))
