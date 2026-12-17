"""Local code cross-references for the camera's native video calls, C1.20."""
from pathlib import Path
import numpy as np
import capstone as cs
import sys,struct
d=Path(__file__).resolve().parent
lab=d.parent
rom=(lab/'Z30-R4/EG209020.BIN').read_bytes()
base=0x10020000
def dis(a,b):
    for i in cs.Cs(cs.CS_ARCH_ARM,cs.CS_MODE_THUMB).disasm(rom[a-base:b-base],a):
        print(f'{i.address:x}',i.mnemonic,i.op_str)
def calls():
    b=np.frombuffer(rom[:0x650000],'<u2')
    idx=np.nonzero(((b[:-1]&0xf800)==0xf000)&((b[1:]&0xd000)==0xd000))[0]
    a=b[idx].astype(np.int64);n=b[idx+1].astype(np.int64);s=(a>>10)&1
    off=(-(s<<24))+((1^s^((n>>13)&1))<<23)+((1^s^((n>>11)&1))<<22)+((a&0x3ff)<<12)+((n&2047)<<1)
    return idx*2+base,idx*2+base+4+off
def refs(p):
    for a in range(p-4096,p,2):
        x,y=struct.unpack_from('<HH',rom,a-base)
        if (x&0xf800==0x4800 and (a&~3)+4+(x&255)*4==p) or (x==0xf8df and (a&~3)+4+(y&4095)==p):yield a
if __name__=='__main__':
    at,to=calls()
    for s in sys.argv[1:]:
        if ':' in s:
            a,n=[int(x,16) for x in s.split(':')];dis(a,a+n)
        elif s.startswith('@'):print(s,[hex(x) for x in refs(int(s[1:],16))])
        else:
            loc=at[to==int(s,16)];print(s,len(loc),[hex(x) for x in loc[:14]])
