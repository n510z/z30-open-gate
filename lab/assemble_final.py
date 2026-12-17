from pathlib import Path
import os,sys,hashlib,json,shutil,struct,time,subprocess,binascii
import sd30
root=Path(__file__).resolve().parent
os.chdir(root)
def sha(b):return hashlib.sha256(b).hexdigest()
def link(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists():
        try:os.link(src,dst)
        except OSError:shutil.copyfile(src,dst)
    assert src.stat().st_size==dst.stat().st_size
def check():
    profiles=json.loads(Path('looks.json').read_text())
    assert len(profiles)==17
    result=Path('Z30-DEV')
    meta=json.loads((result/'EG209020.json').read_bytes())
    eg=(result/'EG209020.BIN').read_bytes()
    assert sha(eg)==meta['sha256']==sha(Path('preview/EG209020.BIN').read_bytes())
    assert not binascii.crc_hqx(eg,0)
    assert 'photo-lut' in meta['card_patch']['presets']
    assert meta['card_patch']['core_api']['flags'] & 900 ==900
    assert (result/'Z30/MODS/GUIDES.PAT').stat().st_size>0
    for n,p in enumerate(profiles,1):
        f=Path(p['path'])
        b=f.read_bytes()
        assert p['number']==n and sha(b)==p['sha256']
        assert struct.unpack_from('<4sIII',b)==(b'ZYF4',1,512,67108864)
        assert hashlib.sha256(b[512:]).digest()==b[16:48] and b[48:80].rstrip(b'\0').decode()==p['title']
        assert b[96:100]==b'MP01' and b[240:244]==b'HS01'
        rel=f.relative_to('preview')
        direct=(Path('rgb65-lab')/rel).read_bytes()
        assert len(direct)==1024 and direct[512:516]==b'RG01' and sha(direct)==p['rgb65_sha256']
        assert hashlib.sha256(direct[96:504]+direct[512:912]).digest()==direct[16:48]
        link(f,result/rel)
    print('PASS 17 tables and 17 separate RGB65 profiles, module and EG verified',flush=True)
    for f in (result/'Z30').rglob('*'):
        if f.is_file():link(f,Path('sd-final')/f.relative_to(result))
    sd30.create_sd.TOTAL=2048*2048
    old=sd30.create_sd.create
    sd30.create_sd.create=lambda out:old(out,size_mib=2048,cluster_kib=8)
    if not Path('z30-final.img').exists():sd30.make(root/'z30-final.img',Path('sd-final'))
    info=json.loads(Path('z30-final.json').read_text())
    print('Files on virtual card:',len(info['records']),flush=True)
    assert len(info['records'])==20
    subprocess.run([sys.executable,'-u','-B','run30.py','z30-final.img','final-dev','preview'],check=True)
if __name__=='__main__':check()

