from probe_mod import *
kit=base/'Z30-R3'
files={}
if 'disk' in sys.argv:
    records={}
    for name,b in cardfiles(base/'r3-final.img'):
        records[name]=hashlib.sha256(b).hexdigest()
        assert records[name]==hashlib.sha256((kit/name).read_bytes()).hexdigest()
        if not name.endswith('.YF4'):files['A:\\'+name.replace('/','\\')]=b
    assert set(records)=={p.relative_to(kit).as_posix() for p in (kit/'Z30').rglob('*') if p.is_file()}
    (base/'port/r3-fat.json').write_text(json.dumps(records,indent=2))
else:
    files={'A:\\'+str(p.relative_to(kit)):p.read_bytes() for p in (kit/'Z30').rglob('*') if p.is_file() and p.suffix!='.YF4'}
run(kit,files,base/'port/r3')
assert len(pages)==len(draws)==4

