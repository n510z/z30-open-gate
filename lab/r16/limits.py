"""Control runs before/after profile selection and without a ready sensor row."""
import session,worker,button
from session import *
session.alignment=32768
results=[]
def check(v,stock,expect):
    banks=worker.cold()
    menu.choose_profile(v)
    def inspect(conf,record):
        cfg=getw(worker.dev+0x24)[0]
        dims=struct.unpack('<HH',read(cfg+2,4))
        assert tuple(record[:2])==dims==[(3840,2160),(3840,2560),(3216,2160)][expect]
        p=getw(worker.job+8,6)
        start=p[0];n=p[1]
        assert start==(0xb2800000 if expect else banks[2][0])
        assert n==[0xbdd800,0xeb4400,0xc6cc00][expect]
        assert p[2:]==(start+n,2*n,start+3*n,32768)
        assert getw(0xc1d6eb0c,2)==(start+n,start+2*n)
        assert p[4]+32768<=(0xb8f7d000 if expect else sum(banks[2]))
        assert n>=dims[0]*dims[1]*3//2
        # No YUV descriptors. Native start request must stay unready.
        assert call(0x102c930e)==0
        assert worker.history==[[1,3],[8,3]]
        assert not getw(worker.dev+0x44)[0]
        results.append(dict(choice=v,input=stock,active=expect,dimensions=dims,buffers=p,cold_start_rejected=True))
        raise Checked
    button.before_data=inspect
    try:start_ui(stock,0)
    except Checked:return
    raise RuntimeError('Failed to reach codec')
class Checked(Exception):pass
# Use a fresh process per case, as the rejected start intentionally stops before teardown.
if __name__=='__main__':
    import subprocess
    if len(sys.argv)>1:
        check(*map(int,sys.argv[1:]))
        print('LIMIT_RESULT',json.dumps(results[0]))
    else:
        for args in [(0,2,0),(1,2,1),(2,3,2),(1,4,0),(2,4,0)]:
            proc=subprocess.run([sys.executable,'-B',__file__,*map(str,args)],stdout=subprocess.PIPE,text=True,check=True)
            results.append(json.loads(proc.stdout.split('LIMIT_RESULT ')[1]))
        (out/'limits.json').write_text(json.dumps(dict(build=build,passed=True,cases=results),indent=2))
        print('PASS Stock, two enabled profiles, 24p fallback and empty codec queue')
