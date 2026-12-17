"""C1.20 recording admission. External inputs are volatile settings and card telemetry."""
from session import *
from worker import encbox
import session
large_files=True
src=0xc2908808
props=0xc29085f0
status=0xc18c9da0
blocks=0x80000
lookups=[]
decisions=[]
kicks=[]
def configure(stock,quality=0):
    assert stock in (2,3,4) and quality==0
    u.mem_write(src,bytes(0x188))
    put(src+0x184,1)
    u.mem_write(src,bytes((2,stock+2,stock+2)))
    u.mem_write(src+0x31,b'\x01')
    u.mem_write(src+0x15,b'\x01')
    u.mem_write(src+0x16,b'\x02')
    put(0xc18c9dcc,1)
    # Initial movie parameters as copied at 101560fa..10156112.
    u.mem_write(M+0x1b005,bytes((2,stock+2,stock+2,0,1)))
def cardinfo():
    assert g(0)==0
    p=g(1)
    u.mem_write(p,bytes(96))
    put(p,256)
    put(p+28,session.alignment)
    put(p+0x28,blocks*32768//session.alignment,0)
    put(p+0x50,8000)
    put(p+0x58,1)
    lookups.append(blocks)
    return 0x4370080
t._stub(cam,0x10363026,cardinfo)
t._stub(cam,0x10363bc6,lambda:int(large_files))
t._stub(cam,0x101894b0,lambda:1)
def clock_us():
    put(g(0),1000000,0)
    return 1
def clock_ms():
    put(g(0),0,1000)
    return 1
t._stub(cam,0x101d8300,clock_us)
t._stub(cam,0x1021cea2,clock_ms)
def decision():
    assert lookups and getw(props)[0]==1
    decisions.append(dict(input=read(src,3).hex(),blocks=lookups[-1],fields=read(props+4,3).hex(),
        quality=read(props+12,1)[0],free=list(getw(props+0x48,2)),limit=getw(props+0xc8)[0],
        status=list(getw(status,2))))
hook(0x10285f28,decision)
def kick():
    kicks.append([hex(cam.r(UC_ARM_REG_LR)),read(0xc239bbe4,1)[0]])
hook(0x102a1ed6,kick)
def checked():
    assert g(0)==1
    decisions[-1]['checked']=True
hook(0x10285fd4,checked)
def delivered():
    req=g(0)
    count,max_time,limit,ptr=getw(req+12,4)
    assert ptr==0xc29087d8 and count==getw(ptr)[0] and count==(1 if large_files else 8)
    info=getw(req+8)[0]
    lo,hi,cluster=getw(info+16,3)
    assert cluster==session.alignment and (lo|(hi<<32))==blocks*32768
    assert limit==decisions[-1]['limit'] and max_time==7501000
    decisions[-1]['delivered']=[count,max_time,limit,cluster]
hook(0x102a1f56,delivered)
for fn in (0x10285d7e,0x10290392,0x10285994,0x10285706,0x102853fe,0x1028fb82,0x1029027a,0x102872f8,0x102a1ed6):
    assert fn not in cam.services
def first_frame(step):
    global frames
    frames=[]
    next_frame(-1,step)
def next_frame(i,step):
    # Minimal ISP job using the same movie settings structure as preview.
    # The native consumer must queue event 32 for the encoder itself.
    job,info=job_area,info_area
    u.mem_write(job,bytes(0x274))
    put(job+0x144,info,i+2)
    put(job+0x30,1)
    rate=read(0xc239bbe4,1)[0]
    assert rate in (4,5) and read(info+0x4d5,1)==bytes([2])
    put(info+4,0)
    u.mem_write(info+0x4d6,bytes((rate,rate)))
    put(info+0x1758,1000000+round((i+1)*(40000 if rate==5 else 100100/3)),0)
    n=len(kicks)
    assert (encbox,32) not in queue
    call(0x102872f8,job)
    assert kicks[n:]==[['0x102874f1',rate]],(i,kicks[n:],read(0xc18c9d70,4),queue)
    frames.append([i,rate,getw(0xc18c9d80)[0]])
    assert ((APP,0x1000000) in queue)==(i==-1),(i,frames[-1],queue)
    if i==-1:step(APP,0x1000000)
    assert (encbox,32) in queue
