"""Z30 vs Z50 geometry in isolated 32-bit Cortex-A7 calls, no camera or firmware writes."""
from pathlib import Path
import json,struct,hashlib
from video_probe import *
import sys
def capture(blob,helpers):
    src,dest,n,handler=struct.unpack_from('<4I',blob,0x14000)
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    for addr,size in [(base,len(blob)),(dest,n),(mem,0x20000)]:u.mem_map(addr,(size+4095)&~4095)
    u.mem_write(base,blob)
    u.mem_write(dest,blob[src-base:src-base+n])
    def invoke(pc,*args):
        u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,exitpc|1)
        for r,v in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],args):u.reg_write(r,v)
        u.emu_start(pc|1,exitpc,count=30000)
        if u.reg_read(UC_ARM_REG_PC)!=exitpc:raise RuntimeError('non-return')
    results=[]
    for mode in (0,3,4,5,8,9,11,12,14):
        u.mem_write(mem,bytes([mode])+bytes(63))
        invoke(helpers[0],mem,mem+16,mem+20)
        invoke(helpers[1],mem,mem+24)
        invoke(helpers[2],mem,mem+28)
        results.append(dict(mode=mode,full=struct.unpack('<2H',u.mem_read(mem+16,4)),margin=struct.unpack('<2H',u.mem_read(mem+20,4)),offset=struct.unpack('<2H',u.mem_read(mem+24,4)),image=struct.unpack('<2H',u.mem_read(mem+28,4))))
    return results
z50=Path(sys.argv[1]).read_bytes()
z30=files['Z30'].read_bytes()
ya=files['Z50YA'].read_bytes()
assert hashlib.sha256(z30).hexdigest()==expected[0] and hashlib.sha256(ya).hexdigest()==expected[1]
assert hashlib.sha256(z50).hexdigest()=='57e834fac8f921c18c99abe0b1469edbaca71cb1957794bb9f138bd223d30fc1'
helpers=[0x1017fc28,0x1017fc94,0x1017fd1c]
matches=[]
for a in helpers:
    key=z50[a-base:a-base+64]
    assert z30.count(key)==1
    matches.append(z30.index(key)+base)
print('3 helpers',list(map(hex,matches)))
a=capture(z50,helpers);b=capture(z30,matches)
print('Equal row results',sum(x==y for x,y in zip(a,b)),'/9')
print('Z30:',[x for x in b if x['mode'] in (0,4,8)])
def sha(raw):return hashlib.sha256(raw).hexdigest()
out=dict(scope='Read-only ROM and simulated raw geometry calls. Not sensor measurements.',Z50sha256=sha(z50),Z30sha256=sha(z30),Z50=a,Z30=b,isp=[],crop=[],records=[])
trial=bytearray(z30)
for label,p,q,size,off in [('T1-4',0x134cce4,0x15867e0,376,0),('T1-8',0x134d14c,0x1586c48,376,0),('T2-4',0x134df0c,0x1587b80,148,22),('T2-8',0x134e0c8,0x1587d3c,148,22)]:
    original=z50[p:p+size];other=z30[q:q+size];target=ya[p:p+size]
    assert other==original and struct.unpack_from('<H',other,off)[0]==3174
    assert struct.unpack_from('<H',target,off)[0]==3780
    trial[q:q+size]=target
    out['isp'].append(dict(name=label,size=size,stock_sha256=sha(other),same_stock=True,ya_changed_bytes=sum(x!=y for x,y in zip(original,target)),stock_rows=3174,ya_rom_rows=3780))
trial_cases=capture(bytes(trial),matches)
out['offline_table_transfer']=dict(geometry=trial_cases,unchanged=trial_cases==b,exported_image=False)
assert b==trial_cases
print('In-memory table transfer only. Native geometry still',trial_cases[4])
for i in range(7):
    row=0x203eb34+i*32;pos=0x1de7dc4+i*32
    assert z30[row:row+32]==z50[pos:pos+32]
    out['crop'].append(struct.unpack_from('<8I',z30,row))
for i in range(6):
    w,h,num,den=struct.unpack_from('<HHII',z30,0x6f3154+28*i)
    out['records'].append([w,h,num,den])
print('PASS: 1048 ISP bytes, 224 crop bytes, six stock UHD rows')
(root/'geometry.json').write_text(json.dumps(out,indent=2))

