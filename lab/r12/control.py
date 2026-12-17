"""Native 120-byte fanout, dispatch the exact event bits submitted to the kernel."""
from movie import *
ctrl=0xc1f68ed8;enc=0xc1f68cc8;rec=0xc1f69750;request=M+0x1a000
mailbox={0xc1f68ea0:0x102a12a0,0xc1f68c20:0x102ac7fe,0xc1f690a0:0x102ad980,0xc2908550:0x10286460}
states={0xc1f68ea0:0xc18110d0,0xc1f68c20:0xc18110c0,0xc1f690a0:0xc18110dc,0xc2908550:0xc18c9d71}
queue=[];log=[];boundary=set();codec=[]
codec_endpoint=0x53000000
def posted():
    addr,bits=g(0),g(1)
    if addr==codec_endpoint:
        codec.append(bits)
        if bits==8:u.mem_write(getw(0x102c94b8)[0],bytes([4]))
        if bits==4:u.mem_write(getw(0x102c94b8)[0],bytes([0]))
        if bits==16:put(getw(0x102c94b8)[0]+0x3c,1)
        return 1
    queue.append((addr,bits))
    log.append([hex(addr),hex(bits),hex(cam.r(UC_ARM_REG_LR))])
    return 1
def wait_flag():
    if g(2):put(g(2),g(1))
    return 1
def buffers():
    put(g(1),0x81000000+0x1000000*g(0));put(g(2),0x10000000)
    return 1
def setup():
    register();init()
    put(getw(0x102c94b8)[0]+4,codec_endpoint)
    for a,fn in [(0x102abe3e,buffers),(0x10199cdc,posted),(0x10199e12,wait_flag)]:
        t._stub(cam,a,fn)
    for a in (0x105159c0,0x104b8f86,0x10483dc8,0x102abb64,0x104b908e,0x10199e04,0x10199e0a,0x1021994a,0x10483824,0x102ae070,0x102bd540,0x10204c04):
        t._stub(cam,a,lambda:0)
        boundary.add(hex(a))
def requested(a):return list(read(a+0x6e,3))
def event(addr,bits):
    assert (addr,bits) in queue,(hex(addr),bits,queue)
    queue.remove((addr,bits))
    call(mailbox[addr],bits)
def command(code,q=0,res=0,limit=60000):
    msg=bytearray(120)
    msg[0x6e:0x71]=bytes([res,code,q])
    struct.pack_into('<I',msg,0x64,limit)
    u.mem_write(request,bytes(msg))
    call(0x102ab6da,request)
    assert read(request,120)==msg and read(ctrl,120)==msg
    event(0xc1f68ea0,1)
    assert read(request,120)==msg
def tasks(reverse=False):
    before=bytes(read(ctrl,120))
    assert read(enc,120)==read(rec,120)==before
    order=[0xc1f690a0,0xc1f68c20]
    for a in (order[::-1] if reverse else order):event(a,1)
    return list(struct.unpack('<BBHH2xIIB',read(enc+0x78,17))),list(getw(rec+0xe0,6))
def state():
    return [list(read(a,2)) for a in states.values()]
def host_event(a,bits):
    log.append([hex(a),hex(bits),'host queue completion'])
    call(mailbox[a],bits)
def stop_init():
    # OS and empty hardware queues. The tasks' transitions and response bits run in Nikon code.
    for a in (0x102ac296,0x102abe60,0x102acd86,0x10483832,0x10515a3e,0x10483c6a,
              0x10483a6a,0x10204c40,0x10483dfe,0x102bd568):
        t._stub(cam,a,lambda:0);boundary.add(hex(a))
    def drained():
        if g(1):put(g(1),1)
        return 1
    t._stub(cam,0x102ad64e,drained);boundary.add('0x102ad64e')
def shut(debug=False,drain=True,ui=False,frames=42,elapsed=1400,completion=None,retire=None):
    def trace(name):
        if debug:print(name,state(),[(hex(a),b) for a,b in queue],flush=True)
    if not ui:call(0x102ab6de)
    event(0xc1f68ea0,2);event(0xc1f68c20,2)
    trace('stop')
    assert state()[1]==[1,1]
    if drain:
        # Simulated encoder progress at the last complete group of three.
        # Firmware checks elapsed time >1s and the counters at +8,+12,+0x14.
        stats=0xc1f68d90
        slot=getw(stats+0xc8)[0]
        assert frames%3==0 and elapsed>1000
        put(stats+8,frames,frames)
        put(stats+0x14+4*slot,frames)
        put(stats+0x3c+4*slot,elapsed)
    for count in range(201):
        host_event(0xc1f68c20,16)
        if state()[1][0]==2:break
    trace(('drain',count+1))
    assert state()[1][0]==2 and count+1==(1 if drain else 200)
    if completion:completion()
    else:host_event(0xc1f68c20,128)
    if ui:
        call(0x104762a4)
        event(0xc2908550,128)
    else:call(0x102ab6e2)
    event(0xc1f68ea0,4);event(0xc1f690a0,2)
    host_event(0xc1f690a0,256);trace('mux')
    if not ui:call(0x102ab6ea)
    event(0xc1f68ea0,16)
    trace('exit')
    event(0xc1f68c20,4)
    if retire:retire()
    event(0xc1f690a0,8)
    trace('done')
    assert all(a[0]==0 for a in state()[:3]) and not queue,(state(),queue)
    print('drain',count+1,codec,flush=True) if debug else None
    return count+1
if __name__=='__main__':
    setup();stop_init()
    select(1);assert call(setfn,2,0,ctx)
    for i in range(2):
        command(2)
        print(tasks(),state(),queue,flush=True)
        row(6);allocate();open_file();close_file(1);release()
        shut(True)
