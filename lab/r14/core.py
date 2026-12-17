"""Offline SDK card for R14 with room for 42 shared video callbacks."""
import os,sys,functools,hashlib,json
from pathlib import Path
d=Path(__file__).resolve().parent
lab=d.parent
sys.path.insert(0,str(lab/'port'))
from test_loader30 import card,core_api,sdk
from z30_extensions.features.photo import pipeline
pipeline.BUFFERED=False
pipeline.pipe_asm=functools.partial(pipeline.pipe_asm,buffered=False)
core_api.HOOK_SLOTS=42
core_api.MAX_HOOK_CBS=42
core_api.BUSES=tuple((name,42 if name=='hook' else count,stride) for name,count,stride in core_api.BUSES)
stock=lab/'Z_30_0120.bin'
assert hashlib.sha256(stock.read_bytes()).hexdigest()=='1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a'
out=d/'core-out'
build_card=card.build_card
def save_menu_symbols(*args,**kwargs):
    patch,report=build_card(*args,**kwargs)
    functions=report['features']['core_api']['runtime']['functions']
    menu={k[10:]:int(v,16)-card.CHECK_BASES[-1] for k,v in functions.items() if k.startswith('core_mods_')}
    menu['core']=hashlib.sha256(card.pack(patch)).hexdigest()
    (d/'menu-offsets.json').write_text(json.dumps(menu,indent=2))
    return patch,report
card.build_card=save_menu_symbols
card.write_kit(stock,'photo-lut',out,patch_only=True,rebuild_resident=True,build_tag='N510Z R14 LAB',core_api=True,overwrite=True)
print([str(p) for p in out.rglob('*')])
