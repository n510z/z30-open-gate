"""Create only a new, local, FAT32 card image. Populate 8.3 files and read back."""
from pathlib import Path
import struct as st,sys,hashlib,json
import create_sd
lab=Path(__file__).resolve().parent
def make(out,source):
    assert out.parent==lab and out.suffix=='.img'
    info=create_sd.create(out)
    base=2048+32
    nf=info['fat_sectors']
    data=(base+2*nf)*512
    size=info['cluster_kib']*1024
    fat=bytearray(nf*512)
    st.pack_into('<II',fat,0,0x0ffffff8,0xffffffff)
    cursor=2
    records={}
    def alloc(length):
        nonlocal cursor
        n=max(1,(length+size-1)//size)
        start=cursor;cursor+=n
        assert cursor<=info['clusters']+2
        for i in range(start,cursor):
            st.pack_into('<I',fat,4*i,i+1 if i<cursor-1 else 0x0fffffff)
        return start
    def entry(n,c,sz,attr):
        b=bytearray(32)
        if n in ['.','..']:name=n.ljust(11)
        else:
            p,_,e=n.upper().partition('.')
            if len(p)>8 or len(e)>3:
                assert n in ('WL.PATCH','WL-LOADER.JSON')
                alias={'WL.PATCH':'WL~1.PAT','WL-LOADER.JSON':'WL-LO~1.JSO'}[n]
                short=entry(alias,c,sz,attr)
                chk=0
                for x in short[:11]:chk=(((chk&1)<<7)+(chk>>1)+x)&255
                raw=n.encode('utf-16le')
                count=(len(n)+12)//13
                if len(n)%13:raw+=b'\0\0'
                raw=raw.ljust(count*26,b'\xff')
                slots=bytearray()
                for k in range(count,0,-1):
                    chunk=raw[(k-1)*26:k*26]
                    slots+=bytes([k|(64 if k==count else 0)])+chunk[:10]+bytes([15,0,chk])+chunk[10:22]+bytes(2)+chunk[22:]
                return slots+short
            assert len(p)<=8 and len(e)<=3 and '.' not in e
            name=p.ljust(8)+e.ljust(3)
        b[:11]=name.encode('ascii');b[11]=attr
        st.pack_into('<H',b,20,c>>16)
        st.pack_into('<HI',b,26,c&65535,sz)
        return b
    def store(c,blob):
        f.seek(data+size*(c-2));f.write(blob)
    def directory(p,parent):
        kids=sorted(x for x in p.iterdir() if not x.name.startswith('.'))
        c=alloc((len(kids)+3)*32)
        rows=bytearray(entry('.',c,0,16)+entry('..',parent if parent!=2 else 0,0,16)) if parent else bytearray(b'Z30 LAB    '+bytes([8])+bytes(20))
        for x in kids:
            if x.is_dir(): rows+=entry(x.name,directory(x,c),0,16)
            else:
                blob=x.read_bytes();k=alloc(len(blob))
                rows+=entry(x.name,k,len(blob),32);store(k,blob)
                records[x.relative_to(source).as_posix()]=(k,len(blob),hashlib.sha256(blob).hexdigest())
        assert len(rows)<=size
        store(c,rows);return c
    with out.open('r+b') as f:
        assert directory(source,0)==2
        for rel in (0,6):
            f.seek((2048+rel)*512+71);f.write(b'Z30 LAB    ')
            f.seek((2049+rel)*512+488);f.write(st.pack('<II',info['clusters']-cursor+2,cursor))
        for offset in (base,base+nf):f.seek(offset*512);f.write(fat)
        for path,(c,n,h) in records.items():
            f.seek(data+size*(c-2))
            if hashlib.sha256(f.read(n)).hexdigest()!=h:raise ValueError(path)
    info['records']=records
    out.with_suffix('.json').write_text(json.dumps(info,indent=2))
    print('CARD',len(records),'FAT32',out)
if __name__=='__main__': make(lab/sys.argv[1],Path(sys.argv[2]))
