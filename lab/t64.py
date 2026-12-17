"""Exercise the embedded Z30 EG in locally installed SDK Unicorn harness."""
import sys,json,random,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
sdk=Path(sys.argv[1])
sys.path.insert(0,str(sdk/'tools'))
sys.path.insert(0,str(sdk/'src'))
import z30_harness as vt
stock=(root/'z30-eg-stock.bin').read_bytes()
eg=(root/'embedded/EG209020.BIN').read_bytes()
report=json.loads((root/'embedded/EG209020.json').read_bytes())
assert hashlib.sha256(eg).hexdigest()==report['sha256']
rnd=random.Random(117)
results=[]
for p in json.loads((root/'looks.json').read_bytes())[:1]:
    b=(root/p['path']).read_bytes()
    assert hashlib.sha256(b).hexdigest()==p['sha256']
    h=vt.Harness(stock,eg,report,b[512:])
    from unicorn.arm_const import UC_ARM_REG_C1_C0_2,UC_ARM_REG_FPEXC,UC_ARM_REG_PC
    h.u.reg_write(UC_ARM_REG_C1_C0_2,h.u.reg_read(UC_ARM_REG_C1_C0_2)|0xf00000)
    h.u.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    h.yf4_file=b
    table=memoryview(b)[512:].cast('I')
    h.par_attr=vt.CACHED
    # This isolated call has no RTOS worker. Select the documented single-core fallback.
    assert report['features']['photo_parallel']['job'].startswith('photo LUT state + 1068')
    h.u.mem_write(((h.state_addr+1068+63)&~63)+28,(2).to_bytes(4,'little'))
    h.set_slot(p['slot'])
    for fmt in (1,2):
        w,ht,stride=64,32,64
        y=bytearray(rnd.randbytes(ht*stride));uv=bytearray(rnd.randbytes((ht//fmt)*stride))
        refy=bytearray(y);refuv=bytearray(uv)
        vt.host.apply_yf4_plane(refy,refuv,w,ht,stride,stride,fmt,table)
        gy,gu=h.run_encode(w,ht,stride,stride,fmt,vt.photo_lut.KIND_JPEG,vt.photo_lut.SITE_MAIN,y,uv)
        print(h.pool_sizes, fmt, gy==refy,gu==refuv, gy==y, h.read_state())
        print('errors',sum(i!=j for i,j in zip(gy,refy)),sum(i!=j for i,j in zip(gu,refuv)),list(gu[:4]),list(refuv[:4]))
        assert h.fs_opens[-1].endswith('LUT%02d.YF4'%p['slot'])
        results.append(dict(title=p['title'],slot=p['slot'],format={1:'NV16',2:'NV12'}[fmt],file=h.fs_opens[-1],sha=hashlib.sha256(gy+gu).hexdigest()))
    print('PASS',p['title'],p['slot'],h.pool_sizes,flush=True)
    (root/'checktemp.json').write_text(json.dumps(results,indent=2))
    del h,table,b
    import gc
    gc.collect()








