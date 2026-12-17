"""Z30 C1.20 R4. Run the actual card mod in Wonder Lantern's ARM camera fixture.
Only SD / OS, recording lifecycle, driver stimuli, scratch memory and device registers are hosted.
The activation choice is made via the mod's real registered menu page, never by writing its state.
"""
from pathlib import Path
import sys,struct,json,hashlib
d=Path(__file__).resolve().parent
lab=d.parent
sys.path[:0]=[str(lab/'port'),str(lab)]
from probe_mod import Recorder,pages,paths
import test_loader30 as loader
from test_loader30 import card,boot,cardfiles,build_mod_fnv
from unicorn.arm_const import *
from unicorn import UC_HOOK_MEM_WRITE
from tests.test_card_loader import STACK
kit=lab/'Z30-R4'
if 'disk' in sys.argv:
    files={};fat={}
    for name,buf in cardfiles(lab/'r4.img'):
        fat[name]=hashlib.sha256(buf).hexdigest()
        assert fat[name]==hashlib.sha256((kit/name).read_bytes()).hexdigest()
        if not name.endswith('.YF4'):files['A:\\'+name.replace('/','\\')]=buf
    assert set(fat)=={p.relative_to(kit).as_posix() for p in (kit/'Z30').rglob('*') if p.is_file()}
    (d/'fat.json').write_text(json.dumps(fat,indent=2))
else:
    files={'A:\\'+str(p.relative_to(kit)):p.read_bytes() for p in (kit/'Z30').rglob('*') if p.is_file() and p.suffix!='.YF4'}
loader.Camera=Recorder
t,cam,api=boot(kit,files)
u=cam.uc
read=lambda a,n:bytes(u.mem_read(a,n))
def getw(a,n=1):return struct.unpack('<%dI'%n,read(a,n*4))
def put(a,*args):u.mem_write(a,struct.pack('<%dI'%len(args),*args))
def call(fn,*args):
    return through(fn,0x10020000,*args)
def through(fn,until,*args):
    u.reg_write(UC_ARM_REG_SP,STACK-1024);u.reg_write(UC_ARM_REG_LR,0x10020001)
    for reg,value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),(*args,0,0,0,0)):
        u.reg_write(reg,value)
    if len(args)>4:put(STACK-1024,*args[4:])
    u.emu_start(fn|1,until,count=700000)
    assert cam.r(UC_ARM_REG_PC)==until,(hex(fn),hex(cam.r(UC_ARM_REG_PC)))
    return cam.r(UC_ARM_REG_R0)
print('pages',list(map(hex,pages)))
assert len(pages)==5 and api[9]==5
for page in pages:
    _,_,_,items,get,setfn,ctx=getw(page,7)
    title=read(getw(items+4)[0],20).split(b'\0')[0].decode()
    if title=='Open Gate':break
else:raise AssertionError('OG menu missing')
opts=[read(p,24).split(b'\0')[0].decode() for p in getw(getw(items+8)[0],3)]
print('choices',opts)
service=call(api[13],build_mod_fnv('n510z.og'),1)
assert service
ver,n,plan,start,stop=getw(service,5)
assert ver==1 and n==20
build=json.loads((d/'build.json').read_bytes())
assert hashlib.sha256((kit/'Z30/MODS/OG.PAT').read_bytes()).hexdigest()==build['module']
for s in build['sites']:
    # SDK fixture does not automatically reflect its dual-mapped RAM code alias.
    site=int(s['site'],16);size=s['length']
    alias=read(site+card.DRAM_ALIAS,size)
    assert alias!=read(site,size) and alias!=bytes(size),s
    u.mem_write(site,alias)
print('registered',len(build['sites']),'SDK sites',flush=True)
M=0x51000000
u.mem_map(M,0x20000)
u.mem_map(0x20060000,0x10000)
u.mem_map(0x24070000,0x2000)
def row(label,flag=0):
    req=bytearray(256);req[0]=label;req[0x8c]=flag;u.mem_write(M,bytes(req))
    result=through(0x1013b07e,0x1013b0a2,1,M)
    assert read(M,256)==req
    return result
def table(code):
    a=call(0x100f6630,code,0);b=call(0x100f665a,code,0)
    h=lambda p:struct.unpack('<H',read(p,2))[0]
    return [h(a),h(a+368),h(b+22),h(b+26),h(b+108)]
def frame(code):
    u.mem_write(M,bytes(1024));put(M+4,M+256);put(M+256,0x81000000);put(M+512,code)
    call(0x1014688e,M,M+512,0,0)
    return list(struct.unpack('<4H',read(M+30,8)))+[getw(M+48)[0]-getw(M+44)[0]]
def sizes(code):
    return list(struct.unpack('<HH',read(call(0x1020bffc,code),4)))
def window(on):
    p=M+512
    buf=struct.pack('<4H8xBBH12xIIH22x',56,186,5600,3174,2,1,186,71,((190 if on else 186)<<16)|56,3728 if on else 3174)
    u.mem_write(p,buf);call(0x101208b0,0,p,p+16);call(0x100c11a8,0,p+32)
    assert read(p,len(buf))==buf
    return [*struct.unpack('<4H',read(0x20068508,8)),getw(0x20068814)[0]&65535,getw(0x2006123c)[0]]
def avc(w,h,f):
    buf=M+0x4000;u.mem_write(buf,bytes(8192))
    for pc in (0x102e9cc8,0x103967bc):t._stub(cam,pc,lambda:buf)
    writes=[]
    token=u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,t,a,n,v,c:writes.append((hex(a-0x24070000),n,v)),begin=0x24070000,end=0x24071fff)
    rc=call(0x102dfbfe,15,1,w,h,140625,140625,f,1,20,1,0,0,0,5,1,1,1,1,buf+4096)
    assert not rc and getw(buf+4096)[0]==buf
    call(0x102dff5c,buf,0,0,0)
    u.hook_del(token)
    return writes
def select(v):
    assert call(setfn,1,v,ctx)==1 and call(get,1,ctx)==v
    return getw(call(plan),14)
if __name__=='__main__':
    for v in (0,1,2,0):
        p=select(v);print('plan',p,flush=True)
        assert call(start,p[3],p[4],p[7],(6000*p[9]+511)&~511)
        assert call(setfn,2,0,ctx)
        print('rows',row(6),row(6,1),row(6),flush=True)
        print('ISP',table(8),'size',sizes(2),'frame',frame(2),flush=True)
        print('window',window(v>0),flush=True)
        a=avc(3840,2160,p[3]//p[4])
        print('AVC',len(a),[x for x in a if x[2] in [2160,2560,3840,3216]],hex(call(stop)),flush=True)
