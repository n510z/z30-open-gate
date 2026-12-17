"""Validate the recovery traces, reference profile, source hashes and decoded outputs."""
from pathlib import Path
import sys,json,hashlib,struct
here=Path(__file__).resolve().parent
lab=here.parent
sys.path.append(str(lab/'bench8'))
from check_native_mov import verify,digest
def data(f):return json.loads(f.read_bytes())
assert not sys.flags.optimize
prior=lab/'bench8/verified.json'
for rel,want in data(prior)['files'].items():
    assert digest(lab/rel)==want,rel
prev=lab/'r16/verified.json'
r16=data(prev)
for k,v in r16['files'].items():assert digest(lab/'Z30-R16'/k)==v,k
for k,v in r16['reports'].items():assert digest(lab/'r16'/(k+'.json'))==v,k
for k,v in r16['test_sources'].items():
    assert digest((lab if k.endswith('.ps1') else lab/'r16')/k)==v,k
if sys.argv[1]=='inputs':sys.exit()
report=here/'recovery.json'
r=data(report)
assert r['build']==data(lab/'r16/build.json')
inputs=[prior,prev,here/'profile-r7.json',here/'profile-r16.json',lab/'check-bench19.ps1',report,*sorted(here.glob('*.py'))]
assert len(r['attempts'])==8 and len(r['clips'])==len(r['cases'])==4
a,b=map(data,inputs[2:4])
assert a['module']==data(lab/'r7/verified.json')['module'] and b['module']==r16['module']==r['build']['module']
assert len(a['runs'])==len(b['runs'])==len(b['retry'])==4 and len(b['negative'])==10
inputs.append(here/'descriptor.json')
matrix=data(inputs[-1])
assert matrix['module']==r16['module'] and len(matrix['cases'])==16
for i,item in enumerate(matrix['cases']):
    area=i//4
    rate=4+i//2%2
    flag=(area%2)*3
    assert item==dict(branch=i%2,bytes=148,publication=[4096,'0x101fc2d7'],
        parent=bytes((area,2,rate)).hex(),fields=bytes((5,2,0,flag,0,rate)).hex(),
        message=bytes((5,0,rate,flag,0,2)).hex())
inputs.append(lab/'port/check_cmos.py')
inputs.extend([here/'denied.json',here/'guard.json'])
denied,guard=map(data,inputs[-2:])
assert denied['module']==guard['module']==r16['module']
assert [row[2] for row in guard['cases']]==[0,0,0,0,1,2]
assert len(denied['denials'])==14
for i,entry in enumerate(denied['denials'][10:]):
    assert entry['v']==1+i//2 and not entry['files'] and entry['codes'][-1]==['0x43040104',1]
    if i%2:
        assert entry['case']=='ring_unavailable' and entry['memory']==['0x10145b3a','0x1014696e','0x10145bae']
        assert entry['windows']==[[2,3780],[308,3174]]
    else:
        assert entry['case']=='occupied_imp' and not entry['memory'] and not entry['windows']
for i,entry in enumerate(denied['denials'][:10]):
    case=['bad_timing','bad_tag','spi','timeout','retry_pending'][i%5]
    assert entry['case']==case and entry['v']==1+i//5 and entry['files']==[]
    assert entry['codes'][-1]==['0x43040104',1] and ['0x43040109',3] in entry['codes']
    if case=='spi':
        assert entry['statuses']==[0,0,2,0,0,0] and entry['windows']==[[2,3780],[308,3174]]
    else:
        assert not entry['windows'] and not entry['scheduled']
        assert entry['waiting']==([32] if i%5>=3 else [])
        if i%5>=3:assert entry['sleeps']==100
assert len(r['startup'])==len(r['restores'])==8 and len(b['sweeps'])==2
for i,(start,stop) in enumerate(zip(r['startup'],r['restores'],strict=True)):
    idx=i%4
    v=idx//2+1
    old=a['runs'][idx]
    assert old['input']==old['rate']==3+v and old['branch']==idx%2 and old['rows']==[20,21]
    assert old['window']==[308,3174] and old['status']==0
    for rec,on in ((start,True),(stop,False)):
        rate=6-v if on else 3+v
        rows=[20,21] if on else [12,13]
        assert rec['choice']==v and rec['input']==3+v and rec['rate']==rate
        assert rec['statuses']==[0,0,0] and rec['line_parameter']==490 and rec['transfers']==15
        assert [rec['lines_per_period'],rec['period_us']]==[[4902,33360],[5876,39989]][rate-4]
        assert rec['rows']==rows and rec['window']==([2,3780] if on else [308,3174])
        assert rec['events']==[['rate',rate]]*3+[['command',k] for k in (4,5,6)]+[['row',j] for j in rows]
        assert rec['descriptor_unchanged'] and len(rec['schedule'])==1
        bit,wait,lr=rec['schedule'][0]
        assert bit==32 and wait==(1 if i<4 else 4)
        assert 0xd0110000<=int(lr,16)<0xd0110000+(lab/'Z30-R16/Z30/MODS/OG.PAT').stat().st_size
    for key in ('window','rows','period_us','lines_per_period','rate','input'):
        assert start[key]==b['runs'][idx][key]
    assert b['retry'][idx]['status']==(0 if idx%2 else 2)
for sweep,limit in zip(b['sweeps'],[760,634],strict=True):
    assert len(sweep)==24
    assert all(us==n*k//72 and (n>=3780)==(k<=limit) for k,n,us in sweep)
    assert {limit,limit+2} <= {k for k,n,us in sweep}
checks=[]
for i,(case,c) in enumerate(zip(r['cases'],r['clips'],strict=True)):
    v=i%2+1
    n=45 if i<2 else 60
    w,h,num,den,gop=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
    assert case['recorder']==[w,h,den,num,0,gop] and case['choice']==v
    fault,ok=r['attempts'][2*i:2*i+2]
    assert fault['case']==('unequal_pitch' if i<2 else 'missing_aud')
    assert ok['case']==('retry_pitch' if i<2 else 'retry_nal')
    assert fault['returned']==(9 if i<2 else gop) and fault['polls']==(100 if i<2 else 0)
    assert ok['returned']==n and ok['polls']==0
    for run,result in ((fault,1),(ok,0)):
        assert run['profile']==v and run['result']==result and run['acks']==[65536,131072,524288]
        assert run['leases']==run['freed'] and [k for _,k in run['leases']]==[46,47,52,51,48,49]
        assert len(set(p for p,_ in run['leases']))==6
        assert run['banks']==r['attempts'][0]['banks'] and run['banks'][0][1]==192*1024*1024
        intervals=sorted(run['banks']+[[c['ring'][0],c['ring'][1]],[c['workspace'][2],c['workspace'][3]*3+32768]])
        assert all(sum(a)<=b[0] for a,b in zip(intervals,intervals[1:]))
        codes=[(int(p,16)-0x43040100,b) for t,p,b in run['trace'] if t=='broadcast']
        assert codes==[(0,0)]+([(9,3),(10,0)] if result else [])+[(1,0),(2,0),(3,0),(2,0),(4,result)]
        pending=[];signals=set()
        for tag,a,b in run['trace']:
            if tag=='wait':pending.append((a,b))
            if tag=='signal':
                assert (a,b) in pending and (a,b) not in signals
                signals.add((a,b))
            if tag=='resume':
                assert pending.pop()==(a,b)
                signals.remove((a,b))
        assert not pending and not signals
    assert c['worker']==[[1,3],[8,4],[2,5],[256,6],[4,0]] and len(c['avc_writes'])==89
    assert c['decoded']==n and len(c['samples'])==n and c['samples'][-1][-1]==0
    assert c['workspace'][0]==ok['banks'][0][0]
    path=here/c['file']
    assert digest(path)==c['sha256']
    checks.append(verify(path,w,h,num,den,gop,n))
    inputs.append(path)
repeat=here/'repeat.json'
inputs.append(repeat)
series=data(repeat)
assert series['build']==r['build']
assert series['callbacks']==[dict(view_kind=1,pages=['Guide','Snake','LEVEL','Dendy test'],draw_or_alloc=[])]*4
assert len(series['attempts'])==len(series['clips'])==len(series['startup'])==len(series['restores'])==4
for i,(run,c,start,stop) in enumerate(zip(series['attempts'],series['clips'],series['startup'],series['restores'],strict=True)):
    v=2 if i<2 else 1
    w,h,num,den,gop=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
    n=[30,75,27,36][i]
    assert run['profile']==v and run['result']==0 and run['returned']==n
    assert run['leases']==run['freed'] and len(run['freed'])==6 and run['acks']==[65536,131072,524288]
    assert start['window']==[2,3780] and start['rate']==6-v and start['input']==4
    assert stop['window']==[308,3174] and stop['rate']==4 and stop['input']==4
    assert start['choice']==stop['choice']==v
    for phase in (start,stop):
        assert phase['statuses']==[0,0,0] and phase['descriptor_unchanged']
        assert phase['schedule'][0][:2]==[32,2+i%2]
    assert c['decoded']==n and c['stop_at']==(24 if n==27 else n)
    if n==27:assert c['groups']==[12,12,3] and c['outstanding_at_stop']==9
    path=here/c['file']
    assert digest(path)==c['sha256']
    checks.append(verify(path,w,h,num,den,gop,n))
    inputs.append(path)
all_runs=r['attempts']+series['attempts']
reference={}
wait_checks=[]
def inside_module(addr):
    return 0xd0110000<=int(addr,16)<0xd0110000+(lab/'Z30-R16/Z30/MODS/OG.PAT').stat().st_size
for name in ('bus','timeout'):
    path=here/f'cold-{name}.json'
    inputs.append(path)
    fault=data(path)
    assert fault['module']==r16['module']
    assert [t['case'] for t in fault['cases']]==['no_descriptor','bad_header','old_area','alt_area','bad_rate','resume_without_power',name,'reject_untrusted_ready']
    assert all(t['codes'][-1]==['0x43040104',1] and not t['files'] for t in fault['cases'])
    assert fault['boot']['power']==[['0x100efb30',4,1]]
    assert fault['boot']['ready']==1 and fault['boot']['windows']==[[308,3174]]
    assert fault['boot']['statuses']==([0,0,2] if name=='bus' else [0,0,0])
    if name=='timeout':
        assert fault['cases'][-2]['sleeps']==100 and fault['cases'][-2]['waiting']==[1]
for v in (1,2):
    path=here/f'cold-{v}.json'
    inputs.append(path)
    cold=data(path)
    assert cold['build']==r['build'] and cold['callbacks']==series['callbacks'][0]
    pub=cold['boot']['producer']
    assert pub==dict(fields=bytes([5,2,0,0,0,3+v]).hex(),parent=bytes([0,2,3+v]).hex(),
                     branch=0,publication=[4096,'0x101fc2d7'],bytes=148)
    assert pub==cold['start']['producer']==cold['stop']['producer']
    assert cold['boot']['mapped']==[bytes([5,0,3+v,0,0,2]).hex()]
    phases=cold['frontend']
    for cfg,phase,mode in zip(phases,['armed','recording','stopped'],[0,v,0],strict=True):
        assert cfg['phase']==phase and cfg['profile']==mode and len(cfg['trials'])==4
        for i,trial in enumerate(cfg['trials']):
            code=4 if i<2 else 8
            assert trial['code']==code and trial['params']==[[65535,65535],[3072,5120]][i%2]
            trace=trial['writes']
            assert len(trace)==88 and all(n==4 and 0x20069d00<=addr<=0x20069f00 and addr%4==0 for addr,n,val in trace)
            assert hashlib.sha256(b''.join(struct.pack('<III',*e) for e in trace)).hexdigest()==trial['reference_sha']
            regs={addr:val for addr,n,val in trace}
            assert regs[0x20069d00]>>16==regs[0x20069e78]>>16==trial['rows']==(3780 if mode else 3174)
            assert regs[0x20069d04]>>16==regs[0x20069e70]&65535==5600
            assert regs[0x20069e70]>>16==trial['t1_width']==(1400 if code==4 else 3360 if mode==2 else 4000)
            assert regs[0x20069e7c]>>16==trial['t2_width']==(1400 if code==4 else 4000)
            assert regs[0x20069ed4]==trial['height']==(794 if code==4 else 2688 if mode==1 else 2268)
    assert [f['initial'] for f in phases]==[0,17,17]
    for a,b in zip(phases[0]['trials'],phases[2]['trials'],strict=True):
        assert a['writes'][:-2]==b['writes'][:-2]
        assert a['writes'][-2:]==[[0x20069f00,4,1],[0x20069f00,4,17]]
        assert b['writes'][-2:]==[[0x20069f00,4,17]]*2
    reference[v]=[phases[1]['trials'][2]['writes'],phases[2]['trials'][0]['writes']]
    fp=here/f'rs-fault-{v}.json'
    inputs.append(fp)
    wait=data(fp)
    assert wait['profile']==v and wait['module']==r16['module']
    assert wait['waits']==[[0,0],[0,1],[8,0],[8,1],[4,1],[8,1],[4,0]]
    rh=2688 if v==1 else 2268
    assert wait['commits']==[[2,8,rh],[4,4,794],[5,8,rh],[6,4,794]]
    assert len(wait['clears'])==3 and inside_module(wait['clears'][0][0])
    assert wait['clears'][0][1:]==[0,0,10,1,1,0] and wait['prior_error']==[1,1]
    for c,count in zip(wait['clips'],[45,60],strict=True):
        wf=here/'waits'/c['file']
        inputs.append(wf)
        assert digest(wf)==c['sha256']
        shape=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
        wait_checks.append(verify(wf,*shape,count))
    if v==1:preview=phases[1]['trials'][:2]
    else:assert preview==phases[1]['trials'][:2]
    boot=cold['boot']
    for key in ('boot','start','stop'):
        assert cold[key]['sequence']==dict(packets=34,bytes=276,unchanged_followers=33,changed_offsets=([13,14,15,16] if key=='start' else []))
        assert cold[key]['transfers']==48
    assert boot['ready']==1 and boot['power']==[['0x100efb30',4,1]] and boot['notifications']==[4096]
    assert boot['statuses']==[0]*3 and boot['descriptor_unchanged'] and len(boot['board'])==21
    assert [a for a,lr in boot['invocations']]==['0x101fba44','0x10113e6c','0x1013fe06','0x10113b36','0x101139bc','0x10117804']
    assert inside_module(boot['invocations'][0][1]) and inside_module(boot['scheduled'][0][2])
    assert boot['scheduled'][0][:2]==[1,3] and boot['windows']==[[308,3174]]
    assert boot['rate']==boot['cached']==3+v
    assert [x for k,x in boot['events'] if k=='command']==[0,1,2,3,7,4,5,6]
    assert boot['events'][-2:]==[['row',12],['row',13]]
    for phase,profile in (('start',True),('stop',False)):
        t=cold[phase]
        assert t['schedule'][0][:2]==[32,3] and inside_module(t['schedule'][0][2])
        assert t['window']==([2,3780] if profile else [308,3174]) and t['choice']==v
        assert t['rate']==(6-v if profile else 3+v) and t['statuses']==[0,0,0]
        assert t['rows']==([20,21] if profile else [12,13]) and t['descriptor_unchanged']
    run=cold['attempt']
    assert run['case']=='cold' and run['returned']==120 and run['result']==0 and run['profile']==v
    assert run['leases']==run['freed'] and len(run['freed'])==6 and run['acks']==[65536,131072,524288]
    all_runs.append(run)
    c=cold['clip']
    w,h,num,den,gop=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
    assert c['decoded']==120 and c['groups']==[gop]*(120//gop) and c['stop_at']==120
    assert len(c['samples'])==120 and len(set(s[1] for s in c['samples']))==40
    path=here/c['file']
    assert digest(path)==c['sha256']
    checks.append(verify(path,w,h,num,den,gop,120))
    inputs.append(path)
inputs.append(here/'storage.json')
sd=data(inputs[-1])
assert sd['build']==r['build'] and len(sd['clips'])==4
assert len(sd['attempts'])==len(sd['startup'])==len(sd['restores'])==8
for i,(run,start,stop) in enumerate(zip(sd['attempts'],sd['startup'],sd['restores'],strict=True)):
    v=1+i//4
    case=['open','retry_open','close','retry_close'][i%4]
    assert run['case']==case and run['profile']==start['choice']==stop['choice']==v
    assert start['window']==[2,3780] and stop['window']==[308,3174]
    assert start['rows']==[20,21] and stop['rows']==[12,13]
    assert start['statuses']==stop['statuses']==[0,0,0]
    assert run['returned']==[9,48,45,51][i%4]
    assert run['result']==1-i%2 and run['trace'][-3]==['broadcast','0x43040104',run['result']]
    assert run['leases']==run['freed'] and len(run['freed'])==6 and run['acks']==[65536,131072,524288]
    assert run['events'][0][:2]==['open',1]
    if case=='open':
        assert run['stop_ticks']==200 and len(run['events'])==1
        assert ['broadcast','0x43040109',3] in run['trace']
    else:assert run['events'][1:]==[['close',82]]
    all_runs.append(run)
    if i%2:
        assert run['banks']==sd['attempts'][i-1]['banks']
        c=sd['clips'][i//2]
        w,h,num,den,gop=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
        path=here/c['file']
        assert c['decoded']==run['returned'] and digest(path)==c['sha256'] and path not in inputs
        checks.append(verify(path,w,h,num,den,gop,run['returned']))
        inputs.append(path)
assert len(all_runs)==22 and len(checks)==14
for run in all_runs:
    v=run['profile']
    for j,step in enumerate(run['auto_rawrs']):
        assert step['code']==[8,4][j] and step['phase']==[v,0][j]
        assert step['events']==(0 if j==0 else 1 if run['case']=='open' else 2)
        assert step['cache'] in ((0,4) if not j else (8,))
        assert step['size']==([1400,794] if j else [4000,2688 if v==1 else 2268])
        assert [k for k,lr in step['steps']]==['0x100f6d54','0x100f694c','0x100f6ce0','0x10074ce6','0x100b0368','0x100b2b8e']
        assert all(inside_module(lr) for k,lr in step['steps'])
        assert step['programmer_lr']=='0x100b2bc5' and step['commit']==['0x20068100',4,'0x100b2cb7']
        assert step['args']==('04' if j else '08')+'00000001000000ffffffff0000000000000000'
        expected=reference[v][j]
        # 101207cc modifies bit 0 only. On first use bit 4 still has its
        # reset value, until the subsequent 101207e0 sets it.
        assert expected[-2:]==[[0x20069f00,4,17]]*2
        if not step['cache']:expected=expected[:-2]+[[0x20069f00,4,1],[0x20069f00,4,17]]
        assert step['writes']==expected
    assert len(run['auto_rawrs'])==2
    assert run['auto_rawrs'][0]['rate']==6-v and run['auto_rawrs'][1]['rate'] in (4,5)
    mem=run['buffers']
    assert [q[0] for q in mem]==['0x10145b3a','0x1014696e','0x10145bae','0x101469e8']
    for fn,lr,_,_ in mem:
        assert 0xd0110000<=int(lr,16)<0xd0110000+(lab/'Z30-R16/Z30/MODS/OG.PAT').stat().st_size
    ih,rh=mem[2][2:]
    assert ih and rh and [q[2:] for q in mem]==[[0,0],[ih,0],[ih,rh],[0,rh]]
def ui_state(stock,blocks,limit):
    return dict(input=bytes([2,stock+2,stock+2]).hex(),blocks=blocks,
        fields=bytes([0,stock,stock]).hex(),quality=0,free=[(blocks*32768)&0xffffffff,blocks>>17],
        limit=limit,status=[1,0] if limit else [0,16])
def frame_path(run,blocks,limit):
    v=run['profile']
    stock=2 if run['case']=='repeat' else v+1
    cluster=65536 if run['case'] in ('cold','repeat','low_space_retry') or v==2 else 32768
    assert run['ui']==dict(**ui_state(stock,blocks,limit),checked=True,
        delivered=[8 if run['case']=='low_space_retry' else 1,7501000,limit,cluster]),run['ui']
    assert run['kick']==['0x102874f1',6-v]
    assert run['trace'].count(['enter','0xc2908550',16777216])==1
    n=0 if run['case'] in ('open','unequal_pitch') else run['returned']
    assert run['frame_events']==[[i,6-v,i+2] for i in range(-1,n)]
    return n+1
capacity=[]
frame_count=sum(frame_path(run,524288,946000) for run in all_runs)
for v in (1,2):
    fp=here/f'capacity-{v}.json'
    inputs.append(fp)
    case=data(fp)
    assert case['profile']==v and case['module']==r16['module']
    assert case['boot']['power']==[['0x100efb30',4,1]] and case['boot']['statuses']==[0,0,0]
    for denial,space in zip(case['denied'],(0,4096),strict=True):
        assert denial==dict(ui=ui_state(v+1,space,0),files=[],state=[[0,0]]*4,
            trace=[['enter','0xc2908550',bit] for bit in (16,16384,64,128)])
    rec=case['retry']
    assert rec['case']=='low_space_retry' and rec['profile']==v and rec['result']==0 and rec['returned']==60
    assert rec['leases']==rec['freed'] and len(rec['freed'])==6 and rec['acks']==[65536,131072,524288]
    assert rec['trace'][-3]==['broadcast','0x43040104',0]
    assert [t['code'] for t in rec['auto_rawrs']]==[8,4]
    frame_count+=frame_path(rec,32768,30000)
    path=here/'capacity'/case['clip']['file']
    assert digest(path)==case['clip']['sha256'] and path not in inputs
    inputs.append(path)
    shape=[(3840,2560,25000,1000,12),(3216,2160,30000,1001,15)][v-1]
    capacity.append(verify(path,*shape,60))
assert all(c['index']=='stco' for c in capacity)
assert all(c['index']=='co64' for c in checks+wait_checks)
all_clips=checks+wait_checks+capacity
totals=dict(clips=len(all_clips),frames=sum(len(x['counters']) for x in all_clips),
            seeks=sum(len(x['seek_frames']) for x in all_clips))
assert totals==dict(clips=20,frames=1146,seeks=89)
result=dict(totals=totals,capacity=dict(clips=capacity,rejections=4),frame_notifications=frame_count,scope='Bench only. No physical sensor, hardware encoder or SD card.',module=r['build']['module'],
    auto_rawrs_transitions=44,auto_rawrs_writes=3872,rawrs_trials=24,rawrs_writes_compared=2112,cold_starts=2,full_sequence_trials=6,r4_movie_callbacks=24,autonomous_starts=22,guard_cases=6,automatic_restores=22,rejections=30,negative_requests=10,line_samples=48,attempts=22,retries=8,sd_open_errors=2,sd_close_errors=2,released_pools=sum(len(a['freed']) for a in all_runs),image_buffers_released=2*len(all_runs),
    preview_matrix=len(matrix["cases"]),native_preview_descriptors=[data(here/f'cold-{v}.json')['boot']['producer'] for v in (1,2)],
    frames=sum(len(x['counters']) for x in checks),seeks=sum(len(x['seek_frames']) for x in checks),
    wait_scenarios=dict(clips=wait_checks,failures=6,preexisting_errors_preserved=2),clips=checks,files={f.relative_to(lab).as_posix():digest(f) for f in inputs})
assert (result['frames'],result['seeks'],result['released_pools'])==(816,64,132)
target=here/'verified.json'
if sys.argv[1]=='save':target.write_text(json.dumps(result,indent=2))
else:assert sys.argv[1]=='check' and data(target)==result
print('PASS',totals,frame_count,'native encoder notifications in primary and capacity tests, 22 primary REC cycles, 44 RAWRS transitions, 30 primary and 4 capacity rejections, 16 preview cases')
