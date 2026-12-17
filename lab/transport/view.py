import sys,re,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'r6'))
from refs import *
def word(x):return struct.unpack_from('<I',rom,x-base)[0]
def show(x,l,short=False):
    for i in cs.Cs(cs.CS_ARCH_ARM,cs.CS_MODE_THUMB).disasm(rom[x-base:x-base+l],x):
        op=i.op_str.replace('#','').replace('0x102','2').replace('0x101','1')
        if '[pc,' in i.op_str:
            found=re.search(r'#(0x[\da-f]+|\d+)',i.op_str)
            if found:op=op.split(',')[0]+'='+hex(word((i.address&~3)+4+int(found.group(1),0)))
        if short and not (i.mnemonic in ('bl','blx','push','pop','push.w','pop.w','b.w','tbb','tbh') or '=' in op):continue
        print(f'{i.address&65535:04x}',i.mnemonic.removesuffix('.w'),op)
if __name__=='__main__':
    for q in sys.argv[1:]:
        if q[0]=='@':
            x=int(q[1:],16);print(hex(x),hex(word(x)),[hex(y) for y in refs(x)])
        else:
            x,l=[int(t,16) for t in q.strip('!').split(':')]
            show(x,l,q.startswith('!'))
