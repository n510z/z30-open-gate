"""Build an SDK mod for the local C1.20 ARM fixture. No stock image edits."""
import os,sys,struct,hashlib,json,shutil
from pathlib import Path
d=Path(__file__).resolve().parent
base=d.parent
sys.path.insert(0,str(base/'port'))
from test_loader30 import sdk
import build_mod
kit=base/'Z30-R4'
old=base/'Z30-R3'
src=(old/'EG209020.BIN').read_bytes()
ya=(base.parent/'test/out-YA/EG1630YA.BIN').read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha(src)=='7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd'
assert sha(ya)=='9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139'
sites={'select_row':0x1013b096,'row_b':0x1013da14,'row_c':0x1013ffe8,'table1':0x100f6650,'table2':0x100f667c,'raw':0x101208b0,'timing':0x100c11ba,
       'frame':0x10146916,'size':0x1020bffc,'encoder':0x102dfbfe,'ring':0x101469ae,'ring2':0x10146100,'pyramid':0x1014522e,
       'resize':0x10143e24,'pyr_frame':0x101455a0,'resize_slot':0x10143f40}
def bytestr(x):return ','.join(hex(c) for c in x)
hdr=[]
for name,a in sites.items():
    n=8+(a&2)
    sig=src[a-0x10020000:a-0x10020000+n]
    hdr.append(f'WL_HOOK(h_{name},0x{a:x}u,{n},{bytestr(sig)});')
for name,off,n in [('t1_30',0x134d14c,376),('t2_30',0x134e0c8,148)]:
    b=ya[off:off+n];assert struct.unpack_from('<H',b,0 if n==376 else 22)[0]==3780
    hdr.append('static const uint8_t '+name+'[] __attribute__((aligned(4)))={'+bytestr(b)+'};')
(d/'local.inc').write_text('\n'.join(hdr)+'\n','ascii')
patch,blob,report=build_mod.compile_mod([d/'og.c'])
print('compiled',len(blob),report.get('hooks'),flush=True)
if not kit.exists():
    kit.mkdir()
    for name in ['EG209020.BIN','EG209020.json']:shutil.copyfile(old/name,kit/name)
    for name in ['Z30','alternate']:
        shutil.copytree(old/name,kit/name,copy_function=lambda f,g:os.link(f,g) if f.endswith('.YF4') else shutil.copyfile(f,g))
mods=kit/'Z30/MODS'
(mods/'OG.PAT').write_bytes(blob)
(mods/'MODS.LST').write_bytes((old/'Z30/MODS/MODS.LST').read_bytes().rstrip()+b'\r\nOG.PAT\r\n')
(d/'build.json').write_text(json.dumps(dict(rom=sha(src),module=sha(blob),sites=report['hooks'],scope='Unicorn evaluation only. No flashable firmware created.'),indent=2))
