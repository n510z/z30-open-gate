from pathlib import Path
root=Path(__file__).resolve().parent
all_shapes=[]
for name in ('THIRDS','GOLD','FRAME','GRID01','TRIANGLE','DIAG','SPIRAL','SPIRALX','SPIRALY','SPIRALXY'):
    lines=(root/'trial/MODS/GUIDES'/(name+'.GDE')).read_text().splitlines()
    kind,col,*flags=lines[0].split('|')
    color=int(col,16)*256+220
    points=[list(map(int,l.split(','))) for l in lines[1:]]
    if flags:
        f=int(flags[0])
        points=[(1000-x if f&1 else x,1000-y if f&2 else y) for x,y in points]
        lines=[a+b for a,b in zip(points,points[1:])]
    else:lines=points
    items=[]
    for x0,y0,x1,y1 in lines:
        a,b,c,d=round(4+x0*.708),round(4+y0*.468),round(4+x1*.708),round(4+y1*.468)
        if (a==c or b==d) and not flags:
            items.append((min(a,c),min(b,d),abs(a-c)+2,abs(b-d)+2))
        else:
            n=max(1,round(max(abs(c-a),abs(b-d))/14))
            items.extend((round(a+(c-a)*i/n),round(b+(d-b)*i/n),3,3) for i in range(n))
            items.append((c,d,3,3))
    items=list(dict.fromkeys(items))
    assert len(items)<160 and all(0<=x<x+w<=720 and 0<=y<y+h<=480 for x,y,w,h in items)
    all_shapes.append((name,color,items))
print([(a,len(c)) for a,b,c in all_shapes])
out=['static const Box boxes[] = {']
ref=[]
offset=0
for name,col,items in all_shapes:
    out.append('/* '+name+' */')
    out+=['{%d,%d,%d,%d},'%i for i in items]
    ref.append('{%d,%d,0x%08Xu},'%(offset,len(items),col))
    offset+=len(items)
(root/'shapes.inc').write_text('\n'.join(out+['};','static const Shape shapes[] = {']+ref+['};','']))
