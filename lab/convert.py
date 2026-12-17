"""Convert Z50 YA Z3D1 + D4P1 pairs to Z30 Photo LUT. PC only."""
import hashlib, struct, binascii, json
from pathlib import Path
import numpy as np
import sdk_lut as sdk
root=Path(__file__).parent
mods=root/'trial/MODS'
def sha(b):return hashlib.sha256(b).hexdigest()
def tables(num,title):
    p=mods/'LUTS'/f'ZC{num:02}.Z3D'
    z=p.read_bytes();d=p.with_suffix('.D4P').read_bytes()
    for b in [z,d]:assert struct.pack('<I',binascii.crc32(b[:-4]))==b[-4:]
    assert z[:4]==b'Z3D1' and d[:4]==b'D4P1' and d[4:8]==z[-4:] and len(d)==816
    assert struct.unpack_from('<7i',z,4)==(33,0,0,0,65535,65535,65535)
    grid=sdk.resample_to_65_u16(33,np.frombuffer(z[32:-4],'<i4').reshape(-1,3)/65535.)
    a=np.frombuffer(d,'<i2',401,8).astype(int)
    curves=a[9:204].reshape(3,65)
    assert np.all(np.diff(curves,axis=1)>=0) and curves.min()>=0 and curves.max()<=4096
    hue=a[204:396].reshape(6,32)
    assert np.array_equal(hue[0],hue[3]) and np.array_equal(hue[1],-hue[2])
    sectors=hue[[0,1,4,5]].T
    bounded=np.clip(sectors,[64,-256,-192,-192],[512,256,192,192])
    hs=sdk.pack_hs01_block(dict(flags=1,sectors=bounded.tolist()))
    mp=dict(flags=1,cmat=a[:9].tolist(),y2c=a[396:401].tolist())
    for key,curve in zip(['tone_r','tone_g','tone_b'],curves):mp[key]=curve[::4].tolist()
    mp01=sdk.pack_mipu_block(mp)
    payload=sdk.generate_yf4_payload(grid)
    assert len(payload)==67108864
    head=bytearray(512)
    struct.pack_into('<4I',head,0,sdk.YF4_MAGIC,1,512,len(payload))
    head[16:48]=hashlib.sha256(payload).digest()
    head[48:80]=title.encode('ascii')[:32].ljust(32,b'\0')
    head[96:240]=mp01;head[240:504]=hs
    slot=num if num<=16 else 16
    name=f'LUT{slot:02}.YF4'
    sub='Z30/LUT' if num<=16 else 'alternate/replace-slot-16'
    path=root/'preview'/sub/name
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('wb') as f:f.write(head);f.write(payload)
    saved=path.read_bytes()
    assert len(saved)==67109376 and hashlib.sha256(saved[512:]).digest()==saved[16:48]
    # Separate YF4 RGB65 format for newer readers. Never mix the two versions.
    direct=bytearray(1024);direct[:512]=head
    direct[12:16]=bytes(4)
    direct[96:240]=sdk.pack_mipu_block(dict(mp,flags=13))
    direct[512:912]=struct.pack('<4sI195HH',b'RG01',1,*np.rint(curves.ravel()*4095/4096).astype(int),0)
    direct[16:48]=hashlib.sha256(direct[96:504]+direct[512:912]).digest()
    dest=root/'rgb65-lab'/sub/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(direct)
    return dict(number=num,slot=slot,title=title,path=str(path.relative_to(root)),sha256=sha(saved),rgb65_sha256=sha(direct),clamped_hs=int(np.count_nonzero(bounded!=sectors)),input_sha256=sha(z))
if __name__=='__main__':
    lut=[]
    for f in sorted((mods/'MENU').glob('*.Z50')):
        for line in f.read_text(encoding='ascii').splitlines():
            if line.startswith('cube|ZC'):
                _,src,label=line.split('|')
                assert src==f'ZC{len(lut)+1:02}.Z3D'
                lut.append(label)
    assert len(lut)==17
    records=[]
    for n,title in enumerate(lut,1):
        records.append(tables(n,title))
        print(n,title,records[-1]['clamped_hs'],flush=True)
        (root/'looks.json').write_text(json.dumps(records,indent=2))
    print('YF4 PASS 17 profiles, 16 active slots')
