import os,sd30
from pathlib import Path
base=Path(__file__).resolve().parent
kit=base/'Z30-R3'
stage=base/'r3-final-sd'
for f in (kit/'Z30').rglob('*'):
    if f.is_file():
        target=stage/f.relative_to(kit)
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():os.link(f,target)
        assert os.path.samefile(f,target)
sd30.create_sd.TOTAL=2048*2048
old=sd30.create_sd.create
sd30.create_sd.create=lambda out:old(out,size_mib=2048,cluster_kib=8)
if not (base/'r3-final.img').exists():sd30.make(base/'r3-final.img',stage)


