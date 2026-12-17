"""Build an SDK mod for the local C1.20 ARM fixture. No stock image edits."""
import os,sys,struct,hashlib,json,shutil
from pathlib import Path
d=Path(__file__).resolve().parent
base=d.parent
sys.path.insert(0,str(base/'port'))
from test_loader30 import sdk
import build_mod
kit=base/'Z30-R23'
old=base/'Z30-R4'
src=(old/'EG209020.BIN').read_bytes()
ya=(base.parent/'test/out-YA/EG1630YA.BIN').read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha(src)=='7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd'
assert sha(ya)=='9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139'
sites={'select_row':0x1013b096,'row_b':0x1013da14,'row_c':0x1013ffe8,'table1':0x100f6650,'table2':0x100f667c,'raw':0x101208b0,'timing':0x100c11ba,
       'frame':0x10146916,'size':0x1020bffc,'encoder':0x102dfbfe,'ring':0x101469ae,'ring2':0x10146100,'pyramid':0x10145238,
       'resize':0x10143e24,'pyr_frame':0x101455a0,'resize_slot':0x10143f40}
sites.update(match=0x102ac590,meta=0x102ce01c,imp_size=0x10145b84,started=0x101469d0,released=0x10146a06,
              alt_size=0x10146b3a,size2=0x10142c40,size3=0x101433cc,size4=0x102b23a0,layout=0x100cc3a2)
sites['output_info']=0x100f696a
sites['bounds']=0x100cc7bc
sites.update(open_reply=0x102cace0,close_reply=0x102ca31a)
sites.update(opened=0x102caaf4,closed=0x102ca324,observe=0x1019d868)
sites.update(sensor_rate=0x10117c30,controller=0x102a1270,record_size=0x102ad806)
sites.update(initial_rate=0x10117378,sensor_result=0x100efa74,admit=0x102a1190,retire=0x10285c2a)
sites.update(codec_layout=0x102ac544,codec_stride=0x102c9c6a)
sites['quiesce']=0x100b3650
sites['preflight']=0x10230ccc
from edges import edges,live_flags
assert not list(live_flags(sites)),list(live_flags(sites))
assert not list(edges(sites)),list(edges(sites))
def bytestr(x):return ','.join(hex(c) for c in x)
hdr=[]
for name,a in sites.items():
    n=8+(a&2)
    sig=src[a-0x10020000:a-0x10020000+n]
    hdr.append(f'WL_HOOK(h_{name},0x{a:x}u,{n},{bytestr(sig)});')
# On these two exact ROM revisions the saved stock preview and movie
# records from YA must match C1.20, including all filter and format fields.
for z,ref,n in [(0x115a67e0,0x11e162fc,376),(0x115a7b80,0x11e165ec,148),
                (0x115a6c48,0x11e16474,376),(0x115a7d3c,0x11e16680,148)]:
    z-=0x10020000;ref-=0x10020000
    assert src[z:z+n]==ya[ref:ref+n] and len(src[z:z+n])==n
pv=ya[0x134df0c:0x134df0c+148]
assert [struct.unpack_from('<H',pv,k)[0] for k in (22,26,108,122,126)]==[3780,1400,794,19,4]
assert ya[0x134cce4+2:0x134cce4+376]==src[0x15867e0+2:0x15867e0+376]
for name,off,n in [('t1_preview',0x134cce4,376),('t2_preview',0x134df0c,148),('t1_30',0x134d14c,376),('t2_30',0x134e0c8,148)]:
    b=ya[off:off+n];assert struct.unpack_from('<H',b,0 if n==376 else 22)[0]==3780
    hdr.append('static const uint8_t '+name+'[] __attribute__((aligned(4)))={'+bytestr(b)+'};')
(d/'local.inc').write_text('\n'.join(hdr)+'\n','ascii')
patch,blob,report=build_mod.compile_mod([d/'og.c'])
print('compiled',len(blob),len(sites),flush=True)
if not kit.exists():
    kit.mkdir()
    for name in ['EG209020.BIN','EG209020.json']:shutil.copyfile(old/name,kit/name)
    for name in ['Z30','alternate']:
        shutil.copytree(old/name,kit/name,copy_function=lambda f,g:os.link(f,g) if f.endswith('.YF4') else shutil.copyfile(f,g))
core=(base/'r22/core-out/Z30/WL.PATCH').read_bytes()
(kit/'Z30/WL.PATCH').write_bytes(core)
mods=kit/'Z30/MODS'
(mods/'OG.PAT').write_bytes(blob)
(mods/'MODS.LST').write_bytes((old/'Z30/MODS/MODS.LST').read_bytes())
(d/'build.json').write_text(json.dumps(dict(core=sha(core),rom=sha(src),module=sha(blob),sites=report['hooks'],scope='Unicorn evaluation only. No flashable firmware created.'),indent=2))
