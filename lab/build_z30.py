"""Build two Z30 C1.20 developer targets with the offline Wonder Lantern 7f42b91b SDK."""
from pathlib import Path
import sys,hashlib,functools,os,json
root=Path(__file__).resolve().parent
sdk=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(sdk/'src'))
from z30_extensions.features.photo import pipeline
from z30_extensions.cli import main
source=root/'Z_30_0120.bin'
assert hashlib.sha256(source.read_bytes()).hexdigest()=='1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a'
# Explicitly select the in-place pipeline. The SDK binds BUFFERED to the Python
# function default at import time, so the build flag alone is insufficient.
pipeline.BUFFERED=False
pipeline.pipe_asm=functools.partial(pipeline.pipe_asm,buffered=False)
os.chdir(root)
target=root/sys.argv[2]
if target.exists():raise FileExistsError(target)
args=['photo-lut','--source',str(source),'--output']
if sys.argv[2].startswith('embedded'):
    target.mkdir()
    args.append(str(target/'EG209020.BIN'))
else:
    args.extend([str(target),'--card','--mod',str(root/'guides.c')])
rc=main(args)
if rc:raise SystemExit(rc)
d=json.loads((target/'EG209020.json').read_bytes())
assert d['source_sha256']==hashlib.sha256((root/'z30-eg-stock.bin').read_bytes()).hexdigest()
if 'photo_pipeline' in d['features']:assert not d['features']['photo_pipeline']['buffered']
print('Built',target,d['sha256'])
