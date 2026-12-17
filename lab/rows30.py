"""Differential S22/YA record selection, no camera. Requires lookup30.py."""
from lookup30 import *
import subprocess,tempfile
class Selector(Native):
    def __init__(self,blob,model30):
        super().__init__(blob,model30)
        self.api.extend([0x1013af94 if model30 else 0x1011b8e6,mem+0x8000])
        self.table=blob.index(bytes(range(24))*3)
        assert blob.count(bytes(range(24))*3)==1
        self.data=blob
    def row(self,n,x,y):
        request=bytearray(256);request[0]=n;request[0x25]=x;request[0x8c]=y
        self.u.mem_write(mem,bytes(request))
        result=self.invoke(4,mem,0)
        assert self.u.mem_read(mem,len(request))==request
        if result==65535:return result
        assert 0<=result<24
        return self.data[self.table+24+result]
def compare_rows():
    a=Selector(z50,False);y=Selector(ya,False)
    b=Selector((root/'Z30-R3/EG209020.BIN').read_bytes(),True)
    assert sha(b.data)==expected[2]
    with tempfile.TemporaryDirectory() as d:
        obj=Path(d)/'row.o';out=obj.with_suffix('.bin')
        subprocess.run(['arm-none-eabi-gcc','-mcpu=cortex-a7','-mthumb','-ffreestanding','-Os','-c',str(root/'port/row30.c'),'-o',str(obj)],check=True)
        subprocess.run(['arm-none-eabi-objcopy','-O','binary','-j','.text',str(obj),str(out)],check=True)
        b.u.mem_write(mem+0x8000,out.read_bytes())
    results=[];movie=0;changed=0
    for active in (0,1,0):
        y.u.mem_write(0xd0395ec0,(b'OGT1' if active else bytes(4))*2)
        for x in range(4):
            for r in (0,1):
                for n in range(13):
                    original=b.row(n,x,r)
                    candidate=b.row(10,x,r) if n==6 else 65535
                    selected=b.invoke(5,n,active,original,candidate)
                    row=dict(OGT1=active,z30_type=n,byte25=x,word8c=r,stock=original,selected=selected)
                    if n==6:
                        movie+=1
                        assert a.row(5,x,r)==original
                        assert y.row(5,x,r)==selected
                        assert selected==(21 if active else 13)-r
                        row['YA']=selected
                        assert b.invoke(5,n,1,original,0xffff)==0xffff
                        assert b.invoke(5,n,1,original,20+r)==0xffff
                    else:assert original==selected
                    changed+=int(original!=selected)
                    results.append(row)
    assert changed==8 and movie==24
    print(len(results),'cases',movie,'movie',changed,'routed to 20/21; others unchanged')
    (root/'port/rows.json').write_text(json.dumps(dict(scope='Native type-to-record selectors, stock Z30 and stock Z50 vs YA. Z30 route is a stand-alone ARM test function. No TG/SPI writes or assumption about Z30 per-body record contents.',Z30table=hex(base+b.table),Z50table=hex(base+a.table),cases=results),indent=1))
if __name__=='__main__':compare_rows()
