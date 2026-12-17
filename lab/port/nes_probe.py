from test_loader30 import *
from tests.test_mod_sdk import _Z30_NATIVES
from unicorn.arm_const import UC_ARM_REG_R2,UC_ARM_REG_R3
from PIL import Image
import re
nes=Path('../../z50-apps-menu/tools/nka/nes')
sys.path.insert(0,str(nes))
import testrom
def check(t,cam,draw,ticks,call,frame,ctx,setfn,out,traces):
    print('tick registrations',ticks,flush=True)
    assert len(ticks)==1
    pool=0x8a700000;wrapper=0xc5400000
    cam.uc.mem_map(pool,0x100000)
    released=[];images=[]
    def alloc():
        size=cam.r(UC_ARM_REG_R2);print("alloc",size)
        assert size<0x100000
        cam.uc.mem_write(wrapper,struct.pack('<4I',0,wrapper+8,pool,size))
        return wrapper
    def vg():
        desc=cam.read_mem(cam.r(UC_ARM_REG_R0),0x5c)
        ptr=struct.unpack_from('<I',desc,8)[0]
        assert pool<=ptr<=pool+0x100000-256*240*4 and ptr%256==0
        assert struct.unpack_from('<6h',desc,20)==(256,240,232,120,488,360)
        pixels=bytes(cam.read_mem(ptr,256*240*4))
        assert set(pixels[0::4])=={255}
        images.append(Image.frombytes('RGBA',(256,240),pixels,'raw','ABGR').convert('RGB'))
        return 0
    for k,fn in [('image_pool_alloc',alloc),('image_pool_inactive',lambda:0 if cam.r(UC_ARM_REG_R0)==3 else 1),
                 ('image_pool_avail',lambda:1),('image_pool_free',lambda:released.append(True) or 0),('vg_image',vg)]:
        t._stub(cam,_Z30_NATIVES[k],fn)
    table=(nes/'nes_core.c').read_text('utf8').split('NES_RGB[64][3] = {')[1].split('};')[0]
    rgb=[bytes(map(int,p)) for p in re.findall(r'\{(\d+),(\d+),(\d+)\}',table)]
    assert len(rgb)==64
    assert frame(draw,'nes-off')==0
    assert call(setfn,1,1,ctx)==1
    def steps(count,key=0):
        for k,addr in enumerate((0xc200a7a4,0xc200a7cc)):
            cam.uc.mem_write(addr,struct.pack('<H',0x4000 if key&(1<<k) else 0))
        for _ in range(count):call(*ticks[0])
    def compare(name,scroll,y):
        images.clear();call(*draw)
        assert len(images)==1,name
        img=images[0]
        img.save(out/(name+'.png'))
        pixels=img.tobytes()
        expected=b''.join(rgb[i] for row in testrom.expected(scroll,y) for i in row)
        diff=sum(x!=y for x,y in zip(pixels,expected))
        print(name,'mismatched channels',diff,flush=True)
        assert len(pixels)==len(expected) and not diff
        traces.append(dict(frame=name,sha256=hashlib.sha256(pixels).hexdigest(),compared_pixels=61440,mismatches=0))
    key='A:\\Z30\\MODS\\TEST.RLE'
    saved=cam.files[key]
    assert len(saved)==952
    for tag,invalid in [('short',saved[:-2]),('zero',bytes(1)+saved[1:]),('corrupt',saved[:-1]+bytes([saved[-1]^1]))]:
        cam.files[key]=invalid
        steps(1);assert frame(draw,'nes-'+tag)==1 and not images and released
        released.clear()
        assert call(setfn,2,0,ctx)==1
    cam.files[key]=saved
    steps(12);compare('nes-still',0,99)
    steps(4,2);steps(3);compare('nes-right',4,99)
    steps(2,1);steps(3);compare('nes-left',2,99)
    assert call(setfn,1,2,ctx)==1
    steps(5,1);steps(3);compare('nes-A',2,94)
    assert call(setfn,3,0,ctx)==1
    steps(1);assert released
    images.clear();call(*draw);assert not images
    key='A:\\Z30\\MODS\\TEST.RLE'
    saved=cam.files.pop(key)
    assert call(setfn,1,1,ctx)==1
    steps(1);assert frame(draw,'nes-missing')==1 and not images
    cam.files[key]=saved
    assert call(setfn,2,0,ctx)==1
    steps(12);compare('nes-reset',0,99)
    assert call(setfn,3,0,ctx)==1
    steps(1)

