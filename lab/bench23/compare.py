"""Read-only comparison of WLC1 v2 with R18. No emulation, no file writes."""
from pathlib import Path
import sys,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'port'))
from check_cmos import verify
def expectations():
    for row in (12,13,20,21):
        y,h=(186,3174) if row<20 else (190,3728)
        yield 'row '+str(row),0x8e0+80*row,(5656,5600,56,y,h)
    yield 'capture',0x5340,(56,186,5600,3174)
    yield 'aux y',0x534c,(186,)
def compare(data):
    verify(data)
    drive=memoryview(data)[0x190:]
    errors=[]
    for name,offset,fields in expectations():
        observed=struct.unpack_from('<'+'H'*len(fields),drive,offset)
        print(name,hex(offset),'observed',observed,'R18',fields)
        if observed!=fields:errors.append(name)
    version=drive[0xe0014]==16
    # Compare just the bytes checked by valid_window(). Do not replay packets.
    cmd=drive[0xe24c0:0xe24c0+24]
    packet=(struct.unpack_from('<H',drive,0xe36c0)[0]==24 and
        bytes(cmd[:5])==bytes([129,0,0,12,33]) and struct.unpack_from('<HH',cmd,13)==(308,3174))
    if not version:errors.append('version byte')
    if not packet:errors.append('first packet signature')
    return errors
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Expected path to local WL-CMOS.BIN')
    path=Path(sys.argv[1])
    if path.stat().st_size!=0x168190:raise SystemExit('Unexpected WLC1 v2 size')
    try:err=compare(path.read_bytes())
    except ValueError as e:raise SystemExit('Rejected WLC1 v2: '+str(e))
    if err:raise SystemExit('R18 assumptions differ: '+', '.join(err))
    print('Selected fields agree. No identity, timing, signal or recording verification.')
