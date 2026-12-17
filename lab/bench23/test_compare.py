"""Generated in-memory test input only. Never save as a camera dump."""
from compare import *
def test():
    if sys.flags.optimize:raise RuntimeError('Assertions required')
    data=bytearray(0x168190)
    ptr=0x87000000
    struct.pack_into('<4s8I',data,0,b'WLC1',2,ptr,0x168000,0,0xc18e4fec,
        0xc1880d2c+76*28,0xc1880888+26*44,0)
    struct.pack_into('<I',data,0x54,ptr)
    struct.pack_into('<7I',data,0x140,76,0,0,0x168000,0,26,0)
    raw=memoryview(data)[0x190:]
    def checksum():
        struct.pack_into('<I',data,16,sum(x[0] for x in struct.iter_unpack('<I',raw))&0xffffffff)
    for off,rect in [(0x5040,(56,190,5600,3728)),(0x5340,(56,186,5600,3174)),
        (0x53c0,(56,28,5600,1058)),(0x54c0,(20,88,1864,1242))]:
        struct.pack_into('<4H',raw,off,*rect)
    for off in (0xca0,0xcf0,0xf20,0xf70):
        y,h=(186,3174) if off<0xf00 else (190,3728)
        struct.pack_into('<5H',raw,off,5656,5600,56,y,h)
    raw[0x534c]=186
    raw[0xe0014]=16
    raw[0xe36c0]=24
    struct.pack_into('<5B8xHH7x',raw,0xe24c0,129,0,0,12,33,308,3174)
    checksum()
    assert not compare(data)
    raw[0xf28]^=1
    try:compare(data)
    except ValueError as e:assert str(e)=='checksum'
    else:raise AssertionError('checksum not enforced')
    raw[0x534c]^=1
    raw[0xe24cd]^=1
    checksum()
    assert compare(data)==['row 20','aux y','first packet signature']
    print('PASS generated WLC1 v2 comparison')
if __name__=='__main__':test()
