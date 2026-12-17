"""Small virtual drive fragments for bench 27. No dump, no device IO."""
from panel import *
def geometry():
    # Row 13 and the 4K capture rectangle have public reference values.
    # Sibling rows and the auxiliary Y offset are explicit assumptions.
    fields={}
    for idx in (12,13,20,21):
        y,h=(186,3174) if idx<20 else (190,3728)
        fields[0x8e0+80*idx]=[5656,5600,56,y,h]
    fields[0x5340]=[56,186,5600,3174]
    fields[0x534c]=[186]
    return {p:struct.pack('<'+'H'*len(v),*v) for p,v in fields.items()}
def provision():
    assert q.image==0x55000000
    # Mirror the queue initialization at 100b152c. No frame descriptors supplied.
    assert not getw(0xc2663794)[0]
    call(0x100f3bbe,0xc2663794,2,24)
    for offset,val in geometry().items():
        u.mem_write(q.image+offset,val)
def register():
    assert not getw(0xc18e4ff8)[0]
    # Pair normally submitted at 100b1592. Let Nikon install the callback.
    put(mem+0x7000,0x100b0fcf,0)
    assert call(0x101fc2b0,mem+0x7000)==1
    assert getw(0xc18e4ff8)[0]==0x100b0fcf
def unchanged():
    for offset,val in geometry().items():
        assert read(q.image+offset,len(val))==val
