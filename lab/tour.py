"""Observe stock menu interaction in the QEMU hosts, not the real camera."""
from pathlib import Path
import sys,os
lab=Path(__file__).parent
os.chdir(lab)
sys.path.insert(0,str(lab/'session/tools'))
import display_session as ds
import run
ds.command=lambda binary,*a,**k:run.command(lab/'qemu/z30.exe',*a,**k)
version=sys.argv[1]
sd=lab/sys.argv[2]
fw=lab/version/'EG209020.BIN'
events=dict(up=0x253,down=0x254,left=0x257,right=0x258,ok=0x27e,back=0x255)
s=ds.Session(sys.argv[3],firmware_image=fw,host_version=version,sd_image=sd,sd_trace=True)
try:
    s.input(0x102355ee,[0xc182e688,1]);s.run_for(4);print(s.frame('00-menu'),flush=True)
    for i,k in enumerate(sys.argv[4:],1):
        s.input(0x103ce96e,[events[k]]);s.run_for(2);print(s.frame('%02d-%s'%(i,k)),flush=True)
finally:s.close()
