"""Cross-check the loaded SDK module against independent stock and YA code paths.
The driver input is synthetic, not an actual signal from the sensor."""
from paths import *
from video_probe import probe,files as references,expected
import hashlib
assert sys.flags.optimize==0
def digest(x):return hashlib.sha256(x).hexdigest()
rom=(kit/'EG209020.BIN').read_bytes()
ya=references['Z50YA'].read_bytes()
assert digest(rom)==expected[2]==build['rom'] and digest(ya)==expected[1]
def check_tables(v):
    a=call(0x100f6630,8,0);b=call(0x100f665a,8,0)
    x=bytearray(rom[0x1586c48:0x1586c48+376]);y=bytearray(rom[0x1587d3c:0x1587d3c+148])
    if v==1:
        struct.pack_into('<H',x,0,3780)
        struct.pack_into('<H',y,22,3780)
        struct.pack_into('<H',y,108,2688)
    elif v==2:
        x=ya[0x134d14c:0x134d14c+376];y=ya[0x134e0c8:0x134e0c8+148]
    assert read(a,376)==x and read(b,148)==y
    return [digest(x),digest(y)]
stock_crop=[4000,2268,6,8,3976,2236,3976,2236]
def check_ring(desc,slot,resize,resize_bytes):
    # These three test slots independently validate the plane boundaries.
    # Exercise the Y and UV offsets returned by Nikon on three successive slots.
    mem0=0x81000000
    probe=0x86000000
    span=(slot*3+4095)&~4095
    size=(resize_bytes+4095)&~4095
    u.mem_map(mem0,span);u.mem_map(probe,size)
    try:
        pitch,plane,w,h,uv=desc
        assert pitch>=w and plane>=h and uv>=pitch*plane and uv+pitch*plane//2<=slot
        for i in range(3):
            at=mem0+i*slot
            for pos in [0,pitch*(h-1)+w-1,uv,uv+pitch*(h//2-1)+w-1]:
                assert pos<slot
                u.mem_write(at+pos,bytes([i+1]))
        for i in range(3):
            for pos in [0,pitch*(h-1)+w-1,uv,uv+pitch*(h//2-1)+w-1]:
                assert read(mem0+i*slot+pos,1)==bytes([i+1])
        last=resize[0]*resize[2]-1
        assert 0<=last<resize_bytes
        u.mem_write(probe+last,b'X')
        assert read(probe+last,1)==b'X'
        return dict(slots=3,bytes_per_slot=slot,last_chroma_byte=uv+pitch*(h//2-1)+w-1,
                    last_resize_byte=last,scope='ARM test memory, boundary markers only')
    finally:
        u.mem_unmap(mem0,span);u.mem_unmap(probe,size)
def alloc_cap(v):
    return [(25000,1000,13028352,13608448),(25000,1000,15418368,16128000),(30000,1001,13028352,13608448)][v]
def run(v,cancel=False):
    p=select(v)
    w,h=[(3840,2160),(3840,2560),(3216,2160)][v]
    num,den,slot,resize_bytes=alloc_cap(v)
    assert p[:5]==(v,w,h,num,den)
    code=2 if v==2 else 3
    assert call(setfn,2,0,ctx)==1
    assert not call(setfn,1,0,ctx) and not call(setfn,2,0,ctx)
    config=cfg(code)
    assert config[:4]==[0,code,1,15 if v==2 else 12]
    assert getw(enabled)[0]==v
    req=M+0xe100;profile=req+256
    u.mem_write(req,bytes([0,code,0]))
    call(0x10355754,req,profile)
    rates=list(getw(profile,7))
    assert rates[1:3]==[num,den]
    for label,index in [(0,1),(4,9),(5,11),(7,15),(8,17),(9,19),(10,21),(11,22),(12,23)]:
        assert row(label)==index
        assert sizes(2)==[3840,2160]
        assert window(False)==[56,186,5600,3174,186,3174]
    assert [row(6),row(6,1),row(6)]==([21,20,21] if v else [13,12,13])
    exp_rows=3780 if v else 3174
    y=190 if v else 186
    win=window(v!=0)
    assert win==[56,y,5600,exp_rows,y,exp_rows],win
    # Reject mismatched TG offsets in the handler (no change to native argument).
    u.mem_write(M+512,struct.pack('<IIH22x',71,(186<<16)|56,3728))
    call(0x100c11a8,0,M+512)
    assert getw(0x2006123c)[0]==3728
    isp=table(8);hashes=check_tables(v)
    rh=2688 if v==1 else 2268
    assert isp==[exp_rows,3360 if v==2 else 4000,exp_rows,4000,rh]
    assert table(4)==[exp_rows,1400,exp_rows,1400,794]
    # The descriptor producer resolves T2 through a second code path.
    out_size=M+0xe820
    for k,pair in [(4,(1400,794)),(8,(4000,2688 if v==1 else 2268))]:
        for area in range(5):
            if not call(0x100f665a,k,area):continue
            assert call(0x100f694c,k,area,out_size)==1
            assert struct.unpack('<HH',read(out_size,4))==pair
    assert call(0x100f694c,8,255,out_size)==0
    assert struct.unpack('<HH',read(out_size,4))==pair
    for fn,off,stock,n in [(0x100f6630,0x134cce4,0x115a67e0,376),(0x100f665a,0x134df0c,0x115a7b80,148)]:
        ptr=call(fn,4,0)
        assert read(ptr,n)==(ya[off:off+n] if v else read(stock,n))
        assert (ptr==stock)==(not v)
    assert sizes(2)==[w,h]
    assert frame(1)[2:4]==[1920,1080] and sizes(0)==[1280,720]
    desc=frame(2);chroma=(3984*(h+20)+255)&~255
    assert desc==[3984,h+16,w,h,chroma]
    assert desc[4]+3984*(h+20)//2<=slot
    diag=extra()
    assert diag['row_c']==diag['row_b']==(21 if v else 13)
    assert diag['resize']==[6000,4000,rh,4000,rh]
    assert diag['resize_slot']==resize_bytes
    assert diag['rings']==[[0x82600000,slot*3,slot,3],[0xede3b000,0xc6cc00*5,0xc6cc00,5]],diag
    assert metadata(1)[:4]==[1920,1080]*2 and metadata(0)[:4]==[1280,720]*2
    diag['metadata']=metadata()
    assert diag['metadata'][:4]==[w,h,w,h]
    if cancel:
        assert call(setfn,3,0,ctx) and call(get,1,ctx)==0
        assert list(getw(0xc18dcf40,8))==stock_crop
        assert not getw(enabled)[0]
        select(v);assert call(setfn,2,0,ctx) and cfg(code,1)[:2]==[0,code]
        row(6)
    imp,ring=allocate()
    assert imp==[0xafa64000,0x2d9c000,0x16ce000,2] and ring==[0x8a600000,40*slot,slot,40]
    assert getw(running)[0] and not call(setfn,3,0,ctx)
    diag['imp']=imp;diag['main']=ring
    for i in range(81):
        assert call(0x10126df6,getw(0xc26648d0)[0],i,M+0xe300)
        assert getw(M+0xe300,2)==(ring[0]+(i%40)*slot,slot)
    diag['wrap_checks']=81
    # Ask Nikon for the actual frame descriptor from this ring.
    buf=M+0xe400;u.mem_write(buf,bytes(256))
    assert call(0x10146a28,M+0x104d5,buf)
    assert list(struct.unpack('<4H',read(buf+30,8)))==desc[:4]
    assert getw(buf+44,2)==(ring[0],ring[0]+desc[-1])
    diag['virtual_memory']=check_ring(desc,slot,diag['resize'],resize_bytes)
    exp=[1000,660,1000,660,500,330] if v==1 else [1000,567,1000,567,500,284]
    assert diag['pyramid']==[exp]*5
    assert 4512*exp[1]+1504*exp[-1]<=0x351a00
    assert diag['crop']==([4000,2688,6,8,3976,2640,3976,2640] if v==1 else stock_crop)
    f=num//den
    actual=avc(3840,2160,f)
    ref=probe('Z50YA',ya,w,h,f)['writes']
    assert len(actual)==89 and [tuple(i) for i in actual]==[tuple(i) for i in ref]
    stock=probe('Z30loader',rom,3840,2160,f)['writes']
    delta=sum(tuple(x)!=tuple(y) for x,y in zip(actual,stock))
    if v:assert delta>0
    else:assert delta==0
    mask=getw(flags)[0]
    if not cancel:assert mask==(0xf7ff if v else 0),hex(mask)
    release()
    assert not getw(running)[0] and not getw(enabled)[0]
    assert metadata()[:4]==[3840,2160]*2
    assert list(getw(0xc18dcf40,8))==stock_crop and row(6)==13
    assert frame(2)==[3984,2176,3840,2160,8685312] and sizes(2)==[3840,2160]
    assert table(8)==[3174,4000,3174,4000,2268]
    assert table(4)==[3174,1400,3174,1400,794]
    assert window(False)==[56,186,5600,3174,186,3174]
    assert [tuple(i) for i in avc(3840,2160,f)]==[tuple(i) for i in stock]
    print('PASS',opts[v],desc,'AVC vs YA 89/89, differing from stock',delta,'restored',flush=True)
    return dict(profile=opts[v],rate_input=[num,den],stock_input=[3840,2160],window=win,isp=isp,table_sha=hashes,descriptor=desc,
                stop='native ring release',reset_test=cancel,restored=True,callback_mask=mask,config=config,native_rate_table=rates,details=diag,AVC_writes=actual,vs_YA=89,changed_vs_stock=delta)
assert call(get,1,ctx)==0
select(1);assert not call(setfn,2,0,ctx)
register()
for mode,code,res in ((1,2,0),(1,4,0),(2,3,0),(2,2,1)):
    select(mode);assert call(setfn,2,0,ctx);cfg(code,res=res)
    assert getw(enabled)[0]==0 and row(6)==13 and metadata()[:4]==[3840,2160]*2
p=M+0x12000;u.mem_write(p,b'\x02')
assert call(0x1014696e,p,18)
assert region(0x44)==[0x8a600000,18*0xc6cc00,0xc6cc00,18]
assert call(0x101469e8)
select(1);assert call(setfn,2,0,ctx);cfg(3);row(6)
assert not call(0x1014696e,p,61)
assert not getw(running)[0] and not getw(enabled)[0] and row(6)==13
assert call(0x100cc780,44)
assert not call(setfn,1,3,ctx)
cases=[run(v,cancel) for v,cancel in [(0,False),(1,False),(2,False),(1,True),(2,True),(0,False)]]
out=dict(scope='R18 developer module. Unicorn SDK core and native Z30 calls. Simulated SD services, OS, heap, mode requests and TG input. Native pool allocation and release. Separate function calls, no physical CMOS, encoder output, real REC or MOV.',modules=api[9],loader=cam.files['A:\\Z30\\WL.LOG'].decode().strip(),build=build,choices=opts,card='disk' in sys.argv,cases=cases)
(d/('disk-results.json' if 'disk' in sys.argv else 'results.json')).write_text(json.dumps(out,indent=1))
