from pathlib import Path
p=Path('sd30.py')
s=p.read_text().replace('size=4096',"size=info['cluster_kib']*1024").replace('            assert len(p)<=8',r"""            if len(p)>8 or len(e)>3:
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
            assert len(p)<=8""").replace('        store(c,rows);','        assert len(rows)<=size\n        store(c,rows);')
p.write_bytes(s.encode())
p=Path('assemble.py');p.write_bytes(p.read_text().replace("z30.img","z30-kit.img").replace("Path('z30.json')","Path('z30-kit.json')").encode())
