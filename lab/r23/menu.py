"""Exercise actual WL Core list, navigation and action functions inside the ARM fixture."""
from button import *
offsets=json.loads((d/'menu-offsets.json').read_bytes())
assert offsets.pop('core')==build['core']
base=cam.cell()&0xffff0000
def action(name,*args):return call(base+offsets[name],*args)
def text(i):return read(action('text',i),64).split(b'\0')[0].decode()
def lines():return [[text(17+i),text(24+i)] for i in range(5)]
def ok(i):return action('detail_action',i)
def step(direction):return action('scroll',1,1,direction)
t._stub(cam,0x10465984,lambda:0)
def choose_profile(v,apply=True):
    assert action('open')==5
    mods=[text(i) for i in range(5)]
    assert all(x.startswith('[On] ') for x in mods)
    assert action('list_action',mods.index('[On] N510Z Open Gate'))==2
    initial=lines()
    assert initial[1:4]==[['Open Gate','Stock'],['Apply profile',''],['Reset to stock','']]
    assert ok(1)==1 and lines()[1][1]=='< Stock >'
    if v:assert step(1 if v==1 else 0)==1
    editing=lines()
    assert editing[1][1]=='< '+opts[v]+' >'
    assert ok(1)==1 and lines()[1][1]==opts[v]
    if apply:assert ok(2)==1
    return dict(mods=mods,editing=editing,selection=lines(),applied=apply)
def reset_profile():
    assert ok(3)==1 and lines()[1][1]=='Stock'
    assert call(get,1,ctx)==0
    return lines()
if __name__=='__main__':
    app_setup()
    cases=[]
    for v in (1,2):
        # Selection alone cannot activate the profile.
        before=choose_profile(v,False)
        conf,record=start_ui(2 if v==1 else 3,0)
        assert not getw(enabled)[0] and row(6)==13 and record[:2]==[3840,2160]
        allocate();open_file();stop_ui();assert shut(ui=True)==1
        close_file(1);release()
        assert ok(2)==1
        after=[full_cycle(v,i,0) for i in (2,3)]
        cases.append(dict(selected=before,without_apply=record,after_apply=after,reset=reset_profile()))
    (d/'menu.json').write_text(json.dumps(dict(build=build,scope='WL Core menu subroutines, no physical keys or display.',cases=cases),indent=2))
    print('PASS Core menu, both directions, inert until Apply, consecutive REC and reset')
