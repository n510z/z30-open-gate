"""Follow command 4 through the real drive selector. No device IO.
Never substitute invented camera data for measured timings.
"""
from tasks import *
import timing, menu
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB
drive=0x55000000
source=0x10020000
u.mem_map(drive,0x168000)
put(0xc18e5000,drive)
req=M+0x1d000
def ya_offsets(og):
    image=(lab.parent/'test/out-YA/EG1630YA.BIN').read_bytes()
    assert hashlib.sha256(image).hexdigest()=='9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139'
    x=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    for a,n in [(source,len(image)),(0xc1800000,0x200000),(0xd038c000,0xc000),(M,0x20000),(drive,0x168000)]:
        x.mem_map(a,(n+4095)&~4095)
    x.mem_write(source,image)
    x.mem_write(0xc18faf48,struct.pack('<I',drive))
    if og:x.mem_write(0xd0395ec0,b'OGT1'*2)
    out=[]
    for kind in [5,9]:
        x.reg_write(UC_ARM_REG_SP,M+0x4000)
        x.reg_write(UC_ARM_REG_R0,4)
        x.reg_write(UC_ARM_REG_R1,req)
        x.mem_write(req,bytes([kind]))
        x.emu_start(0x1011a85f,0x101209c0,count=2000)
        assert x.reg_read(UC_ARM_REG_PC)==0x101209c0
        out.append([x.reg_read(r)-drive for r in (UC_ARM_REG_R0,UC_ARM_REG_R1)])
    return out
def z30_offsets(kind):
    put(req,kind)
    # The same execution path is also run with a later stop point.
    u.ctl_remove_cache(0x101401f6,0x10140220)
    through(0x10139f44,0x101401f6,4,req)
    return [g(i)-drive for i in range(2)]
def trace(v,capture=None):
    screen=menu.choose_profile(v)
    conf,record=start_ui(2 if v!=2 else 3,0)
    assert record[:2]==[[3840,2160],[3840,2560],[3216,2160]][v]
    kind=call(0x1013d7de,5,0,2,0,0,0)
    assert kind==6
    data,lengths=z30_offsets(kind)
    assert data==0xe24c0 and lengths==0xe36c0
    # Construct a minimal fixture only from the published command fields.
    sample=struct.pack('<5B8xHH7x',129,0,0,12,33,308,3174)
    u.mem_write(drive+data,sample);put(drive+lengths,24)
    rows=[]
    for flag in [0,1]:
        put(req+0x8c,flag)
        ptr=through(0x1013b07e,0x1013ae1e,1,req)
        rows.append((ptr-drive-0x8d0)//80)
    assert rows==([21,20] if v else [13,12])
    through(0x10139f44,0x1019d870,4,req)
    assert g(1)==24
    output=read(g(7),24);command=struct.unpack_from('<HH',output,13)
    assert command==((2,3780) if v else (308,3174))
    assert output[:13]==sample[:13] and output[17:]==sample[17:]
    assert (g(7)!=drive+data)==bool(v)
    assert read(drive+data,24)==sample and getw(spi_lines)[0]==3174
    isp=table(8)
    assert isp[0]==(3780 if v else 3174)
    assert isp[0]==command[1]
    for start,lines,sig in [(106,3396,33),(308,3174,32),(308,3173,33),(309,3174,33)]:
        other=struct.pack('<5B8xHH7x',129,0,0,12,sig,start,lines)
        u.mem_write(drive+data,other)
        through(0x10139f44,0x1019d870,4,req)
        assert g(7)==drive+data and read(g(7),24)==other
    u.mem_write(drive+data,sample)
    through(0x10139f44,0x1019d870,4,req)
    win=window(v!=0)
    assert win[3]==win[-1]==command[1]
    if v:assert (command[0]+win[1]+285)%12==9
    # Repeat at the mocked bus interface after native expansion to halfwords.
    assert timing.transfer(req,output)==0
    timing_input=5 if v==2 else 4
    checks=[];bus_error=None
    if not capture:
        bus_error=timing.transfer(req,output,True)
        assert bus_error==2
        assert timing.transfer(req,output)==0
        checks=[timing.probe(drive,v,6),timing.probe(drive,v,4,policy=1),
                timing.probe(drive,v,5,kind=5),timing.probe(drive,v,timing_input,error=True)]
    tests=[timing.probe(drive,v,timing_input,tv=tv) for tv in (1152,1344,1536)]
    assert len({a['packets'][-1] for a in tests})==3
    for a in tests:
        assert a['rate']==conf[1]+2
        assert abs(record[3]*a['period_us']-record[2]*1000000)<=record[3]*14
    if capture:
        capture(v,record)
        assert not getw(enabled)[0] and not getw(running)[0] and not getw(clip)[0]
    else:
        stop_ui();assert shut(ui=True)==1
    assert state()==[[0,0]]*4 and not queue
    menu.reset_profile()
    u.ctl_remove_cache(0x1019d868,0x1019d8e2)
    through(0x10139f44,0x1019d870,4,req)
    assert g(7)==drive+data and read(g(7),24)==sample
    print('trace',v,rows,hex(data),hex(lengths),command,isp[0])
    return dict(choice=v,menu=screen,timing=tests,controls=checks,transport=output.hex(),bus_error=bus_error,request=kind,records=rows,serial_offset=hex(data),lengths_offset=hex(lengths),fixture_lines=getw(spi_lines)[0],isp_lines=isp[0],recorder=record,command=command,synthetic_TG=win[-1],coherent=command[1]==isp[0])
if __name__=='__main__':
    app_setup()
    z50=ya_offsets(False);alt=ya_offsets(True)
    z30=[z30_offsets(k) for k in [6,10]]
    print('cmd4 addresses YA off / on / Z30',z50,alt,z30)
    assert z50==alt
    cases=[trace(i) for i in (0,1,2)]
    (d/'drive.json').write_text(json.dumps(dict(module=build['module'],scope='CPU data addresses and synthetic 24-byte input. Simulated SPI bus, conditional line parameter, no device IO.',z50=z50,ya=alt,z30=z30,cases=cases),indent=2))
