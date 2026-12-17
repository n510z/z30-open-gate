"""Native master request and both ARM consumers, including user stop and task exit."""
from button import *
def task_run(v,stock,reverse,quality=0):
    assert not queue and state()==[[0,0]]*4
    select(v);assert call(setfn,2,0,ctx)
    command(stock,quality)
    conf,record=tasks(reverse)
    expected=v if stock in [2,3] else 0
    code=(3 if expected==1 else 2) if expected else stock
    w,h=[(3840,2160),(3840,2560),(3216,2160)][expected]
    num,den={2:(30000,1001),3:(25000,1000),4:(24000,1001)}[code]
    print('input',stock,'choice',v,'rec_first',reverse,'q',quality,'enc',conf,'rec',record,flush=True)
    assert getw(enabled)[0]==expected and conf[:2]==[0,code]
    assert requested(ctrl)==requested(enc)==requested(rec)==[0,code,quality]
    assert record[:5]==[w,h,den,num,0] and conf[3]==record[5]
    assert row(6)==(21 if expected else 13)
    if expected:
        assert metadata()[:4]==[w,h]*2
        allocate();open_file();assert getw(clip)[0]
        close_file(1);release()
    else:assert call(setfn,3,0,ctx)
    assert requested(ctrl)==requested(enc)==requested(rec)==[0,stock,quality]
    assert shut()==1 and state()==[[0,0]]*4
    assert not getw(enabled)[0] and not getw(clip)[0]
    return dict(original_code=stock,choice=v,recorder_first=reverse,quality=quality,encoder=conf,record=record,restored=True)
if __name__=='__main__':
    setup();stop_init()
    cases=[task_run(v,stock,order,q) for order in (0,1) for v in (1,2,0) for stock in (2,3,4) for q in (0,1)]
    print('PASS',len(cases),'request pairs')
    (d/'tasks.json').write_text(json.dumps(dict(build=build,cases=cases,scope='Native controller, both task handlers, user stop and finalisation. OS, queue responses, I/O and hardware simulated.'),indent=1))
