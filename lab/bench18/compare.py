"""Local, memory-only comparison. No device I/O or copies of calibration data.
python compare.py [--dump <local WL-CMOS.BIN>]
Without --dump, exercise the parser and ARM path with synthetic data.
"""
from pathlib import Path
import sys,json,struct,argparse,hashlib
import sequence as seq
from session import *
import startup as q
from check_cmos import verify as check_header
def unpack_dump(blob):
    check_header(blob)
    def part(offset,n):
        return blob[seq.HEADER+offset:seq.HEADER+offset+n]
    seq.require(part(0xe0014,1)==bytes([16]),'driver header mismatch')
    raw=part(seq.DATA,seq.BYTES)
    lens=part(seq.LENGTHS,70)
    seq.decode(raw,lens)
    idx=call(0x1013ade4,6)
    seq.require(idx==3,'unexpected type 6 timing index')
    offset=0xe0180+idx*64+16
    timing=part(offset,16)
    seq.require(struct.unpack_from('<H',timing,2)[0]>0,'unknown line duration')
    return raw,lens,offset,timing
def synthetic():
    hdr=bytearray(seq.HEADER)
    buf=bytearray(0x168000)
    buf[0xe0014]=16
    raw,lens=seq.fixture(q.stock)
    buf[seq.DATA:seq.DATA+len(raw)]=raw
    buf[seq.LENGTHS:seq.LENGTHS+70]=lens
    struct.pack_into('<8H',buf,0xe0250,0,490,0,1,0,0,0,0)
    for pos,geom in [(0x5040,(56,190,5600,3728)),(0x5340,(56,186,5600,3174)),
                     (0x53c0,(56,28,5600,1058)),(0x54c0,(20,88,1864,1242))]:
        struct.pack_into('<4H',buf,pos,*geom)
    ptr=0xc8500000
    total=sum(v[0] for v in struct.iter_unpack('<I',buf))&0xffffffff
    struct.pack_into('<4s8I',hdr,0,b'WLC1',2,ptr,len(buf),total,0xc18e4fec,
                     0xc1880d2c+0x4c*28,0xc1880888+26*44,ptr)
    struct.pack_into('<I',hdr,0x54,ptr)
    struct.pack_into('<7I',hdr,0x140,76,0,ptr,len(buf),0,26,0)
    return bytes(hdr+buf)
def negative_tests(sample):
    def rejects(fn,*args):
        try:fn(*args)
        except ValueError:return
        raise AssertionError('bad fixture accepted')
    for pos in [0,4,16,0x54,seq.HEADER+seq.DATA]:
        bad=bytearray(sample);bad[pos]^=1
        rejects(unpack_dump,bytes(bad))
    raw,lens,_,_=unpack_dump(sample)
    for offset in (0,2,68):
        bad=bytearray(lens);bad[offset]^=1
        rejects(seq.decode,raw,bytes(bad))
    packets=seq.decode(raw,lens)
    packets[-1]=bytes(len(packets[-1]))
    rejects(seq.audit,packets,raw,lens,False)
def compare(blob):
    # Import only opaque packet bytes, packet lengths and a 16-byte numeric
    # timing entry. Never map the saved context, pointers or code from a file.
    raw,lens,offset,timing=unpack_dump(blob)
    assert hashlib.sha256((kit/'Z30/MODS/OG.PAT').read_bytes()).hexdigest()==build['module']
    line=struct.unpack_from('<H',timing,2)[0]
    observations=[]
    for v in (1,2):
        q.input_data(v+3,line=0)
        u.mem_write(q.image+offset,timing)
        u.mem_write(q.data,raw)
        u.mem_write(q.lengths,lens)
        menu.choose_profile(v)
        assert cfg(4-v) and getw(enabled)[0]==v
        q.timing.wire.clear();q.flow.clear()
        assert call(0x10117320,q.p)==0 and call(0x10117804,0)==0
        report=seq.audit(q.timing.wire,raw,lens,True)
        assert read(q.data,len(raw))==raw and read(q.lengths,len(lens))==lens
        assert read(q.image+offset,16)==timing
        rate=read(q.statep+0x5f,1)[0]
        assert rate==6-v and struct.unpack('<H',read(q.statep+0xa8,2))[0]==line
        count=getw(q.statep+0xa0)[0]
        period=call(0x1013ed5e,q.statep)
        assert period==count*line//72
        menu.reset_profile()
        q.timing.wire.clear()
        assert call(0x10117320,q.p)==0 and call(0x10117804,0)==0
        stock=seq.audit(q.timing.wire,raw,lens,False)
        assert read(q.data,len(raw))==raw and read(q.lengths,len(lens))==lens
        observations.append(dict(profile=v,rate=rate,line=line,count=count,period_us=period,
            count_at_least_3780=count>=3780,wide=report,stock=stock))
    return observations
if __name__=='__main__':
    if sys.flags.optimize:raise SystemExit('Run without -O')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dump',type=Path)
    args=cli.parse_args()
    if args.dump:
        seq.require(args.dump.is_file() and args.dump.stat().st_size==0x168190,'unexpected file length')
        sample=args.dump.read_bytes()
    else:
        sample=synthetic()
        negative_tests(sample)
    print(json.dumps(dict(input='local data' if args.dump else 'synthetic',
        proof='Isolated ARM calls only. Not a physical readout test.',results=compare(sample)),indent=2))
