"""Native ARM entry points used by the UI. Emulated availability and service responses."""
from control import *
APP=0xc2908550
def app_setup():
    setup();stop_init()
    def props():
        prop=g(2)
        u.mem_write(prop,bytes(0xe8));u.mem_write(prop+4,bytes([0,code,0]))
        u.mem_write(prop+12,bytes([quality]));put(prop+0xc8,60000)
        return 1
    def ready():
        u.mem_write(g(3),bytes([1]))
        return 1
    for a in (0x102879c4,0x10285d7e,0x1028f66a,0x10218f9a,0x1028fd4a,0x1028f402,
              0x1028f534,0x10290392,0x10290132,0x10199e4e,0x10285b36,0x102a1ec4,0x1028f504,0x10290042,0x102852a6,0x10285258,0x102850aa,0x10285ae8,0x10218f7e,0x103c7220):
        t._stub(cam,a,lambda:1);boundary.add(hex(a))
    boundary.add("0x10285994");t._stub(cam,0x10285994,props);t._stub(cam,0x102853fe,ready);boundary.add('0x102853fe')
    put(0xc2908aa8,M+0x1b000);put(M+0x1b000,M+0x2000)
before_data=None
def start_ui(stock,q):
    global code,quality
    code=stock;quality=q
    call(0x10476298,0,M+0x1b000)
    event(APP,16)
    assert state()[3][0]==1 and requested(ctrl)==[0,stock,q],(state(),requested(ctrl))
    event(0xc1f68ea0,1)
    conf,record=tasks()
    assert state()[0][0]==state()[1][0]==state()[2][0]==1
    assert not queue and conf[6]==1
    if before_data:before_data(conf,record)
    host_event(0xc1f68c20,32)
    assert codec[-2:]==[1,8],codec
    return conf,record
def stop_ui():
    call(0x1047629c)
    event(APP,32)
    assert state()[3][0]==2 and (0xc1f68ea0,2) in queue
def full_cycle(v,stock,q,drain=True,split=False):
    offset=len(log);ci=len(codec)
    conf,record=start_ui(stock,q)
    expect=v if stock in (2,3) else 0
    target=(3 if expect==1 else 2) if expect else stock
    wh=[[3840,2160],[3840,2560],[3216,2160]][expect]
    assert getw(enabled)[0]==expect and conf[:2]==[0,target] and record[:2]==wh,(v,conf,record)
    assert requested(enc)==requested(rec)==requested(ctrl)==[0,target,q]
    assert row(6)==(21 if expect else 13)
    assert metadata()[:4]==wh*2
    imp,ring=allocate()
    open_file()
    if split:open_file(2);close_file(1)
    assert not call(setfn,3,0,ctx) and not call(setfn,1,0,ctx)
    assert not call(setfn,2,0,ctx)
    if expect:assert getw(clip)[0] and getw(running)[0]
    stop_ui()
    n=shut(ui=True,drain=drain)
    if split:release();close_file(2)
    else:close_file(1);release()
    assert state()==[[0,0]]*4 and not queue
    assert not getw(enabled)[0] and not getw(running)[0] and not getw(clip)[0]
    assert call(get,1,ctx)==v
    assert row(6)==13 and sizes(2)==[3840,2160]
    assert getw(0xc18dcf40,8)==(4000,2268,6,8,3976,2236,3976,2236)
    assert codec[ci:]==[1,8,2,4]
    native=[i for i in log[offset:] if i[2]!='host queue completion']
    assert [(int(a,16),int(b,16)) for a,b,_ in native]==[
        (APP,16),(0xc1f68ea0,1),(0xc1f690a0,1),(0xc1f68c20,1),(APP,32),
        (0xc1f68ea0,2),(0xc1f68c20,2),(APP,128),(0xc1f68ea0,4),(0xc1f68ea0,16),
        (0xc1f690a0,2),(0xc1f68c20,4),(0xc1f690a0,8)],native
    return dict(choice=v,input=stock,quality=q,record=record,encoder=conf,split=split,
       slot=ring[2],drain_events=n,codec=codec[ci:],events=native,restored=True)
if __name__=='__main__':
    app_setup()
    history=[]
    for v in (1,2):
        select(v);assert call(setfn,2,0,ctx)
        # Profile stays applied, including over an unsupported 24p clip.
        for stock,q,drain,split in [(2,0,True,False),(3,1,True,True),(4,0,True,False),(2,1,False,False),(3,0,True,False)]:
            history.append(full_cycle(v,stock,q,drain,split))
        assert call(setfn,3,0,ctx)
        history.append(full_cycle(0,2,0))
    print('PASS',len(history),'native UI request cycles with 2 Apply actions')
    (d/'button.json').write_text(json.dumps(dict(build=build,scope='UI start/stop API called by host. No physical button, hardware codec, optical data or RTOS scheduling.',mocked_services=sorted(boundary),cases=history),indent=1))
