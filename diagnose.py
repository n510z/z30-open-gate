"""Test and save R23 host results and archived evidence. No device communication."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

# Preserve bilingual output in redirected Windows terminals as well as the report files.
if hasattr(sys.stdout,"reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8",errors="replace")
if sys.flags.optimize:
    raise SystemExit("Run without -O")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--full", action="store_true", help="include ARM, Stock and video checks")
parser.add_argument("--luts", type=Path, help="optional folder containing Z30/LUT and alternate/replace-slot-16")
parser.add_argument("--cmos", type=Path, help="optional local WLC1 v2 file, read only")
args = parser.parse_args()
root = Path(__file__).resolve().parent
base = root / "lab"
dest = root / ".local/reports"
dest.mkdir(exist_ok=True,parents=True)
now = datetime.now(timezone.utc)
out = Path(tempfile.mkdtemp(prefix=now.strftime("%Y%m%d-%H%M%SZ-"),dir=dest))
summary = ["Z30 R23 / PC ONLY / Только стенд", "No camera connected or tested / Камера не проверена"]
report = dict(utc=now.isoformat(),platform=sys.platform,physical_camera="NOT TESTED",
              full=args.full,checks={},reference={},captures=[],plans=[],lut_tests=[])
print(out)

def run(name, script, *flags):
    proc = subprocess.run([sys.executable, "-B",root / script,*flags], cwd=root,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    lines = proc.stdout.decode("utf8","replace").splitlines()
    report["checks"][name] = dict(exit=proc.returncode,output=lines)
    summary.extend([name,*lines])
    if proc.returncode:
        raise RuntimeError(name+" failed")
    return lines

def load(name):
    return json.loads((base/name).read_bytes())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def diagnose():
    flags = ["--arm","--stock"] if args.full else []
    lines = run("Host build and replay","build.py",*flags)
    run("C1.20 selector archive", "tests/bank.py")
    keys = "mode w h num den stride plane slot resize_w resize_h crop_w crop_h pyr1 pyr2 flags running enabled clip spi_lines spi_start opens closes".split()
    for line in lines:
        if line.startswith("PLAN "):
            report["plans"].append(dict(zip(keys,map(int,line.split()[1:]),strict=True)))
    assert [p["mode"] for p in report["plans"]] == [0,1,2]
    if args.full:
        run("Video","verify.py","--video")
    else:
        summary.append("SKIP ARM Stock and video decode / ARM Stock и декодирование пропущены")
    if args.cmos:
        run("WLC1 geometry","lab/port/check_cmos.py",args.cmos.resolve())
    else:
        summary.append("SKIP WLC1 file / Нет входного файла WLC1")
    for name, expected in load("references.json").items():
        p = base/name
        assert digest(p)==expected,name
        report["reference"][name]=load(name)
    summary.append("LUTTEST / Archived ARM results / Архив ARM")
    looks,tests=load("looks.json"),load("arm-luts.json")
    assert len(looks)==17 and len(tests)==34
    for i,look in enumerate(looks):
        pair=tests[2*i:2*i+2]
        assert [item["format"] for item in pair]==["NV16","NV12"]
        assert all((item["slot"],item["title"])==(look["slot"],look["title"]) for item in pair)
        assert look["number"]==i+1 and look["slot"]==min(16,i+1)
        match="SKIP"
        if args.luts:
            sub="Z30/LUT" if i<16 else "alternate/replace-slot-16"
            path=args.luts/sub/("LUT%02d.YF4"%look["slot"])
            match="OK" if path.is_file() and digest(path)==look["sha256"] else "FAIL"
        report["lut_tests"].append(dict(look=look,arm_archive=pair,input_file=match))
        summary.append(f"{i+1:02d} slot {look['slot']:02d} {look['title']} NV16/NV12 archive OK, YF4 {match}")
    summary.append("Trace replay / Сохранённые трассы")
    for boot in [1,2]:
        data=load(f"bench30/boot-{boot}/capture.json")
        report["captures"].append(data)
        for cycle in data["cycles"]:
            mode=cycle["profile"]
            p=report["plans"][mode]
            assert cycle["frames"]==len(cycle["jobs"])
            assert data["clips"][data["cycles"].index(cycle)]["ring"][2]==p["slot"]
            summary.append(f"boot {boot}, {p['w']}x{p['h']} {p['num']}/{p['den']}, frames {cycle['frames']}")
            for key in ("during","after"):
                summary.append(key+" "+" ".join(f"{k}={v}" for k,v in cycle[key].items()))
    if any(t["input_file"]=="FAIL" for t in report["lut_tests"]):
        raise ValueError("LUT input missing or different")
    summary.append("PASS requested checks / Запрошенные проверки пройдены")

try:
    diagnose()
    report["result"]="PASS"
except Exception as error:
    report.update(result="FAIL",error=str(error))
    summary.append("FAIL "+str(error))
    raise
finally:
    (out/"Z30TEST.JSON").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
    (out/"LUTTEST.TXT").write_text("\n".join(summary)+"\n","utf8")
    print(summary[-1])
