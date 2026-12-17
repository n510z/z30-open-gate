from pathlib import Path
import os,sys,json
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'port'))
from probe_mod import run,cardfiles,pages,draws
kit=base/'Z30-R18'
files={'A:\\'+name.replace('/','\\'):b for name,b in cardfiles(Path(os.environ['R18_DISK'])) if not name.endswith('.YF4')}
out=base/'r18/compat'
run(kit,files,out)
assert len(pages)==5 and len(draws)==4
a=json.loads((out/'report.json').read_bytes())
b=json.loads((base/'port/r3/report.json').read_bytes())
assert a['mods']==5 and len(a['frames'])==43 and a['frames']==b['frames']
print('PASS 43 previous UI and homebrew tests with OG.PAT loaded and idle')
