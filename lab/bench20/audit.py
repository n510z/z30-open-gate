"""Check the native REC stages and independently decode the exported synthetic MOVs."""
import sys,json,hashlib
from pathlib import Path
here=Path(__file__).resolve().parent
lab=here.parent
prior=lab/'bench19/verified.json'
def read(path):return json.loads(path.read_bytes())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
if sys.flags.optimize:raise RuntimeError('Assertions required')
for rel,expected in read(prior)['files'].items():
    assert digest(lab/rel)==expected,rel
action=sys.argv[1]
if action=='inputs':sys.exit()
assert action in ('check','save')
sys.path.insert(0,str(prior.parent))
from check_native_mov import verify
inputs=[prior,lab/'r16/verified.json',lab/'check-bench20.ps1',here/'audit.py',here/'lifecycle.py']
decoded=[]
attempted=0
module=read(inputs[1])['module']
for v,shape,lengths in [(1,(3840,2560,25000,1000,12),(48,60,54)),(2,(3216,2160,30000,1001,15),(60,75,66))]:
    w,h,num,den,gop=shape
    inputs.append(here/f'cycles-{v}.json')
    data=read(inputs[-1])
    assert data['build']==read(lab/'r16/build.json') and data['build']['module']==module
    assert data['menu']['applied'] and data['menu']['selection'][1][1]==f'{w}x{h} {25 if v==1 else 30}p'
    boot=data['boot']
    assert boot['power']==[['0x100efb30',4,1]] and boot['windows']==[[308,3174]]
    assert boot['rate']==boot['cached']==3+v and boot['statuses']==[0,0,0]
    assert len(data['clips'])==2
    for i,(n,c,a,start,stop) in enumerate(zip(lengths,data['cycles'],data['attempts'],data['starts'],data['stops'],strict=True)):
        ok=i!=0
        attempted+=n
        assert c['available']==ok and c['frames']==n and c['record']==[w,h,den,num,0,gop]
        assert c['callbacks']==dict(pages=['Guide','Snake','LEVEL','Dendy test'],draw_or_alloc=[],view_kind=1)
        t=c['trace']
        assert [arg for kind,addr,arg in t if kind=='callback' and addr=='0x10156366']==[f'00{k:02x}' for k in (1,2,3,4,5,6,7,0)]
        assert [(addr,val) for kind,addr,val in t if kind=='api']==[
            ('0x101626f6',1),('0x101626aa',0),('0x101626aa',1),('0x101626aa',1),('0x101626e4',0),('0x101626f6',0)]
        assert [(addr,val) for kind,addr,val in t if kind=='event']==[(hex(0x4170000+k),int(k==0)) for k in ([0,1,2,3] if ok else [0,1,3])]
        assert ['call','0x10476298','0x101561dd'] in t and ['call','0x1021d946','0x1021da89'] in t
        assert sum(k=='render' for k,_,_ in t)==int(ok)
        assert sum(addr=='0x1015df9e' for _,addr,_ in t)==2
        assert ['half_closed','0x10' if i==1 else '0x20',1] in t
        assert ['call','0x10156968','0x10156a0b' if i==1 else '0x1015e7dd'] in t
        req,info,buf=c['objects']
        assert len({req,info,buf,0})==4
        assert c['releases']==[['0x10141b38',req],['0x10146c10',buf],['0x10143cc2',info]]
        assert a['result']==int(not ok) and a['returned']==n and a['profile']==v
        assert a['trace'][-3]==['broadcast','0x43040104',int(not ok)]
        assert a['leases']==a['freed'] and len(a['leases'])==6 and a['acks']==[65536,131072,524288]
        assert a['ui']['checked'] and a['frame_events']==[[j,6-v,j+2] for j in range(-1,n)]
        for phase,window,rate,rows in [(start,[2,3780],6-v,[20,21]),(stop,[308,3174],3+v,[12,13])]:
            assert phase['rate']==rate and phase['window']==window and phase['rows']==rows
            assert phase['descriptor_unchanged'] and phase['statuses']==[0,0,0]
        if not ok:continue
        clip=data['clips'][i-1]
        assert clip['file']==f'SYNTHETIC-Z30-MOVFS-{w}x{h}-{n}.mov'
        assert clip['outstanding_at_stop']==(0 if i==1 else 7) and sum(clip['groups'])==n
        path=here/clip['file']
        assert digest(path)==clip['sha256']
        inputs.append(path)
        decoded.append(verify(path,*shape,n))
summary=dict(module=module,cycles=6,empty_queue_errors=2,processed=attempted,
             decoded=sum(len(x['counters']) for x in decoded),seeks=sum(len(x['seek_frames']) for x in decoded),
             movies=decoded,files={p.relative_to(lab).as_posix():digest(p) for p in inputs},
             scope='Emulated Z30 C1.20 with R16. Synthetic sensor, card, preview jobs, image renderer and H.264. No physical REC or camera test.')
manifest=here/'verified.json'
if action=='check':assert read(manifest)==summary
else:manifest.write_text(json.dumps(summary,indent=2))
print('PASS',action,{k:v for k,v in summary.items() if k not in ('files','movies','scope')})
