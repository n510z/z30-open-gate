"""Differential capture test. Only anonymous Unicorn RAM is accessible."""
from lookup30 import *
class Writer(Native):
    def __init__(self,blob,model30):
        super().__init__(blob,model30)
        self.api.extend([0x101208b0,0x100c11a8] if model30 else [0x101159d8,0x100d97bc])
        self.u.mem_map(0x20060000,0x10000)
        self.trace=[]
        def write(u,access,a,n,v,data):self.trace.append((hex(a),n,v))
        self.u.hook_add(UC_HOOK_MEM_WRITE,write,begin=0x20060000,end=0x2006ffff)
    def arm(self,active,req):
        self.u.mem_write(0xc18fae0c,bytes([req]))
        self.u.mem_write(0xd0395ec0,(b'OGT1' if active else bytes(4))*2)
    def capture(self,window,rows):
        x,y,w,h,other=window
        p=mem+512
        test=struct.pack('<4H8xBBH12xIIH22x',x,y,w,h,2,1,other,71,102,rows)
        self.u.mem_write(p,test)
        self.trace.clear()
        self.invoke(4,0,p,p+16)
        raw=list(self.trace)
        self.trace.clear()
        self.invoke(5,0,p+32)
        assert self.u.mem_read(p,len(test))==test
        return dict(raw=raw,tg=list(self.trace))
def check():
    a=Writer(z50,False);b=Writer(z30,True);c=Writer(ya,False)
    import subprocess,tempfile
    with tempfile.TemporaryDirectory() as d:
        obj=Path(d)/'window.o';binfile=obj.with_suffix('.bin')
        subprocess.run(['arm-none-eabi-gcc','-mcpu=cortex-a7','-mthumb','-ffreestanding','-Os','-c',str(root/'port/window30.c'),'-o',str(obj)],check=True)
        subprocess.run(['arm-none-eabi-objcopy','-O','binary','-j','.text',str(obj),str(binfile)],check=True)
        code=binfile.read_bytes()
    b.u.mem_write(mem+0x8000,code)
    b.api.append(mem+0x8000)
    output=[]
    for active in (0,1):
      for req in (3,5,6,7,11):
        c.arm(active,req)
        for window in ((56,186,5600,3174,186),(56,190,5600,3728,190),(56,186,5600,3174,123),(56,186,5568,3174,186)):
          for rows in (3174,3728):
            orig=a.capture(window,rows)
            assert orig==b.capture(window,rows)
            ref=c.capture(window,rows)
            test=struct.pack('<6H',*window,rows)
            b.u.mem_write(mem,test)
            rc=b.invoke(6,mem,active,req)
            result=struct.unpack('<6H',b.u.mem_read(mem,12))
            assert rc in (0,1,2)
            if not (active and req==5):assert rc==0
            else:assert rc==(1 if window==(56,186,5600,3174,186) and rows==3728 else 2)
            record=dict(active=active,z50_request_label=req,input=[*window,rows],result=result,state=['stock','matched','rejected'][rc],stock=orig,YA=ref)
            if rc==1:
                record['Z30-test']=b.capture(result[:5],result[5])
                assert record['Z30-test']==ref and len(ref['raw'])==6 and len(ref['tg'])==13
                assert ref['raw'][1][2]>>16==ref['tg'][2][2]==3780
            else:
                assert result==(*window,rows)
            output.append(record)
    summary={s:sum(1 for v in output if v['state']==s) for s in ['stock','matched','rejected']}
    print('Stock Z30 vs stock Z50:',len(output),'x 19 writes. Z30 test adapter:',summary)
    assert summary==dict(stock=72,matched=1,rejected=7)
    (root/'port/readout.json').write_text(json.dumps(dict(scope='Synthetic fixtures. No physical timing or camera input. Only matched case forwarded through Z30 writers after conversion.',summary=summary,sha256=sha(code),cases=output),indent=1))
if __name__=='__main__':check()
