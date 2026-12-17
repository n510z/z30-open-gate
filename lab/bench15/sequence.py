"""C1.20 command-4 sequence for the offline ARM fixture only.
The public 4K reference describes 34 packets / 276 bytes. Only the window
fields are known. The other 33 markers are deliberately NOT CMOS commands.
"""
import struct
DATA,LENGTHS=0xe24c0,0xe36c0
HEADER=0x190
N=34
BYTES=276
def require(ok,why):
    if not ok:raise ValueError(why)
def decode(raw,lens):
    require(len(raw)==BYTES and len(lens)==2*(N+1),'sequence size')
    lengths=struct.unpack('<35H',lens)
    require(lengths[0]==24 and not lengths[-1] and sum(lengths)==BYTES and
            all(1<=n<=192 for n in lengths[:-1]),'packet lengths')
    packets=[];off=0
    for n in lengths[:-1]:
        packets.append(raw[off:off+n]);off+=n
    first=packets[0]
    require(first[:5]==bytes((129,0,0,12,33)) and struct.unpack_from('<HH',first,13)==(308,3174),'4K window')
    return packets
def fixture(stock):
    markers=[bytes([0x7e,i])+bytes([0xa0+i])*(6 if i<=21 else 5) for i in range(1,N)]
    packets=[stock]+markers
    lens=struct.pack('<35H',*map(len,packets),0)
    raw=b''.join(packets)
    require(decode(raw,lens)==packets,'fixture mismatch')
    return raw,lens
def audit(wire,raw,lens,wide):
    packets=decode(raw,lens)
    target=bytearray(packets[0])
    if wide:struct.pack_into('<HH',target,13,2,3780)
    starts=[i for i,item in enumerate(wire) if len(item)==24 and item[:5]==packets[0][:5]]
    require(len(starts)==1,'ambiguous window')
    actual=wire[starts[0]:starts[0]+N]
    require(len(actual)==N and actual[0]==target,'wrong first packet')
    require(actual[1:]==packets[1:],'another packet changed')
    changed=[i for i,(a,b) in enumerate(zip(raw,b''.join(actual),strict=True)) if a!=b]
    require(changed==([13,14,15,16] if wide else []),'unexpected byte differences')
    return dict(packets=N,bytes=BYTES,unchanged_followers=N-1,changed_offsets=changed)
