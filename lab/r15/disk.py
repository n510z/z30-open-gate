"""Check a temporary, local 1.25 GiB image. No physical SD access."""
from pathlib import Path
import sys,os,tempfile,shutil,subprocess
d=Path(__file__).resolve().parent
lab=d.parent
sys.path.insert(0,str(lab))
import sd30
kit=lab/'Z30-R15'
if shutil.disk_usage(d).free<1750000000:raise RuntimeError('Need 1.75GB free before temporary FAT32 verification')
with tempfile.TemporaryDirectory(prefix='fat-test-',dir=d) as td:
    temp=Path(td)
    stage=temp/'root'
    for f in (kit/'Z30').rglob('*'):
        if not f.is_file():continue
        target=stage/f.relative_to(kit)
        target.parent.mkdir(exist_ok=True,parents=True)
        os.link(f,target)
    sd30.lab=temp
    old=sd30.create_sd.create
    sd30.create_sd.create=lambda out:old(out,size_mib=1280,cluster_kib=8)
    path=temp/'r15.img'
    sd30.make(path,stage)
    for script in ('validate.py','compat.py'):
        subprocess.run([sys.executable,'-B',str(d/script),'disk'],check=True,env=dict(os.environ,R15_DISK=str(path)))
