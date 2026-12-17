import startup as q
from session import *
guard=[]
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
(out/'guard.json').write_text(json.dumps(dict(module=build['module'],cases=guard),indent=2))
print('PASS',len(guard),'memory guards')
