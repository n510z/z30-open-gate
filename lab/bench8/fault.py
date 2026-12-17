"""Fault injection in a disposable CPU instance. Stop at the first controller error."""
import mux,worker as x,session
from worker import *
mode=int(sys.argv[1]) if len(sys.argv)>1 else 1
def broken(v,record):
    w,h=record[:2]
    total=record[-1]
    for i,parts in enumerate(mux.encode(record,mux.yuv(record,total))):
        if i==0:
            parts[0]=parts[0][:4]+bytes([0x0a])+parts[0][5:]
        if i==total-1:
            call(0x102acd4c)
            event(encbox,32)
            p=0x7800a000
            put(p,2,9,6,x.cursor,1,len(parts[1]),x.cursor+6)
            u.mem_write(x.cursor,b''.join(parts))
            irq(4,64,p)
            event(encbox,256)
        else:
            assert not x.complete(i,parts,total,w,h)
    assert getw(dev+68,2)==(total,total)
    assert getw(0xc1d7a594)[0]==0
    error('missing_aud',v)
def bad_pitch(v,record):
    desc=0x7800b000
    addr=getw(desc+44)[0]
    # Obtain a tenth descriptor from the native allocator and corrupt only
    # the second pitch. Reuse the virtual ISP event context from start-up.
    assert call(0x10146a6c,M+0x104d5,9,desc,desc+256)
    assert addr!=getw(desc+44)[0]
    a,b=struct.unpack('<HH',read(desc+26,4))
    assert a==b==3984
    u.mem_write(desc+28,struct.pack('<H',b-16))
    call(0x100a69de,0x78005000)
    host_event(encbox,16)
    assert getw(dev+68,2)==(9,0)
    error('unequal_pitch',v)
class Detected(Exception):pass
def error(kind,v):
    assert queue==[(encbox,4096)],queue
    assert not fs and not x.work and not x.groups and streams[81].getvalue()==bytes(4)+b'mdat'
    event(encbox,4096)
    host_event(encbox,16)
    assert queue==[(0xc1f68ea0,16384)] and state()[1]==[2,5] and x.work==[2]
    result=dict(profile=v,condition=kind,encoder_fault=4096,controller_event=16384,encoder_state=state()[1],stop_request=x.work[0],media_written=False)
    print('PASS',result)
    (out/f'fault-{kind}-{v}.json').write_text(json.dumps(result,indent=2))
    raise Detected
session.alignment=32768;put(S+8,10);cold()
assert mode in (1,2) and not sys.flags.optimize
try:drive.trace(mode,{'nal':broken,'pitch':bad_pitch}[sys.argv[2]])
except Detected:pass
else:raise AssertionError('Missing fault notification')
