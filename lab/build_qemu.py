from pathlib import Path
import re,shlex,subprocess,os,concurrent.futures
lab=Path(__file__).parent
b=Path('../../emulator/.build/build')
src=Path('../../z30-qemu/qemu')
w=lab/'objects'
w.mkdir(exist_ok=True)
os.environ['PATH']='C:/msys64/mingw64/bin;'+os.environ['PATH']
bn=(lab/'build.ninja').read_text(encoding='utf8')
args=shlex.split(re.search(r'build libqemu-arm-softmmu\.a\.p/hw_arm_nikon-z50-display\.c\.obj:.*?\n(?: [^\n]+\n)*? ARGS = ([^\n]+)',bn)[1])
args=[re.sub(r'^.*?/\.build/qemu-10\.2\.4(?=/|$)', '../qemu-10.2.4', arg, flags=re.I) for arg in args]
m=re.search(r'build qemu-system-arm\.exe: c_LINKER_RSP ([^\n]+)\n LINK_ARGS = ([^\n]+)',bn)
inputs=[x for x in shlex.split(m[1].split(' | ')[0]) if 'nikon-z50' not in x]
flags=shlex.split(m[2])
print('link inputs',len(inputs),flags[-10:],flush=True)
gcc=['C:/msys64/mingw64/bin/gcc.exe','-m64']
def stage():
 names={Path(s.removeprefix('@')) for s in inputs+flags if not s.startswith('-') and not Path(s).is_absolute()}
 for name in list(names):
    if name.suffix!='.a':continue
    ar=(b/name).read_bytes()
    if ar.startswith(b'!<thin>\n'):
        names.update(name.parent / f[:-2].decode() for f in re.findall(rb'[^\n\x00 ]+\.obj/\n',ar))
 def copy(name):
    assert not name.anchor and '..' not in name.parts
    target=w/name
    if target.is_file() and target.stat().st_size:return
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes((b/name).read_bytes())
 print('stage',len(names),flush=True)
 with concurrent.futures.ThreadPoolExecutor(8) as pool:list(pool.map(copy,names))
 print('staged',flush=True)
def compile_one(name):
 target=w/(name+'.obj')
 if not target.exists() or target.stat().st_mtime<(lab/name).stat().st_mtime:
    print('compile',name,flush=True)
    subprocess.run(gcc+args+['-o',str(target),'-c',str(lab/name)],cwd=b,check=True)
files=['nikon-z30-display.c','nikon-z30.c']
for name in files+['nikon-z30-gpu.h','nikon-z30-isp-pixels.h','nikon-z30-isp.h','z30-display-map.h']:
 if not (lab/name).exists():(lab/name).write_bytes((src/name).read_bytes())
with concurrent.futures.ThreadPoolExecutor(3) as pool:
 jobs=[pool.submit(stage)]+[pool.submit(compile_one,name) for name in files]
 for j in jobs:j.result()
rsp=w/'link.rsp'
rsp.write_text(' '.join('"'+s.replace('\\','/')+'"' for s in inputs+[x+'.obj' for x in files]+flags),encoding='utf8')
exe=lab/'qemu/z30.exe'
subprocess.run(gcc+['-o',str(exe),'@link.rsp'],cwd=w,check=True)
print([s for s in subprocess.check_output([exe,'-machine','help']).decode().splitlines() if 'nikon' in s])
