from exercise import *
def extra():
    p=M+0xa000;z=M+0x9000
    out={}
    u.mem_write(p,bytes(0x3000))
    u.mem_write(p,b'\x06')
    out['row_b']=through(0x1013da0e,0x1013da26,p)
    u.mem_write(p,b'\x05\0\0\0\0\x02')
    out['row_c']=through(0x1013ffb0,0x1013fffa,p,z)
    u.mem_write(p,b'\1'+bytes(32));u.mem_write(p+0x4d5,b'\x02\x02')
    call(0x10143cd2,z,p)
    out['resize']=list(struct.unpack('<5H',read(z+2,10)))
    through(0x10143f38,0x10143f48,z,p)
    out['resize_slot']=cam.r(UC_ARM_REG_R6)
    out['pyramid']=[]
    for i in range(5):
        u.mem_write(p+0x4d4,bytes([i]))
        call(0x101451ca,z,p)
        a=struct.unpack('<2H',read(z+2,4))
        put(z+4,z+256);put(z+256,0x81000000)
        through(0x101454dc,0x101455b0,z,p)
        b=struct.unpack('<2H',read(z+30,4))
        c=struct.unpack('<2H',read(z+50,4))
        out['pyramid'].append([*a,*b,*c])
    out['rings']=[]
    for j in (0,1):
        u.mem_write(p,b'\x02')
        u.mem_write(p+0x555,b'\x01')
        put(z,0,0,0x1000)
        for reg,val in [(UC_ARM_REG_R4,44),(UC_ARM_REG_R5,p),(UC_ARM_REG_R6,3),(UC_ARM_REG_R7,p)]:u.reg_write(reg,val)
        through(0x101460d8 if j else 0x1014699c,0x10146108 if j else 0x101469c0,z)
        out['rings'].append(list(getw(STACK-1024+4,3)))
    out['crop']=list(getw(0xc18dcf40,8))
    return out
if __name__=='__main__':
    for v in (0,1,2,0):
        p=select(v)
        assert call(start,p[3],p[4],p[7],(6000*p[9]+511)&~511)
        assert call(setfn,2,0,ctx)
        print('rows',row(6))
        print('extra',extra(),hex(call(stop)),flush=True)
