from video_probe import *
import capstone as c,sys
b=files['Z30'].read_bytes()
cs=c.Cs(c.CS_ARCH_ARM,c.CS_MODE_THUMB)
for spec in sys.argv[1:]:
 pc,n=(int(x,16) for x in spec.split(':'))
 for i in cs.disasm(b[pc-base:pc-base+n],pc):
    print(f'{i.address:x}',i.mnemonic,i.op_str)
