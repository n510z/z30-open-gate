"""Passive C1.20 resize DMA observation in the ARM fixture."""
from fixture import *
banks=0xc1dbe810
handle=0xc266488c
enable=0x2006952c
fifo=0xc2663794
regions=[0x82600000+i*0x11a8000 for i in range(4)]
def counts():
    return [getw(fifo+32+32*i)[0] for i in range(6)]
def idle_dma():
    assert not getw(handle)[0] and not getw(enable)[0]&3
    assert counts()==[0]*6 and not getw(banks+0x2f6c)[0]
    assert call(0x100cc6f6,17)==1
def start_trace():
    idle_dma()
    log.clear()
def snapshot_dma(v):
    height=2688 if v==1 else 2268
    assert getw(handle)[0]==0x110000 and getw(banks+0x2f6c)[0]==1
    assert counts()==[4,0,7,0,8,8] and getw(enable)[0]&3==3
    for channel in range(2):
        assert getw(0x20069504+channel*20,2)==(4000<<16,height<<16)
        assert getw(0x20069808+channel*512)[0]==6000
        assert list(getw(0x20069850+channel*512,4))==regions
    assert all(p+height*6000<=end for p,end in zip(regions,regions[1:]+[0x86ca0000]))
    return dict(queue=counts(),width=4000,height=height,pitch=6000,regions=regions,span=0x11a8000,
        last=[p+height*6000-1 for p in regions])
log=[]
def note(a):
    if a==0x100f4fa8 and g(0)!=fifo:return
    if a==0x100b0368 and g(0)!=0x300:return
    if a==0x100cb512 and g(0)!=0x180:return
    log.append([hex(a),hex(cam.r(UC_ARM_REG_LR)),getw(enable)[0]&3,getw(handle)[0],counts()])
for fn in [0x10143f6e,0x100f3cd8,0x100b4332,0x100b42ca,0x10074c8a,0x100b0368,
           0x100cb754,0x100cb7f8,0x100cb802,0x100cb512,0x100f4fa8,0x1014405a]:
    assert fn not in cam.services
    hook(fn,lambda a=fn:note(a))
def finish_dma():
    idle_dma()
    assert [a[0] for a in log]==['0x10143f6e','0x100f3cd8','0x100b4332','0x100cb7f8','0x100b42ca',
        '0x100cb802','0x10074c8a','0x100b0368','0x100cb754','0x100cb7f8','0x100cb802','0x100cb512',
        '0x100f4fa8','0x1014405a'],log
    assert log[-2][2:]==[0,0x110000,[4,0,7,0,8,8]] and log[-1][2:]==[0,0x110000,[0]*6]
    assert log[-1][1]=='0x100b3669'
    return log.copy()
