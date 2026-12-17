"""Offline comparison. The built-in test uses simulated calibration, never camera data from a log."""
from pathlib import Path
import argparse
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "sensor-modes-s22.json"
if not REFERENCE.exists():
    REFERENCE = HERE.parent / "lab/bench30/sensor-modes-s22.json"
SHA = "643ac2f004ce4a2ac992d0981faea20123b6d54edb5c9d132bb78499d5b1a958"
BLOCK = 0x5860
N = 32 + 1920 + 8*BLOCK
TAGS = ("0_2", "1", "3", "4_9", "5", "6", "7", "8")
ROWS = {12:[5656,12,0,0,2], 13:[5656,5600,56,186,3174],
        20:[5656,12,0,0,2], 21:[5656,5600,56,190,3728]}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def encode_rows(obj):
    records = obj["modes"]
    require(len(records)==24, "Expected 24 normalized rows")
    buf = bytearray()
    for idx, record in enumerate(records):
        values = record["halfwords"]
        require(type(record["mode"]) is int and record["mode"]==idx, "Mode order")
        require(len(values)==40 and all(type(v) is int and 0<=v<=65535 for v in values), "Expected 40 u16 values")
        buf.extend(struct.pack("<40H", *values))
    return bytes(buf)

def checksum(body):
    c = 0
    for b in body:
        c = ((c ^ b) * 16777619) & 0xffffffff
    return c

def read_log(data):
    require(len(data)==N, "Unexpected size. Use only Z50 SNS1 or SNP1 logs")
    magic, size, rows, width, count, stride, total, flag = struct.unpack_from("<4s7I", data)
    require((magic,flag) in [(b"SNS1",0),(b"SNP1",2)], "Header or read count")
    require((size,rows,width,count,stride)==(N,24,80,8,BLOCK), "Layout")
    require(checksum(data[32:])==total, "Checksum mismatch")
    return data[32:1952], data[1952:]

def read_file(path):
    if path.suffix.lower()==".json":
        return encode_rows(json.loads(path.read_bytes())), None
    require(path.stat().st_size==N, "Expected a Z50 log or normalized JSON. WLC1 is separate")
    return read_log(path.read_bytes())

def differences(left, right):
    a, x = left
    b, y = right
    rows = [i for i in range(24) if a[80*i:80*i+80]!=b[80*i:80*i+80]]
    changed = None
    if x is not None and y is not None:
        changed = [tag for i,tag in enumerate(TAGS) if x[i*BLOCK:(i+1)*BLOCK]!=y[i*BLOCK:(i+1)*BLOCK]]
    return {"mode_rows_changed":rows, "calibration_blocks_changed":changed}

def simulate(magic, body):
    return struct.pack("<4s7I",magic,N,24,80,8,BLOCK,checksum(body),2 if magic==b"SNP1" else 0)+body

def self_test(base):
    require(hashlib.sha256(base).hexdigest()==SHA, "S22 reference hash")
    for i, expected in ROWS.items():
        fields = list(struct.unpack_from("<5H", base, 80*i+16))
        require(fields==expected, "Row "+str(i))
        print("S22",i,fields)
    body = base + bytes(range(256))*(BLOCK*8//256)
    older = read_log(simulate(b"SNS1",body))
    new = simulate(b"SNP1",body)
    require(differences(older,read_log(new))==dict(mode_rows_changed=[],calibration_blocks_changed=[]),"round trip")
    for invalid in (new[:-1],new+b"x",b"WLC1"+new[4:],new[:28]+bytes(4)+new[32:],
                    new[:8]+bytes(4)+new[12:],new[:-1]+bytes([new[-1]^1])):
        try:
            read_log(invalid)
        except ValueError:
            continue
        raise ValueError("Accepted a corrupt fixture")
    altered = bytearray(body)
    altered[13*80+24] ^= 1
    altered[-1] ^= 1
    delta = differences(older,read_log(simulate(b"SNP1",bytes(altered))))
    require(delta==dict(mode_rows_changed=[13],calibration_blocks_changed=["8"]), "Difference location")
    print("PASS 24 measured mode records, synthetic calibration, 6 malformed inputs and 2 localized changes")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files",nargs="*",type=Path)
    a = p.parse_args()
    if len(a.files)>2:
        p.error("Use zero, one or two files")
    try:
        base = read_file(REFERENCE)
        self_test(base[0])
        if a.files:
            one = read_file(a.files[0])
            other = read_file(a.files[1]) if len(a.files)==2 else base
            print(json.dumps(differences(one,other),indent=2))
    except (ValueError,KeyError,TypeError,OSError,struct.error) as exc:
        p.error(str(exc))

if __name__=="__main__":
    main()
