"""Execute T1/T2 lookup, RAW and LV helpers in isolated RAM for Nikon Z50 and Z30.
All table copies are private to Unicorn. No flash, stock image or sensor writes."""
from video_probe import *
import sys
z50=Path(sys.argv[1]).read_bytes()
z30=(root/'Z30-R2/EG209020.BIN').read_bytes()
ya=files['Z50YA'].read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha(z50)=='57e834fac8f921c18c99abe0b1469edbaca71cb1957794bb9f138bd223d30fc1'
assert sha(z30)==expected[2] and sha(ya)==expected[1]
class Native:
    def __init__(self,blob,model30):
        self.api=([0x100f6630,0x100f665a,0x10132128,0x1020c010] if model30 else
                  [0x10100efa,0x10100f24,0x1017fc28,0x101e612c])
        u=self.u=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
        src,dest,n,_=struct.unpack_from('<4I',blob,0x14000)
        for addr,length in [(base,len(blob)),(dest,n),(mem,0x20000),(0xd038c000,0xc000)]:
            u.mem_map(addr,(length+4095)&~4095)
        u.mem_write(base,blob)
        u.mem_write(dest,blob[src-base:src-base+n])
    def invoke(self,idx,*args):
        u=self.u
        u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,exitpc|1)
        for reg,v in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],(*args,0,0,0,0)):
            u.reg_write(reg,v)
        u.emu_start(self.api[idx]|1,exitpc,count=30000)
        assert u.reg_read(UC_ARM_REG_PC)==exitpc
        return u.reg_read(UC_ARM_REG_R0)
    def record(self,idx,k):
        p=self.invoke(idx,k,0)
        assert p
        return p,bytes(self.u.mem_read(p,[376,148][idx]))
    def raw(self,k):
        self.u.mem_write(mem,bytes([k])+bytes(63))
        self.invoke(2,mem,mem+16,mem+20)
        return struct.unpack('<2H',self.u.mem_read(mem+16,4))
    def lv(self):
        return struct.unpack('<2H',self.u.mem_read(self.invoke(3,2),4))
    def pair(self,k):
        a,x=self.record(0,k);b,y=self.record(1,k)
        return dict(raw=self.raw(k),lv=self.lv(),addr=[hex(a),hex(b)],input_rows=[struct.unpack_from('<H',x)[0],struct.unpack_from('<H',y,22)[0]],output=[struct.unpack_from('<H',y,i)[0] for i in (26,108)],hashes=[sha(x),sha(y)])
def run():
    a=Native(z50,False);b=Native(z30,True);c=Native(ya,False)
    report={'scope':'Only native ISP lookup and RAW/LV size helpers. No readout, no hardware, no recording. PRM1 initially unset.'}
    def snapshot(name,obj):
        data=report[name]={k:obj.pair(k) for k in (4,8)}
        print(name,[(v['input_rows'],v['raw'],v['output'],v['addr']) for v in data.values()])
        return data
    orig=snapshot('Z50',a);stock=snapshot('Z30-R2',b);off=snapshot('YA-off',c)
    for k in (4,8):
        for v in (stock,off):assert v[k]['hashes']==orig[k]['hashes']
    c.u.mem_write(0xd0395ec4,b'OGT1')
    on=snapshot('YA-OGT1',c)
    saved={}
    for k in (4,8):
        for i in range(2):
            p,x=b.record(i,k)
            q,y=c.record(i,k)
            assert x==a.record(i,k)[1]
            saved[p]=x
            b.u.mem_write(p,y)
    new=snapshot('Z30-OGT1-tables',b)
    for k in (4,8):
        assert new[k]['hashes']==on[k]['hashes']
    for p,x in saved.items():b.u.mem_write(p,x)
    assert snapshot('Z30-off-again',b)==stock
    (root/'port/lookups.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':run()
