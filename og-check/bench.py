"""Exercise the compiled OG CHECK menu and tick through the exact TEST 1 core and a RAM SD emulator."""
from pathlib import Path as P
import sys,struct,os
home=P(__file__).resolve().parent
if sys.flags.optimize: raise SystemExit('Disable Python -O')
sys.path.insert(0,str((home.parent/'lab')/'port'))
from probe_mod import *
from z30_extensions.host.config import pack_config,unpack_config
from unicorn import UC_HOOK_MEM_WRITE,UC_HOOK_MEM_READ
kit=P('trial')
case=sys.argv[1] if len(sys.argv)>1 else 'stock'
cfg=r'A:\Z30\WL.CFG'
A,B=0x3141474f,0x3142474f
files={'A:\\'+str(p.relative_to(kit)).replace('/','\\'):p.read_bytes() for p in (kit/'Z30').rglob('*') if p.is_file() and p.suffix!='.YF4'}
files[r'A:\Z30\MODS\OGCHECK.PAT']=P('OGCHECK.PAT').read_bytes()
lst=r'A:\Z30\MODS\MODS.LST'
files[lst]=(files[lst] if case=='full' else b'')+b'OGCHECK.PAT\r\n'
tag=0x314d4341
known=(987654,765432,12,4)
if case!='clean':files[cfg]=pack_config({tag:known})
if case=='previous':files[cfg]=pack_config({tag:known,A:(3,0,0,0),B:(2,0,0,0)})
class CheckCam(Recorder):
    fail_save=False
    def open(self):
        if self.fail_save and self.r(UC_ARM_REG_R1)==cl.CREATE and self._path(self.r(UC_ARM_REG_R0)).endswith('WL.CFG'):
            return 0x0437ffff
        return super().open()
import test_loader30 as tl
tl.Camera=CheckCam
t,cam,words=boot(kit,files)
print('pages',pages,'ticks',ticks)
assert words[9]==len(pages)==(5 if case=='full' else 1)
def put(addr,n):cam.uc.mem_write(addr,struct.pack('<I',n))
def view(n):
    for addr,v in [(ready_banner.TARGET,2),(ready_banner.VIEW_KIND,n),(ready_banner.UI_SERVICE_PHASE,1)]:
        cam.uc.mem_write(addr,bytes([v]))
    for addr in ready_banner.OVERLAY_BUSY:put(addr,0)
def call(fn,*args):
    value=t._call(cam,fn,*args,count=8000000)
    assert cam.r(UC_ARM_REG_PC)==0x10020000
    return value
for page in pages:
    sz,title,count,items,get,setfn,ctx=struct.unpack('<7I',cam.read_mem(page,28))
    addr=struct.unpack('<I',cam.read_mem(items+4,4))[0]
    if cam.read_mem(addr,11).startswith(b'Tests'):break
else:raise RuntimeError("missing menu")
assert count==9
kind,options,key,label,strings=struct.unpack('<BBHII',cam.read_mem(items,12))
assert (kind,options,key)==(3,4,9)
pointers=struct.unpack('<4I',cam.read_mem(strings,16))
assert [cam.read_mem(p,12).split(bytes(1))[0] for p in pointers]==[b'All',b'Drive',b'Bank 3',b'Buffers']
def tick(n=1):
    for _ in range(n):
        for fn,c in ticks:call(fn,c)
def state():return [call(get,i,ctx) for i in range(4,9)]
def action(i):assert call(setfn,i,0,ctx)==1
def records():return unpack_config(cam.files[cfg]) if cfg in cam.files else {}
drive,bank,ring,made=0xc18e5000,0xc18e5008,0xc26648d0,0xc1885e74
def forbidden(*args):raise AssertionError('unexpected hardware access')
for addr in (drive,bank,ring,made):
    cam.uc.hook_add(UC_HOOK_MEM_WRITE,forbidden,begin=addr,end=addr+3)
for addr in (0x80400000,0x55000000,0x57000000,0xc9700000):
    cam.uc.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,forbidden,begin=addr,end=addr+0xff)
view(0)
put(drive,{'missing':0,'model':0x55000000,'odd':3}.get(case,0xc9700000))
put(bank,{'stock':0,'model':0x57000000,'odd':5}.get(case,0x80400000))
put(ring,0);put(made,0)
tick()
assert state()==[0]*5 and (records().get(tag)==known if case!="clean" else not records())
mode={"drive":1,"bank":2,"buffers":3}.get(case,0)
assert call(get,9,ctx)==0
assert not call(setfn,9,4,ctx)
assert call(setfn,9,mode,ctx) and call(get,9,ctx)==mode
for addr in {0:[],1:[bank,ring,made],2:[drive,ring,made],3:[drive,bank]}[mode]:
    cam.uc.hook_add(UC_HOOK_MEM_READ,forbidden,begin=addr,end=addr+3)
action(1)
assert not call(setfn,9,(mode+1)%4,ctx)
cam.fail_save=case=='first-fail'
tick(8)
print('start',state())
assert state()[0]==(3 if mode in (1,2) else 2) and (A in records())==(not cam.fail_save)
cam.fail_save=False
if mode in (1,2):
    tick(9)
    assert state()==([4,3,0,0,3] if mode==1 else [4,0,3,0,3]),state()
    for tag_id in [A,B]:
        rid,combined,count,views=records()[tag_id]
        assert (combined>>12)&15==mode
        assert count==views==0 and combined&255==(4 if mode==1 else 64)
elif case=='cancel':
    action(3);tick()
    assert state()[0]==7 and B not in records()
else:
    if case not in ('no-ring','idle'):
        view(1)
        put(ring,123)
        put(made,40 if case=='model' else 60)
        tick(3)
        if case=='mixed':put(made,40);tick()
        if case=='odd':put(made,99999);tick()
        if case=='missing':put(drive,0xc9700000)
        assert B not in records() or (case=="previous" and records()[B][0]==2)
        put(ring,0);put(made,0)
    cam.fail_save=case=='second-fail'
    if case=='manual' or case=='no-ring':
        action(2)
        view(1)
        tick(12)
        assert B not in records() or (case=="previous" and records()[B][0]==2)
    view(0)
    tick(375 if case=='idle' else 26)
    print('final',state())
    assert case=="clean" or records()[tag]==known
    assert state()[0]=={'first-fail':5,'second-fail':6}.get(case,4)
    if case!='second-fail':
        rid,combined,count,views=records()[B]
        assert rid==(4 if case=="previous" else 1)
        assert (combined>>12)&15==mode
        assert combined&15=={'buffers':0,'model':2,'missing':5,'odd':8}.get(case,4)
        assert (combined>>4)&15=={'buffers':0,'model':2,'odd':8,'stock':1}.get(case,4)
        assert count>>24=={'model':40,'no-ring':0,'idle':0}.get(case,60)
        if case=='buffers':assert state()==[4,0,0,3,3]
        if case=='mixed':assert combined&0x600==0x600
        if case=='odd':assert combined&0x100
    else:assert A in records() and B not in records()
assert case=="clean" or records()[tag]==known
P("reports").mkdir(exist_ok=True)
P('reports',case+'.CFG').write_bytes(cam.files[cfg])
print('PASS',case)
