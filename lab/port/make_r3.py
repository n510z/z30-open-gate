import sys,os,shutil
from pathlib import Path
from test_loader30 import base,sdk
import build_mod
d=base/'port'
kit=base/'Z30-R3'
nes=Path(sys.argv[1])/'tools/nka/nes'
sys.path.insert(0,str(nes))
import testrom
core=(nes/'nes_core.c').read_text('utf8').replace('#include "nes_core.h"',(nes/'nes_core.h').read_text('utf8'))
import itertools
rom=testrom.build()
packed=bytearray();fnv=2166136261
for val in rom:fnv=((fnv^val)*16777619)&0xffffffff
for val,grp in itertools.groupby(rom):
    n=len(bytes(grp))
    while n:
        cnt=min(n,255)
        packed.extend([cnt,val]);n-=cnt
assert len(packed)==952 and len(rom)==24592
(d/'dendy.c').write_text(core+f'\n#define CART_FNV {fnv}u\n'+(d/'dendy30.inc').read_text('utf8'),'utf8')
if not kit.exists():
    shutil.copytree(base/'Z30-R2',kit,copy_function=lambda f,g:os.link(f,g) if f.endswith('.YF4') else shutil.copyfile(f,g))
mods=kit/'Z30/MODS'
(mods/'TEST.RLE').write_bytes(packed)
for stem in ['dendy','level']:
    if stem=='level' and 'fast' in sys.argv:continue
    patch,blob,report=build_mod.compile_mod([d/(stem+'.c')])
    print(stem,len(blob),flush=True)
    (mods/(stem.upper()+'.PAT')).write_bytes(blob)
(mods/'MODS.LST').write_bytes((base/'Z30-R2/Z30/MODS/MODS.LST').read_bytes().rstrip()+b'\r\nLEVEL.PAT\r\nDENDY.PAT\r\n')
