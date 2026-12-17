"""Run the Z30 resident and actual add-on bytes in the SDK's isolated ARM fixture."""
from pathlib import Path
import sys, hashlib, json, struct, time, os
base=Path(__file__).resolve().parents[1]
sdk=Path(os.environ.get('Z30SDK',r'r5/sdk-7f42b91b'))
sys.path[:0]=[str(sdk/'src'),str(sdk),str(sdk/'tools')]
from tests.test_card_loader import Camera
from tests.test_mod_sdk import ModSdkEndToEndTests,build_mod_fnv
from z30_extensions.features.card import core_api,loader as cl, ready_banner
from z30_extensions import card
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_PC

def cardfiles(path):
    """Walk actual FAT32 chain and long names, no reliance on the writer's JSON."""
    with path.open('rb') as f:
        def grab(off,n):f.seek(off);return f.read(n)
        start=struct.unpack('<I',grab(454,4))[0]*512
        boot=grab(start,512)
        bps,pc,res,nfat=struct.unpack_from('<HBHB',boot,11)
        ss=struct.unpack_from('<I',boot,36)[0]
        size=bps*pc
        first=start+(res+nfat*ss)*bps
        fat=grab(start+res*bps,ss*bps)
        def chain(i):
            seen=set()
            while i<0xffffff8:
                assert 2<=i<len(fat)//4 and i not in seen
                seen.add(i)
                yield grab(first+(i-2)*size,size)
                i=struct.unpack_from('<I',fat,i*4)[0]&0xfffffff
        def walk(c,parent):
            data=b''.join(chain(c));lfn=''
            for i in range(0,len(data),32):
                r=data[i:i+32]
                if not r[0]:return
                if r[11]==15:
                    lfn=(r[1:11]+r[14:26]+r[28:32]).decode('utf-16le')+lfn
                    continue
                if r[0] in (46,229) or r[11]&8:lfn='';continue
                name=lfn.split('\0')[0] if lfn else (r[:8].decode().rstrip()+'.'+r[8:11].decode().rstrip()).rstrip('.')
                lfn=''
                p=parent+name
                k=struct.unpack_from('<H',r,20)[0]*65536+struct.unpack_from('<H',r,26)[0]
                if r[11]&16:yield from walk(k,p+'/')
                else:yield p,b''.join(chain(k))[:struct.unpack_from('<I',r,28)[0]]
        yield from walk(struct.unpack_from('<I',boot,44)[0],'')
def boot(kit,files):
    d=json.loads((kit/'EG209020.json').read_bytes())
    image=(kit/'EG209020.BIN').read_bytes()
    assert hashlib.sha256(image).hexdigest()==d['sha256']
    fn={k:int(v,16) for k,v in d['features']['card_loader']['functions'].items()}
    t=ModSdkEndToEndTests()
    cam=Camera(image,fn,files)
    t._attach_fs_ops(cam)
    for a in (core_api.CACHE_CLEAN, core_api.CACHE_CLEAN_INVALIDATE):t._stub(cam,a,lambda:0)
    print('loader ticks',cl.START,flush=True)
    for i in range(cl.START):
        if not cam.tick():raise RuntimeError('tick failed '+str(i))
    print('loader',hex(cam.cell()),cam.reads,cam.log,flush=True)
    print({k:v[:300] for k,v in cam.files.items() if k.endswith('.LOG')},flush=True)
    assert cam.cell()
    api=t._api_ptr(cam)
    words=struct.unpack('<19I',cam.read_mem(api,76))
    print('Core',hex(api),words[1],words[9],hex(words[10]),flush=True)
    assert words[1]>=6 and words[9]>0
    return t,cam,words
if __name__=='__main__':
    kit=base/'Z30-DEV';files={}
    records={}
    for name,b in cardfiles(base/'z30-final.img'):
        records[name]=hashlib.sha256(b).hexdigest()
        assert records[name]==hashlib.sha256((kit/name).read_bytes()).hexdigest()
        if not name.endswith('.YF4'):files['A:\\'+name.replace('/','\\')]=b
    print('FAT32 verified:',len(records),list(files),flush=True)
    assert len(records)==20
    t,cam,words=boot(kit,files)
    (base/'port/verified-fat.json').write_text(json.dumps(records,indent=2))
