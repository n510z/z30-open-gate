from pathlib import Path
import sys,os,hashlib,subprocess,json
lab=Path(__file__).parent
os.chdir(lab)
sys.path.insert(0,str(lab/'session/tools'))
import display_session as ds
import run
exe=lab/'qemu/z30.exe'
fw=lab/'z30-eg-stock.bin'
def command(binary,*args,**kw):
    a=run.command(exe,*args,**kw)
    return a
ds.command=command
sd=Path(sys.argv[1]) if len(sys.argv)>1 else None
tag=sys.argv[2] if len(sys.argv)>2 else 'baseline'
version=sys.argv[3] if len(sys.argv)>3 else None
if version: fw=lab/version/'EG209020.BIN'
s=ds.Session(tag,firmware_image=fw,host_version=version,sd_image=sd,sd_trace=bool(sd))
try:
 print('initial',s.remote.registers(),flush=True)
 for name,func,args in [('01-menu',0x102355ee,[0xc182e688,1]),('02-enter',0x103ce96e,[0x27e]),('03-back',0x103ce96e,[0x255])]:
    s.input(func,args);s.run_for(4)
    print(s.frame(name),flush=True)
finally:s.close()
