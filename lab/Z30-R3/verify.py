"""Audit the development kit, without accessing a camera. Python 3.11+."""
import hashlib,json,struct,binascii
from pathlib import Path
r=Path(__file__).resolve().parent
def need(v,msg):
    if not v:raise SystemExit('FAIL '+str(msg))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest=json.loads((r/'manifest.json').read_bytes())
for key,v in manifest.items():need(sha(r/key)==v,key)
eg=r/'EG209020.BIN'
need(sha(eg)=='7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd','loader')
need(not binascii.crc_hqx(eg.read_bytes(),0),'loader CRC16')
need(sha(r/'Z30/WL.PATCH')=='ee9b476f6f318852920536084d008aa6be8cc4fc50e4c87a66f0d9f5099d1885','card patch')
need(len(list((r/'Z30/LUT').glob('*.YF4')))==16,'active slot count')
for i in range(1,18):
    p=r/('Z30/LUT/LUT%02d.YF4'%i if i<17 else 'alternate/replace-slot-16/LUT16.YF4')
    with p.open('rb') as f:
        h=f.read(512)
        need(struct.unpack_from('<4sIII',h)==(b'ZYF4',1,512,67108864),p)
        need(hashlib.file_digest(f,'sha256').digest()==h[16:48],p)
        print(i,h[48:80].rstrip(b'\0').decode('ascii'))
names=['GUIDES', 'SNAKE', 'LEVEL', 'DENDY']
mods=r/'Z30/MODS'
lst=[x.strip() for x in (mods/'MODS.LST').read_text().splitlines() if x.strip() and not x.startswith('#')]
need(lst==[n+'.PAT' for n in names],'module list')
need(set(manifest)=={p.relative_to(r).as_posix() for p in r.rglob('*') if p.is_file() and p.name!='manifest.json' and '__pycache__' not in p.parts},'unexpected or missing files')
print('PASS R3 files only. Open Gate disabled. No camera test.',names)
