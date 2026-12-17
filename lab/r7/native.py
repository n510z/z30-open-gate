"""Run the Nikon registration, ring and teardown paths on the loaded ARM image."""
from exercise import *
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_INVALID
pool_base=getw(0x100cc774)[0]
def g(i):return cam.r(UC_ARM_REG_R0+i)
def bad(uc,kind,a,n,v,ctx):
    print('MEM',hex(a),hex(cam.r(UC_ARM_REG_PC)),hex(cam.r(UC_ARM_REG_LR)),flush=True)
    return False
u.hook_add(UC_HOOK_MEM_INVALID,bad)
memory=0x52000000
u.mem_map(memory,0x1000000)
def malloc():
    global memory
    p=memory;memory+=(g(0)+63)&~63
    assert memory<0x53000000
    return p
for pc in (0x10199bb0,0x10199baa,0x100cc890,0x100cc878,0x10211f5e):t._stub(cam,pc,lambda:0)
t._stub(cam,0x10211f4c,malloc)
reg={}
def watch(uc,a,n,ctx):reg[g(1)]=getw(g(4),6)
u.hook_add(UC_HOOK_CODE,watch,begin=0x100cc3ac,end=0x100cc3ac)
def register(mode=5):
    p=M+0xe000
    put(p,mode,0,0);reg.clear()
    through(0x10140f3e,0x10140fba,p)
    print('mode field',hex(getw(0x101410b0)[0]),getw(0xc2664874,3),getw(p,3), 'R7',hex(g(5)), 'reg',len(reg), flush=True)
    assert getw(0xc2664874)[0]==mode
    print('mode',mode,'registered',len(reg),'pool_base',hex(pool_base),flush=True)
    for i in (17,27,29,44,45):
        if i in reg:
            item=reg[i];a=pool_base+i*0x2f70
            print(i,[hex(k) for k in item],list(map(hex,getw(a,3))),flush=True)
            assert getw(a,3)==(item[4],item[1],item[2])
            assert getw(0xc2664734+i*4)[0]==item[4]
def cfg(code,q=0,res=0):
    req=M+0xf000;out=req+256
    u.mem_write(req,bytes(512));u.mem_write(req+0x6e,bytes([res,code,q]))
    call(0x102ac590,req,out)
    assert read(req+0x6e,3)==bytes([res,code,q])
    return list(struct.unpack('<BBHH2xIIB',read(out,17)))
def metadata(code=2):
    req=M+0xf000;out=req+256
    u.mem_write(req,bytes(512));u.mem_write(req+5,bytes([code]))
    for addr in (0x102cdea8,0x102cded0,0x102cdfe0,0x102ce026):assert call(addr,req,out)==1
    return [*struct.unpack('<HH',read(out+0xa0,4)),*struct.unpack('<6H',read(out+0xb2,12))]
def region(offset):
    handle=getw(0xc266488c+offset)[0];assert handle
    ptr=call(0x100cc818,handle);assert ptr
    return list(getw(ptr,4))
def allocate():
    p=M+0x10000;u.mem_write(p,bytes(0x3000));u.mem_write(p+0x4d5,b'\x02')
    # Original call site supplies 2 IMP frames and invokes the 60-frame constructor if empty.
    u.reg_write(UC_ARM_REG_R4,M+0x14000);put(M+0x14144,p)
    through(0x1009b100,0x1009b14e)
    return region(0x28),region(0x44)
def release():
    assert call(0x101469e8)==1
    assert call(0x10145bae)==1
    assert getw(0xc26648d0)[0]==getw(0xc26648b4)[0]==0
if __name__=='__main__':
    register()
    for v in (0,1,2):
        print('menu',select(v),call(setfn,2,0,ctx),flush=True)
        print('cfg',cfg(2 if v==2 else 3),'row',row(6),'enabled',getw(enabled),flush=True)
        print('metadata',metadata(),flush=True)
        print('memory',allocate(),'live',getw(running),flush=True)
        release()
        print('stopped',getw(running),flush=True)
