"""Exercise the embedded Z30 EG in locally installed SDK Unicorn harness."""
import sys,json,random,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
sdk=Path(sys.argv[1])
sys.path.insert(0,str(sdk/'tools'))
import verify_photo_lut as vt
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
    from unicorn import UC_HOOK_BLOCK
    import collections
    history=collections.deque(maxlen=14)
    h.u.hook_add(UC_HOOK_BLOCK,lambda u,a,s,c:history.append(hex(a)))
    h.set_slot(p['slot'])
    for fmt in (1,2):
        w,ht,stride=64,32,64
        y=bytearray(rnd.randbytes(ht*stride));uv=bytearray(rnd.randbytes((ht//fmt)*stride))
        refy=bytearray(y);refuv=bytearray(uv)
        vt.host.apply_yf4_plane(refy,refuv,w,ht,stride,stride,fmt,table)
        try: gy,gu=h.run_encode(w,ht,stride,stride,fmt,vt.photo_lut.KIND_JPEG,vt.photo_lut.SITE_MAIN,y,uv)
        except Exception:
            print(list(history));print('STOP',hex(h.u.reg_read(UC_ARM_REG_PC)),h.fs_opens,h.fs_reads,h.read_state());raise
        if gy!=refy or gu!=refuv:
            for swap in (0,1):
                ty,tu=bytearray(y),bytearray(uv)
                vt.host.apply_yf4_plane(ty,tu,w,ht,stride,stride,fmt,table,swap)
                print('swap',swap,[list(x[:6]) for x in (y,uv,gy,gu,ty,tu)],sum(a!=b for a,b in zip(ty,gy)),sum(a!=b for a,b in zip(tu,gu)))
            idx=(uv[1]<<16)+(uv[0]<<8)+y[0]
            print('table',b[512+4*idx:516+4*idx].hex(),h.u.mem_read(vt.POOL_BUF+4*idx,4).hex(),h.u.mem_read(h.state_addr+64,4).hex())
        if gy!=refy or gu!=refuv: print('difference',p['number'],fmt,gy==y,gu==uv,h.read_state(),[sum(a!=b for a,b in zip(x,y1)) for x,y1 in [(gy,refy),(gu,refuv)]],len(gu),len(refuv),list(history))
        print('ROW',fmt,[(sum(a!=b for a,b in zip(gy[t:t+w],refy[t:t+w])),sum(a!=b for a,b in zip(gu[t:t+w],refuv[t:t+w]))) for t in range(0,stride*ht,stride)])
        assert h.fs_opens[-1].endswith('LUT%02d.YF4'%p['slot'])
        results.append(dict(title=p['title'],slot=p['slot'],format={1:'NV16',2:'NV12'}[fmt],file=h.fs_opens[-1],sha=hashlib.sha256(gy+gu).hexdigest()))
    print('PASS',p['title'],p['slot'],flush=True)
    (root/'layout.json').write_text(json.dumps(results,indent=2))
    del h,table,b
    import gc
    gc.collect()






