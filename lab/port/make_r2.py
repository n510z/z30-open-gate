import sys,os,shutil,hashlib
from pathlib import Path
from test_loader30 import base,sdk
import build_mod
d=base/'port'
kit=base/'Z30-R2'
z50=Path(sys.argv[1])
h=(z50/'include/apps/snake.h').read_text('utf8')
core=(z50/'apps/snake_core.c').read_text('utf8')
logic=core[core.index('static uint32_t rng_next'):core.index('/* RGB')]
src='#include "wl_sdk.h"\n'+h+'\nenum { KEY_UP=1,KEY_DOWN=2,KEY_LEFT=4,KEY_RIGHT=8,KEY_OK=16,KEY_MENU=32 };\n'+logic+(d/'snake30.inc').read_text('utf8')
(d/'snake.c').write_text(src,'utf8')
patch,blob,report=build_mod.compile_mod([d/'snake.c'])
print(len(blob),flush=True)
if not kit.exists():
    shutil.copytree(base/'Z30-DEV',kit,copy_function=lambda f,g:os.link(f,g) if f.endswith('.YF4') else shutil.copyfile(f,g))
mods=kit/'Z30/MODS'
(mods/'SNAKE.PAT').write_bytes(blob)
(mods/'MODS.LST').write_bytes((base/'Z30-DEV/Z30/MODS/MODS.LST').read_bytes().rstrip()+b'\r\nSNAKE.PAT\r\n')
