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
def live_flags(sites):
    # The shared trampoline does not preserve the replayed flags. Check
    # fallthrough up to the first flag overwrite or transfer of control.
    for name,site in sites.items():
        pc=site+8+(site&2)
        for i in md.disasm(rom[pc-base:pc-base+24],pc):
            if cs.arm.ARM_REG_CPSR in i.regs_access()[0] or i.cc not in (cs.arm.ARM_CC_INVALID,cs.arm.ARM_CC_AL):
                yield name,hex(site),hex(i.address),i.mnemonic
                break
            if i.update_flags or i.group(cs.CS_GRP_JUMP) or i.group(cs.CS_GRP_CALL) or cs.arm.ARM_REG_PC in i.regs_access()[1]:
                break

if __name__=='__main__':
    sites={x['site']:int(x['site'],16) for x in json.loads((d/'build.json').read_text())['sites']}
    print('hits',list(edges(sites)))
