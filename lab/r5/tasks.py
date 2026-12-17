"""Start from the two Nikon task event handlers, not the isolated config builders."""
from movie import *
enc=0xc1f68cc8
rec=0xc1f69750
def buffers():
    put(g(1),0x81000000+0x1000000*g(0));put(g(2),0x1000000)
    return 1
def encoder_event():
    put(getw(0x102acb14)[0],0)
    through(0x102ac7fe,0x102ac662,1)
    return list(struct.unpack('<BBHH2xIIB',read(enc+0x78,17)))
def recorder_event():
    put(getw(0x102adaa8)[0],0)
    through(0x102ad980,0x102ad826,1)
    return list(getw(rec+0xe0,6))
def requested(a):return list(read(a+0x6e,3))
def task_run(v,stock,reverse,quality=0):
    for address in (enc,rec):
        u.mem_write(address,bytes(0x78));u.mem_write(address+0x6e,bytes([0,stock,quality]))
    select(v);assert call(setfn,2,0,ctx)
    if reverse:record=recorder_event();conf=encoder_event()
    else:conf=encoder_event();record=recorder_event()
    expected=v if stock in [2,3] else 0
    code=(3 if expected==1 else 2) if expected else stock
    w,h=[(3840,2160),(3840,2560),(3216,2160)][expected]
    num,den={2:(30000,1001),3:(25000,1000),4:(24000,1001)}[code]
    print('input',stock,'choice',v,'rec_first',reverse,'q',quality,'enc',conf,'rec',record,flush=True)
    assert getw(enabled)[0]==expected and conf[:2]==[0,code]
    assert requested(enc)==requested(rec)==[0,code,quality]
    assert record[:5]==[w,h,den,num,0] and conf[3]==record[5]
    assert row(6)==(21 if expected else 13)
    if expected:
        assert metadata()[:4]==[w,h]*2
        allocate();open_file();assert getw(clip)[0]
        close_file(1);release()
    else:assert call(setfn,3,0,ctx)
    assert requested(enc)==requested(rec)==[0,stock,quality]
    assert not getw(enabled)[0] and not getw(clip)[0]
    return dict(original_code=stock,choice=v,recorder_first=reverse,quality=quality,encoder=conf,record=record,restored=True)
if __name__=='__main__':
    register();init()
    t._stub(cam,0x102abe3e,buffers)
    for a in (0x105159c0,0x104b8f86):t._stub(cam,a,lambda:0)
    cases=[task_run(v,stock,order,q) for order in (0,1) for v in (1,2,0) for stock in (2,3,4) for q in (0,1)]
    print('PASS',len(cases),'request pairs')
    (d/'tasks.json').write_text(json.dumps(dict(build=build,cases=cases,scope='Unicorn, task event prefixes. OS, event delivery, pool query and storage mocked. No button or actual sensor clock.'),indent=1))
