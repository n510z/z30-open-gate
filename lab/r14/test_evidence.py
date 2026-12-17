"""Synthetic test inputs only. All clips are created in a temporary folder."""
import av, tempfile
from evidence import *
def fixture(out,wh,rate):
    with av.open(str(out),'w') as c:
        stream=c.add_stream('libx264',rate=rate)
        stream.width,stream.height=wh
        stream.pix_fmt='yuv420p'
        stream.options={'preset':'ultrafast','threads':'2'}
        for i in range(5):
            f=av.VideoFrame(*wh,'yuv420p')
            for j,plane in enumerate(f.planes):plane.update(bytes([20+i if j==0 else 128])*plane.buffer_size)
            f.pts=i;f.time_base=1/rate
            for packet in stream.encode(f):c.mux(packet)
        for packet in stream.encode():c.mux(packet)
with tempfile.TemporaryDirectory() as td:
    dest=Path(td)/'synthetic.mov'
    for wh,fps in profiles.items():
        fixture(dest,wh,fps)
        assert clip(dest)['decoded']==5
    for wh,fps in [((3840,2160),Fraction(25)),((3216,2160),Fraction(30))]:
        fixture(dest,wh,fps)
        try:clip(dest)
        except ValueError:pass
        else:raise AssertionError('wrong dimensions/rate accepted')
data=bytearray(32+4096*32)
struct.pack_into('<4s5I',data,0,b'WLS1',3,4097,4096,32,2)
struct.pack_into('<IHH5B8xHH',data,32,4097,2,24,129,0,0,12,33,308,3174)
info=spi(data)
assert info['mode_packets']==[dict(index=4097,segment=2,start=308,lines=3174)] and info['missing']==4095
print('PASS synthetic files: both expected formats, wrong dimensions, wrong rate, WLS1 rollover')
