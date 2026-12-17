"""Differential, offline AVC geometry probe. Requires Unicorn 2.1.4.
References: WonderLantern/wonder-lantern-z30 tools/inspect_hevc_encoder.py (MIT)
and n510z/z50-qemu-emulator emulator/encoder_geometry_lab.py. No device access."""
from pathlib import Path
import struct,json,hashlib
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_HOOK_CODE,UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_PC,UC_ARM_REG_SP,UC_ARM_REG_LR
root=Path(__file__).resolve().parent
files={'Z30':root/'z30-eg-stock.bin','Z50YA':root.parent/'test/out-YA/EG1630YA.BIN','Z30loader':root/'grid-kit/EG209020.BIN'}
expected=['8a99ced2d8220729ba067587b0624bf30c81757abc5d728768134b1c7fd457fa','9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139','7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd']
base=0x10020000
avc=0x24070000
mem=0x50000000
stack=mem+0x18000
exitpc=mem+0x1f000
def probe(name,image,w,h,f):
    if name=='Z50YA':
        ctor,ser,lev,lookup,alloc=0x102aa8b2,0x102aac10,0x102bf728,0x102bf608,0x1036b60c
    else:
        ctor,ser,lev,lookup,alloc=0x102dfbfe,0x102dff5c,0x102e9de8,0x102e9cc8,0x103967bc
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    src,dst,n,handler=struct.unpack_from('<4I',image,0x14000)
    assert dst==0xc1800000 and handler==base+108
    for addr,size in [(base,len(image)),(dst,n),(mem,0x20000),(avc,8192)]:
        u.mem_map(addr,(size+4095)&~4095)
    u.mem_write(base,image);u.mem_write(dst,image[src-base:src-base+n])
    writes=[];calls=[]
    def fake(uc,pc,size,ctx):
        calls.append(hex(pc));uc.reg_write(UC_ARM_REG_R0,mem)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    for p in [lookup,alloc]:u.hook_add(UC_HOOK_CODE,fake,begin=p,end=p)
    u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,t,a,n,v,c:writes.append((hex(a-avc),n,v)),begin=avc,end=avc+8191)
    def invoke(addr,*args):
        u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,exitpc+1)
        for r,v in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],args):u.reg_write(r,v)
        u.emu_start(addr+1,exitpc,count=150000)
        assert u.reg_read(UC_ARM_REG_PC)==exitpc
        return u.reg_read(UC_ARM_REG_R0)
    u.mem_write(stack,struct.pack('<15I',140625,140625,f,1,20,1,0,0,0,5,1,1,1,1,mem+4096))
    rc=invoke(ctor,15,1,w,h)
    assert rc==0 and int.from_bytes(u.mem_read(mem+4096,4),'little')==mem
    params=u.mem_read(mem,416)
    invoke(ser,mem,0,0,0)
    limit=invoke(lev,params[97],0,0,0)
    return dict(width=w,height=h,synthetic_fps_code=f,profile=params[96],level=params[97],mbps_limit=limit,parameter_sha=hashlib.sha256(params).hexdigest(),writes=writes,stubs=calls)
def compare():
    result={'scope':'config only, RAM-backed register writes, no accelerator, sensor, file or clock test','cases':{}}
    inputs=[(3840,2160,29),(3840,2160,24),(3840,2560,24),(3840,2560,25),(3216,2160,29),(3216,2160,30)]
    for (name,path),digest in zip(files.items(),expected):
        raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==digest
        rows=[probe(name,raw,*x) for x in inputs]
        result['cases'][name]=rows
        print(name,[(r['level'],r['mbps_limit'],len(r['writes'])) for r in rows],flush=True)
    a,b,c=result['cases'].values()
    for i,r in enumerate(a):
        r['same_writes_as_Z50YA']=r['writes']==b[i]['writes']
        r['same_writes_as_Z30loader']=r['writes']==c[i]['writes']
        print(inputs[i],r['same_writes_as_Z50YA'],r['same_writes_as_Z30loader'],[x for x in r['writes'] if x[2] in (r['width'],r['height'],r['width']-1,r['height']-1)])
    (root/'video-comparison.json').write_text(json.dumps(result,indent=1))
if __name__=='__main__':compare()
