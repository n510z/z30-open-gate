"""Offline SDK card for R5 with room for 32 shared video callbacks."""
import os,sys,functools,hashlib,json
from pathlib import Path
d=Path(__file__).resolve().parent
lab=d.parent
sys.path.insert(0,str(lab/'port'))
from test_loader30 import card,core_api,sdk
from z30_extensions.features.photo import pipeline
pipeline.BUFFERED=False
pipeline.pipe_asm=functools.partial(pipeline.pipe_asm,buffered=False)
core_api.HOOK_SLOTS=32
stock=lab/'Z_30_0120.bin'
assert hashlib.sha256(stock.read_bytes()).hexdigest()=='1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a'
out=d/'core-out'
card.write_kit(stock,'photo-lut',out,patch_only=True,rebuild_resident=True,build_tag='N510Z R5 LAB',core_api=True,overwrite=True)
print([str(p) for p in out.rglob('*')])
