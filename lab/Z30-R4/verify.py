"""Local verification, no camera access. Run with Python 3.12."""
import hashlib,json,struct,binascii
from pathlib import Path
r=Path(__file__).resolve().parent
def need(ok,label):
    if not ok:raise SystemExit('FAIL '+str(label))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
files=json.loads((r/'manifest.json').read_bytes())
need(set(files)=={p.relative_to(r).as_posix() for p in r.rglob('*') if p.is_file() and p.name!='manifest.json' and '__pycache__' not in p.parts},'file set')
for name,h in files.items():need(sha(r/name)==h,name)
eg=r/'EG209020.BIN'
need(sha(eg)=='7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd' and not binascii.crc_hqx(eg.read_bytes(),0),'R3 resident')
need(sha(r/'Z30/WL.PATCH')=='ee9b476f6f318852920536084d008aa6be8cc4fc50e4c87a66f0d9f5099d1885','WL.PATCH')
mods=r/'Z30/MODS'
lst=[x.strip() for x in (mods/'MODS.LST').read_text().splitlines() if x.strip() and not x.startswith('#')]
need(lst==['GUIDES.PAT','SNAKE.PAT','LEVEL.PAT','DENDY.PAT','OG.PAT'],'mods')
for i in range(1,18):
    p=r/('Z30/LUT/LUT%02d.YF4'%i if i<17 else 'alternate/replace-slot-16/LUT16.YF4')
    with p.open('rb') as f:
        hdr=f.read(512)
        need(struct.unpack_from('<4sIII',hdr)==(b'ZYF4',1,512,67108864),p)
        need(hashlib.file_digest(f,'sha256').digest()==hdr[16:48],p)
print('PASS R4 integrity only. 5 modules, 16+1 photo LUTs. Hosted Open Gate test. Not for camera installation.')
