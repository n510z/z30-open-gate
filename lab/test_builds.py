from pathlib import Path
import hashlib,json,binascii,subprocess,sys
root=Path(__file__).parent
p=root/'nikon-z30-display.c'
s=p.read_text(encoding='utf8')
f=root/'session/tools/run.py'
r=f.read_text(encoding='utf8')
for tag in ['embedded','preview']:
    folder=root/tag
    b=(folder/'EG209020.BIN').read_bytes()
    h=hashlib.sha256(b).hexdigest()
    report=json.loads((folder/'EG209020.json').read_bytes())
    assert report['sha256']==h and len(b)==33939514 and not binascii.crc_hqx(b,0)
    assert report['source_sha256']=='8a99ced2d8220729ba067587b0624bf30c81757abc5d728768134b1c7fd457fa'
    if tag in r:continue
    s=s.replace('if (version) {',f'if (version && !strcmp(version,"{tag}")) expected="{h}";\n        else if (version) {{',1)
    r=r.replace('HOST_HASHES = {',"HOST_HASHES = {\n    '"+tag+"': (33939514, '"+h+"'),")
assert '171c4a48e817' in s and '7413ca700b98' in s
if p.read_text()!=s:p.write_bytes(s.encode())
f.write_bytes(r.encode())
q=root/'run30.py'
t=q.read_text()
if 'version=sys.argv' not in t:
    t=t.replace("s=ds.Session(tag,firmware_image=fw,sd_image=sd,", """version=sys.argv[3] if len(sys.argv)>3 else None
if version: fw=lab/version/'EG209020.BIN'
s=ds.Session(tag,firmware_image=fw,host_version=version,sd_image=sd,""")
    q.write_bytes(t.encode())
subprocess.run([sys.executable,'build_qemu.py'],check=True)
for tag in ['embedded','preview']:
    subprocess.run([sys.executable,'-B','run30.py','ya-mods.img',tag,tag],check=True)
