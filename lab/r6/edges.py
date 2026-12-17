"""Detect local branches into a displaced instruction sequence. Conservative Thumb scan."""
from refs import *
import json
md=cs.Cs(cs.CS_ARCH_ARM,cs.CS_MODE_THUMB)
md.detail=True
def edges(sites):
    for name,a in sites.items():
        n=8+(a&2)
        seq=list(md.disasm(rom[a-base:a-base+n],a))
        assert sum(x.size for x in seq)==n,(name,hex(a))
        for p in range(a-512,a+512,2):
            x=next(md.disasm(rom[p-base:p-base+4],p),None)
            if not x or x.mnemonic in ('blx','bx') or not x.mnemonic.startswith(('b','cb')):continue
            if not x.operands or x.operands[-1].type!=cs.arm.ARM_OP_IMM:continue
            if not x.group(cs.CS_GRP_JUMP) and x.mnemonic not in ('cbz','cbnz'):continue
            target=x.operands[-1].imm
            if a<target<a+n:yield name,hex(p),x.mnemonic,hex(target)
if __name__=='__main__':
    sites={x['site']:int(x['site'],16) for x in json.loads((d/'build.json').read_text())['sites']}
    print('hits',list(edges(sites)))
