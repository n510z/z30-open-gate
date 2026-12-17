"""Trace SDK registration during a real resident load. Only file and OS interfaces are simulated."""
import sys,struct,json,hashlib
from pathlib import Path
from test_loader30 import *
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R2
from PIL import Image,ImageDraw
hooks=[];pages=[];draws=[];paths=[];ticks=[]
class Recorder(Camera):
    def open(self):
        p=self._path(self.r(UC_ARM_REG_R0));paths.append(p)
        if p.endswith('.PAT') and not hooks:
            api=ModSdkEndToEndTests._api_ptr(self)
            print('load',p,hex(api),flush=True)
            if api:
                words=struct.unpack('<19I',self.read_mem(api,76))
                def page(u,a,s,x):pages.append(self.r(UC_ARM_REG_R0))
                def draw(u,a,s,x):draws.append((self.r(UC_ARM_REG_R1),self.r(UC_ARM_REG_R2)))
                def tick(u,a,s,x):ticks.append((self.r(UC_ARM_REG_R1),self.r(UC_ARM_REG_R2)))
                for target,fn in [(words[18],page),(words[7],draw),(words[6],tick)]:
                    addr=target&~1;hooks.append(self.uc.hook_add(UC_HOOK_CODE,fn,begin=addr,end=addr))
        return super().open()
def run(kit,files,out):
    out.mkdir(exist_ok=True,parents=True)
    import test_loader30
    test_loader30.Camera=Recorder
    t,cam,words=boot(kit,files)
    print('registration',list(map(hex,pages)),draws,paths[-10:],flush=True)
    assert pages and draws
    rects=[];traces=[]
    t._stub(cam,ready_banner.RECT,lambda:rects.append(struct.unpack('<4iI2i',cam.read_mem(cam.r(UC_ARM_REG_R0),28))) or 0)
    for addr,v in [(ready_banner.TARGET,2),(ready_banner.VIEW_KIND,0),(ready_banner.UI_SERVICE_PHASE,1)]:cam.uc.mem_write(addr,bytes([v]))
    for addr in ready_banner.OVERLAY_BUSY:cam.uc.mem_write(addr,bytes(4))
    def call(fn,*args):
        value=t._call(cam,fn,*args,count=12000000)
        assert cam.r(UC_ARM_REG_PC)==0x10020000
        return value
    def frame(draw,name):
        rects.clear()
        call(*draw)
        image=Image.new('RGB',(720,480),(25,36,51));pen=ImageDraw.Draw(image)
        for x,y,w,h,c,q,r in rects:
            assert x>=0 and y>=0 and x+w<=720 and y+h<=480 and w>0 and h>0
            pen.rectangle((x,480-y-h,x+w-1,479-y),fill=tuple(c.to_bytes(4,'big')[:3]))
        if rects:image.save(out/(name+'.png'))
        traces.append(dict(frame=name,rectangles=len(rects),sha256=hashlib.sha256(image.tobytes()).hexdigest()))
        return len(rects)
    for idx,page in enumerate(pages):
        sz,title,count,items,get,setfn,ctx=struct.unpack('<7I',cam.read_mem(page,28))
        names=[]
        for j in range(count):
            kind,n,i,label,opts=struct.unpack('<BBHII',cam.read_mem(items+12*j,12))
            names.append(cam.read_mem(label,26).split(b'\0')[0].decode('ascii'))
        print(idx,names)
        if names[0]=='Guide':
            draw=draws[idx]
            assert frame(draw,'off')==0
            for i,key in enumerate(['thirds','gold','safe','grid01','triangle','diag','spiral','spiral-x','spiral-y','spiral-xy']):
                assert call(setfn,1,min(i+1,7),ctx)==1 and call(setfn,2,max(i-6,0),ctx)==1
                assert call(get,1,ctx)==min(i+1,7)
                assert frame(draw,key)>0
            assert call(setfn,4,0,ctx)==1
            for j,label in [(1,'rgb'),(2,'grey')]:
                assert call(setfn,3,j,ctx)==1
                assert frame(draw,label)==(48 if j==1 else 16)
            assert call(setfn,4,0,ctx)==1 and frame(draw,'reset')==0
        elif names[0]=='LEVEL':
            draw=draws[idx]
            assert frame(draw,'level-off')==0
            for v,name in [(1,'level-full'),(2,'level-inset')]:
                assert call(setfn,1,v,ctx)==1 and frame(draw,name)==60
                for k,(x,y,w,h,c,q,r) in enumerate(rects):
                    j,i=divmod(k,15)
                    lum=i*255//14
                    assert list(c.to_bytes(4,'big'))==[lum if j in (0,a) else 0 for a in (1,2,3)]+[255]
                    assert 2*x==720-15*w+2*i*w and 2*(480-y-h)==480-4*h+2*j*h
            assert call(setfn,1,0,ctx)==1 and frame(draw,'level-exit')==0
        elif names[0]=='Dendy test':
            from nes_probe import check
            check(t,cam,draws[idx],ticks,call,frame,ctx,setfn,out,traces)
        elif names[0]=='Snake':
            draw=draws[idx]
            assert frame(draw,'snake-off')==0 and call(setfn,1,2,ctx)==1
            assert call(get,1,ctx)==2 and call(setfn,1,3,ctx)==0
            def play(ms,keys,name,head,border=0x30c4bbff):
                cam.uc.mem_write(0xc18eb098,struct.pack('<I',1000+ms))
                for k,addr in enumerate((0xc200a7a4,0xc200a7cc)):
                    cam.uc.mem_write(addr,struct.pack('<H',0x4000 if keys&(1<<k) else 0))
                assert frame(draw,'snake-'+name)>=6
                pos=[(x,y) for x,y,w,h,c,q,r in rects if c==0xeaffffff]
                assert pos==[(145+12*head[0],97+12*head[1])] and rects[0][4]==border,(name,pos,rects[:6])
            play(0,0,'start',(18,12))
            play(99,0,'go',(18,12))
            play(198,0,'move',(19,12))
            play(297,1,'fn1',(19,12))
            play(396,1,'left',(19,11))
            play(495,0,'release',(19,11))
            play(594,2,'right',(20,11))
            play(693,0,'coast',(20,11))
            play(792,3,'pause',(20,11),0xffc34aff)
            play(891,0,'paused',(20,11),0xffc34aff)
            play(990,3,'resume',(21,11))
            assert call(setfn,2,0,ctx)==1
            play(1089,0,'restart',(18,12))
            cam.uc.mem_write(ready_banner.VIEW_KIND,b'\x01')
            assert frame(draw,'snake-hidden')==0
            cam.uc.mem_write(ready_banner.VIEW_KIND,b'\x00')
            assert call(setfn,3,0,ctx)==1 and frame(draw,'snake-stopped')==0
    result=dict(status=cam.files['A:\\Z30\\WL.LOG'].decode('ascii'),mods=words[9],api=words[1],opened=paths,frames=traces,scope='Unicorn, real Z30 resident, test file services, simulated photo live view and rectangle sink')
    (out/'report.json').write_text(json.dumps(result,indent=2))
    print('PASS',len(traces),'frames')
if __name__=='__main__':
    files={}
    for name,b in cardfiles(base/'z30-final.img'):
        if not name.endswith('.YF4'):files['A:\\'+name.replace('/','\\')]=b
    run(base/'Z30-DEV',files,base/'port/arm')

