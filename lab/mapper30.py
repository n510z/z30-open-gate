"""Compare C1.20 native drive-type selector in stock and R3. No camera or private CMOS data."""
from video_probe import *
import itertools,sys,collections
S=Path(sys.argv[1])
record=json.loads((S/'hardware-evidence/camera/s22-sensor-modes.json').read_bytes())['files'][0]
rows=json.loads((S/'emulator/hardware-inputs/sensor-modes-s22.json').read_bytes())['modes']
assert len(rows)==len(record['sensor']['modes'])==24
for a,b in zip(rows,record['sensor']['modes']):
    assert a['mode']==b['mode'] and a['halfwords']==b['halfwords']
def check(blob):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    u.mem_map(base,(len(blob)+4095)&~4095)
    u.mem_write(base,blob);u.mem_map(mem,0x20000)
    result={}
    for p0,p1,p2,arg5,arg6 in itertools.product(range(8),range(4),range(4),range(8),range(2)):
        u.mem_write(stack,struct.pack('<2I',arg5,arg6))
        u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,exitpc|1)
        for reg,v in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),(p0,p1,p2,0)):u.reg_write(reg,v)
        u.emu_start(0x1013d7df,exitpc,count=2000)
        assert u.reg_read(UC_ARM_REG_PC)==exitpc
        result[p0,p1,p2,arg5,arg6]=u.reg_read(UC_ARM_REG_R0)
    return result
z=files['Z30'].read_bytes();m=(root/'Z30-R3/EG209020.BIN').read_bytes()
assert hashlib.sha256(z).hexdigest()==expected[0] and hashlib.sha256(m).hexdigest()==expected[2]
a=check(z);b=check(m);assert a==b
print('Matched',len(a),collections.Counter(a.values()))
print('movie labels', {p:[a[5,0,p,k,0] for k in range(8)] for p in (1,2)})
print('4K',sum(v==6 for v in a.values()))
assert all(a[5,x,2,i,j]==6 for x,i,j in itertools.product(range(4),range(8),range(2)))
assert all(a[5,x,1,0,j]==8 for x,j in itertools.product(range(4),range(2)))
facts={r['mode']:r['halfwords'][8:14] for r in rows if r['mode'] in [13,15,17,19,21]}
print('S22',record['file'],facts)
out=dict(scope='Enumeration includes synthetic inputs. The fifth parameter at the known Z30 callsite is 0. Drive types and Z50 record indices are different namespaces.',
         Z50file=record['file'],Z50records=facts,stock_equals_r3=True,
         Z30drive=[[ *k,v] for k,v in a.items()])
(root/'port/drive-map.json').write_text(json.dumps(out))
