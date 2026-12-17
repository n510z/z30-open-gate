"""Optional offline WLC1 v2 header + checksum validation and limited geometry comparison.
No device IO. No copies or outputs to disk. Public reference: Wonder Lantern read_cmos_dump.py.
Coordinates of SIF tuples and geometry records have different meanings.
"""
import struct,sys
from pathlib import Path
def verify(data):
    def require(ok,reason):
        if not ok:raise ValueError(reason)
    require(len(data)==0x190+0x168000,'size')
    magic,v,ptr,size,total,ctx,area,bank,aw=struct.unpack_from('<4s8I',data)
    require((magic,v,size,ctx,area,bank)==(b'WLC1',2,0x168000,0xc18e4fec,0xc1880d2c+0x4c*28,0xc1880888+26*44),'header / version')
    require(not any(data[36:64]) and ptr==struct.unpack_from('<I',data,0x54)[0] and 0x80000000<=ptr<=0xe0000000-size and not ptr%4,'context pointer')
    a=struct.unpack_from('<7I',data,0x140)
    require((a[0],a[2],a[3],a[5])==(76,aw,size,26),'area')
    drive=data[0x190:]
    require(sum(v[0] for v in struct.iter_unpack('<I',drive))&0xffffffff==total,'checksum')
    tests={'photo':(0x5040,(56,190,5600,3728)), '4K':(0x5340,(56,186,5600,3174)),
        '1080':(0x53c0,(56,28,5600,1058)),'photo LV':(0x54c0,(20,88,1864,1242))}
    for name,(pos,expected) in tests.items():
        observed=struct.unpack_from('<4H',drive,pos)
        print(name,observed,'match' if observed==expected else 'DIFFERENT')
        require(observed==expected,name)
    print('Geometry matches published stock Z30 values. This does not establish camera identity, timings or Open Gate.')
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Expected one local WL-CMOS.BIN file')
    verify(Path(sys.argv[1]).read_bytes())
