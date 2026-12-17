"""Z30 C1.20 vs Z50 C2.60 / YA. Offline comparison of native helpers.
Run with path to decoded stock Z50 EG. No attached device or image edits."""
from lookup30 import *
from pathlib import Path
import json
stock=files['Z30'].read_bytes()
r3=(root/'Z30-R3/EG209020.BIN').read_bytes()
assert sha(stock)==expected[0] and sha(r3)==expected[2]
def part(b,p,n):
    assert base<=p<=base+len(b)-n
    return b[p-base:p-base+n]
def words(b,p,n):return struct.unpack('<%dI'%n,part(b,p,n*4))
def pool(b,ptr,idx):
    p=words(b,ptr+4*idx,1)[0]
    kind,length,slot,count,addr,flags=words(b,p,6)
    return dict(index=idx,addr=hex(addr),end_exclusive=hex(addr+length),length=length,slot=slot,count_field=count,flags=hex(flags),kind=kind)
def slot(h):return (3984*(h+16+4)*3//2+1023)&~1023
def evaluate(b,is30):
    p=0x11572fc4 if is30 else 0x1136a118
    large=44 if is30 else 45
    pools=[pool(b,p,k) for k in [27,large,large+1]]
    # Corresponding native code, not an assumption that +offset matches.
    calls=[0x1013d7de,0x1013af94,0x1014688e,0x102ef402] if is30 else [0x1011e0cc,0x1011b8e6,0x101271c4,0x102c4eda]
    native=Native(b,is30)
    native.api.extend(calls)
    u=native.u
    def chain(arg,flag,active):
        if not is30:u.mem_write(0xd0395ec0,(b'OGT1' if active else bytes(4))*2)
        u.mem_write(stack,bytes(8))
        label=native.invoke(4,*arg,0)
        buf=bytearray(256);buf[0]=label;buf[0x8c]=flag
        u.mem_write(mem,bytes(buf));idx=native.invoke(5,mem,0)
        return [label,idx]
    paths={str(arg):[chain(arg,k,False) for k in [0,1]] for arg in [(5,0,2),(5,0,1),(0,0,0),(4,0,0)]}
    if b is ya:paths['YA OGT1']=[chain((5,0,2),k,True) for k in [0,1]]
    desc=[]
    for label in [0,1,2]:
        for skew in [0,31,511,512]:
            u.mem_write(mem,bytes(1024))
            u.mem_write(mem+4,struct.pack('<I',mem+256))
            u.mem_write(mem+256,struct.pack('<I',0x81000000+skew))
            u.mem_write(mem+512,bytes([label]))
            native.invoke(6,mem,mem+512,0,0)
            raw=bytes(u.mem_read(mem,104))
            desc.append(dict(label=label,skew=skew,geometry=struct.unpack_from('<4H',raw,30),planes=struct.unpack_from('<2I',raw,44),digest=sha(raw)))
    mux=[]
    # Synthetic byte patterns exercise valid and invalid option branches.
    # The arguments are NOT represented as working movie settings.
    for m in [0,1,2,3]:
        for j in [0,1]:
            u.mem_write(mem,bytes(0x1000));args=bytearray(256)
            struct.pack_into('<4I',args,0,11,22,33,44)
            args[0x18]=m;args[0x19]=j
            u.mem_write(mem+0x1000,bytes(args))
            ret=native.invoke(7,mem,mem+0x1000)
            ctx=bytes(u.mem_read(mem,4096))
            mux.append(dict(options=[m,j],rc=ret,context_sha=sha(ctx),value_at_428=struct.unpack_from('<I',ctx,0x428)[0],other_bytes=sha(ctx[:0x428]+ctx[0x42c:])))
    anchor=0x11572124 if is30 else 0x11369494
    pairs=list(struct.iter_unpack('<2H',part(b,anchor,0xb4)))
    geom={str(k):pairs.count(k) for k in [(3980,2240),(3976,2236),(3980,1120),(3984,2176)]}
    return dict(source=sha(b),functions=[hex(k) for k in calls],pools=pools,selector=paths,descriptors=desc,mux=mux,geometry_counts=geom)
res={k:evaluate(b,m) for k,b,m in [('Z50',z50,False),('Z30',stock,True),('R3',r3,True),('YA',ya,False)]}
a,b,r,y=res.values()
assert {k:v for k,v in b.items() if k!='source'}=={k:v for k,v in r.items() if k!='source'}
assert a['descriptors']==b['descriptors']
for l,h in zip(a['mux'],b['mux']):
    assert (l['rc'],l['other_bytes'])==(h['rc'],h['other_bytes'])
    if l['rc']==0:assert l['value_at_428']-h['value_at_428']==16
    else:assert l==h
assert a['geometry_counts']==dict(zip(a['geometry_counts'],[8,8,5,2]))
assert b['geometry_counts']==dict(zip(b['geometry_counts'],[8,8,5,0]))
assert a['pools'][0]==b['pools'][0]
assert a['selector']['(5, 0, 2)']==[[5,13],[5,12]]
assert b['selector']['(5, 0, 2)']==[[6,13],[6,12]]
assert y['selector']['YA OGT1']==[[5,21],[5,20]]
for item in [a,b]:
    p=item['pools'][1]
    assert p['length']==p['slot']*p['count_field'] and p['count_field']==30
assert a['pools'][1]['length']==b['pools'][1]['length']
assert int(a['pools'][1]['addr'],16)-int(b['pools'][1]['addr'],16)==9*1024*1024
assert slot(2160)==0xc6cc00
sigs={}
for key,p,q,n in [('pyramid',0x11369084,0x11571cec,240),('UHD',0x106459cc,0x10713154,168),('TG',0x100d97bc,0x100c11a8,136)]:
    l=part(z50,p,n);other=part(stock,q,n)
    assert l==other==part(r3,q,n),key
    sigs[key]=dict(length=n,sha256=sha(l),Z50=hex(p),Z30=hex(q))
print('4K',a['descriptors'][8]['geometry'],'MUX', [f['rc'] for f in b['mux']])
print('21/23 geometry rows',a['geometry_counts'],b['geometry_counts'])
print('Z50 vs Z30 large pool',a['pools'][1],b['pools'][1])
print('C2 slot model',slot(2160),slot(2560),slot(2560)-slot(2160))
print('YA mux and descriptor equal to stock on these inputs',a['mux']==y['mux'],a['descriptors']==y['descriptors'])
result=dict(scope='ARM functions on synthetic inputs, no physical timing, actual MOV or REC transition. C2 model is conditional, not a Z30 hardware measurement.',results=res,identical=sigs,slot_model=dict(stock=slot(2160),C2_2560=slot(2560),delta=slot(2560)-slot(2160)))
def limit(p):return int(p['addr'],16)+p['length']
yp,yl=y['pools'][:2]
zl=b['pools'][1]
assert limit(yl)==int(yp['addr'],16) and yl['count_field']==24
cut=int(zl['addr'],16)+zl['slot']*yl['count_field']
assert cut+yp['length']<=limit(zl)
result['relative_layout_estimate']=dict(scope='Arithmetic only. Does not test all users or live allocations.',delta_bytes=int(yp['addr'],16)-cut,free_tail_if_same_slot_count=limit(zl)-cut,ya_pool27_bytes=yp['length'])
kit=root/'Z30-R3/Z30'
mods=[s.strip() for s in (kit/'MODS/MODS.LST').read_text().splitlines() if s.strip() and not s.startswith('#')]
assert mods==['GUIDES.PAT','SNAKE.PAT','LEVEL.PAT','DENDY.PAT']
menu=json.loads((root/'port/r3/report.json').read_bytes())
assert menu['mods']==len(mods)
result['R3_modules']=mods
xz=Path('../../z50-sd-mods/builds/sd-menu-xz/report/two-EG1630XZ.json')
result['Z50_XZ_reference_only']=json.loads(xz.read_bytes())
result['R3_marker_counts']={m.decode():sum(blob.count(m) for blob in [r3,(kit/'WL.PATCH').read_bytes()]+[(kit/'MODS'/name).read_bytes() for name in mods]) for m in [b'OGT1',b'OG 3840',b'OG 3216']}
print(result['relative_layout_estimate'],mods,result['R3_marker_counts'])
(root/'port/path-comparison.json').write_text(json.dumps(result,indent=2))
