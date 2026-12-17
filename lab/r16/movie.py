"""MOVFS integration test. Only request flags, OS and storage are simulated.
A successful mock open is a file lifecycle event, never a MOV quality result.
"""
from native import *
S=getw(0x102cb3a0)[0]+64
assert 0xc0000000<=S<0xd0000000
events=[]
def stub_open():
    name=read(g(0),32).split(b'\0')[0].decode('ascii')
    n=getw(S+4)[0]
    assert g(1)==S+0x3f0+0x88*n and g(0)==g(1)+0x64
    events.append(('open',n,name))
    if not success:return 0
    put(g(1)+4,0x50+n)
    return 1
def stub_close():
    events.append(('close',g(0)));return 1
def status():
    put(g(1),0);put(g(2),0);return 1
def init():
    u.mem_write(S,bytes(0x9c8));put(0xc1810ee4,S);put(S+8,10)
    for addr in [0x10199bb0,0x102ebcd2,0x102ebcfc,0x102eba2e,0x102ef37c,0x102ca09c]:
        t._stub(cam,addr,lambda:1)
    for addr in [0x102eba16,0x102f03c8,0x102ef39c,0x102ef254,0x102ec828,0x102eb970]:
        t._stub(cam,addr,lambda:0)
    for a,fn in [(0x102eb8b6,stub_open),(0x102eb8da,stub_close),(0x102ca0d4,status)]:t._stub(cam,a,fn)
def open_file(i=1,ok=True):
    global success
    success=ok
    name=fr'A:\DCIM\100NZ30\DSC_{i:04d}.~OV'
    u.mem_write(S+(0x68 if i==1 else 0x118),name.encode().ljust(32,b'\0'))
    flag=S+(0x50 if i==1 else 0x60)
    put(flag,1)
    call(0x102caa26 if i==1 else 0x102ca3b2)
    assert getw(flag)[0]==0 and getw(S,2)==(i,i) and events[-1]==('open',i,name)
def close_file(i):
    count=getw(S)[0];put(S+0x14c,i,0,0,0,0);put(S+0x64,1)
    call(0x102ca21a)
    assert getw(S+0x64)[0]==0 and getw(S)[0]==count-1
    assert events[-1]==('close',0x50+i),events[-1]
def packet(start,lines,sig=0x21,n=24):
    buf=M+0x19000
    w=struct.pack('<5B8xHH7x',0x81,0,0,12,sig,start,lines)
    u.mem_write(buf,w)
    through(0x1019d868,0x1019d870,buf,n)
    assert read(buf,24)==w and g(7)==buf
def test():
    register();init()
    cases=[]
    for v in (1,2):
        select(v);assert call(setfn,2,0,ctx)
        cfg(3 if v==1 else 2);row(6)
        packet(308,3174,n=20);packet(308,3174,sig=0x20)
        assert getw(spi_lines)[0]==0
        packet(308,3174)
        assert (getw(spi_start)[0],getw(spi_lines)[0])==(308,3174)
        allocate();open_file()
        assert getw(clip)[0] and getw(enabled)[0]==v
        open_file(2);close_file(1)
        assert getw(clip)[0] and getw(enabled)[0]==v
        if v==2:release()
        assert getw(clip)[0] and not call(setfn,3,0,ctx)
        close_file(2);assert not getw(clip)[0]
        if v==1:release()
        assert not getw(enabled)[0] and not getw(running)[0]
        cases.append(dict(profile=v,events=events[-4:],ring_first=v==2,spi_sample=[308,3174]))
        print('MOVFS PASS',v,events[-4:],flush=True)
    select(1);assert call(setfn,2,0,ctx);cfg(3);row(6)
    allocate();open_file(ok=False)
    assert not getw(clip)[0] and getw(opens)[0]==2 and getw(closes)[0]==4
    release()
    assert not getw(enabled)[0]
    print('PASS mock open failure, sensor observer is read only')
    (d/'movie.json').write_text(json.dumps(dict(scope='Native Z30 MOVFS requests. File IO and muxer simulated. No footage or physical REC. Passive synthetic SPI packet.',build=build,cases=cases,failed_open_rejected=True),indent=2))
if __name__=='__main__':test()
