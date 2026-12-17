"""PC lab only. Inject all 24 unmodified Z50 S112 mode records into the ARM model."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile


def table(path):
    data=path.read_bytes()
    if path.suffix.lower()==".json":
        rows=json.loads(data)["modes"]
        assert [r["mode"] for r in rows]==list(range(24))
        data=b"".join(struct.pack("<40H",*r["halfwords"]) for r in rows)
    if len(data)!=1920 or hashlib.sha256(data).hexdigest()!="643ac2f004ce4a2ac992d0981faea20123b6d54edb5c9d132bb78499d5b1a958":
        raise ValueError("Expected measured Z50 S112 or identical S22 mode records")
    return data


def main():
    if sys.flags.optimize:raise RuntimeError("Assertions required")
    base=Path(__file__).resolve().parent
    lab=base.parent
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table",type=Path,default=base/"sensor-modes-s22.json")
    parser.add_argument("--run",choices=["direct","model"],help="full lab only, default checks the input only")
    parser.add_argument("--order",choices=["1","2"],default="1")
    args=parser.parse_args()
    data=table(args.table)
    for idx,h in [(12,2),(13,3174),(20,2),(21,3728)]:
        fields=struct.unpack_from("<5H",data,idx*80+16)
        assert fields[4]==h
        print("Z50 row",idx,fields)
    if not args.run:
        print("PASS Z50 S22 equals S112, 24 records. No Z30 measurements.")
        return
    output=base/"runs"/args.run
    output.mkdir(parents=True,exist_ok=True)
    # Isolate outputs and leave the R22 fixtures unchanged.
    with tempfile.TemporaryDirectory(dir=lab,prefix="temp-s112-") as tmp:
        d=Path(tmp)
        for src in (lab/"bench29").glob("*.py"):
            s=src.read_text("utf8").replace("r22","r23")
            if src.name=="fixture.py":
                s=s[:s.index("def geometry():")]+"""def geometry():
    return {0x8d0:(Path(__file__).parent/'s112.dat').read_bytes(),
            0x5340:struct.pack('<4H',56,186,5600,3174),0x534c:struct.pack('<H',186)}
"""+s[s.index("def provision():"):]
            if src.name=="pipeline.py":
                s=s.replace("here29.parent/'bench29'","here29")
                s=s.replace("mux.out=here29/f'boot-", "mux.out=Path("+repr(str(output))+")/f'boot-")
                # Each inactive descriptor precedes one active descriptor on the S112 table.
                s=s.replace("[h for h in heights for _ in range(2)]","[x for h in heights for x in (2,h)]")
                s=s.replace("provision()", """provision()
import os
requests=[]
def submit_calibration():
    requests.append([g(0),g(1)])
hook(0x101402f2,submit_calibration)
if os.environ['S112_RUN']=='model':
    # Model only the missing third bank and lookup. Its contents are NOT calibration.
    assert getw(0xc18e4fec+28)[0]==0
    u.mem_map(0x57000000,0x200000)
    put(0xc18e4fec+28,0x57000000)
    put(0x57000000,8)
    u.mem_write(q.image+0xf0108,bytes([7]))""")
                s=s.replace("    record=start(1+start_profile)", """    try:
        record=start(1+start_profile)
    except AssertionError:
        print('cold statuses', [b['statuses'] for b in q.cold_log], 'requests',requests)
        raise""")
                s=s.replace("report=dict(module=", """assert requests and all(v==[0x57000040,16] for v in requests)
unchanged()
report=dict(s112_requests=requests,module=""")
            (d/src.name).write_text(s,"utf8")
        (d/"s112.dat").write_bytes(data)
        sys.exit(subprocess.run([sys.executable,"-B","-u",d/"pipeline.py","r23",args.order],
                    cwd=lab,env=dict(os.environ,PYTHONHASHSEED="0",S112_RUN=args.run)).returncode)

if __name__=="__main__":main()
