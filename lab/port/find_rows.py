from pathlib import Path
import sys,struct,capstone as c
base=0x10020000
cs=c.Cs(c.CS_ARCH_ARM,c.CS_MODE_THUMB)
for f in sys.argv[1:]:
 b=Path(f).read_bytes();p=b.index(bytes(range(24))*3)
 print(f,hex(base+p))
 key=struct.pack('<I',p+base)
 i=b.find(key)
 while i>=0:
    for pc in range(i-4096,i,2):
        x,y=struct.unpack_from('<HH',b,pc)
        if (x&0xf800==0x4800 and (pc&~3)+4+(x&255)*4==i) or (x==0xf8df and (pc&~3)+4+(y&4095)==i):
            print(hex(pc+base),hex(i+base),'; '.join(inst.mnemonic+' '+inst.op_str for inst in cs.disasm(b[pc:pc+34],pc+base)))
    i=b.find(key,i+1)
