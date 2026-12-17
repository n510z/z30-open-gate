"""Rebuild OG CHECK 1.1 and optionally replay all 17 cases on the PC. No SD output."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REF = json.loads((HERE / "evidence.json").read_bytes())
STOCK = "1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a"


def check(path, expected):
    if not path.is_file():
        raise SystemExit(f"Missing {path.name}")
    with path.open("rb") as src:
        actual = hashlib.file_digest(src, "sha256").hexdigest()
    if actual != expected:
        raise SystemExit(f"{path.name} SHA-256 mismatch: {actual}, expected {expected}")


def test_pattern():
    import testrom
    packed = bytearray()
    for value, group in itertools.groupby(testrom.build()):
        count = sum(1 for _ in group)
        while count:
            n = min(count, 255)
            packed.extend((n, value))
            count -= n
    return packed


def run():
    if sys.flags.optimize or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, default=ROOT/"private/wl-082")
    parser.add_argument("--stock", type=Path, help="Z_30_0120.bin for full ARM simulation")
    args = parser.parse_args()
    sdk = args.sdk.resolve()
    def git(*argv):
        return subprocess.check_output(["git","-C",sdk,*argv],text=True).strip()
    if not (sdk/".git").exists() or git("rev-parse","HEAD") != REF["sdk"] or git("status","--porcelain"):
        raise SystemExit("Expected clean Wonder Lantern v0.8.2 in private/wl-082 or --sdk")
    check(HERE/"ogcheck.c", REF["source_sha256"])
    if args.stock:
        check(args.stock, STOCK)
    if not shutil.which("arm-none-eabi-gcc"):
        raise SystemExit("Put arm-none-eabi-gcc on PATH")
    os.environ["Z30SDK"] = str(sdk)
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(sdk/"src"), str(sdk), str(sdk/"tools"), str(ROOT/"lab/port")]
    import build_mod
    from z30_extensions import mod_set, card
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        app = work/"OGCHECK.PAT"
        _, data, report = build_mod.compile_mod([HERE/"ogcheck.c"])
        assert not report.get("hooks")
        app.write_bytes(data)
        check(app, REF["app_sha256"])
        assert mod_set.load(str(app)).describe()["mod_id"]=="n510z.ogcheck"
        print("PASS OG CHECK 1.1 exact build, no hooks", flush=True)
        if not args.stock:
            return
        kit = work/"trial"
        mods = []
        for name in ("guides.c","port/snake.c","port/level.c","port/dendy.c"):
            path = ROOT/"lab"/name
            _, data, _ = build_mod.compile_mod([path])
            dst = work/(path.stem.upper()+".PAT")
            dst.write_bytes(data)
            check(dst, REF["test3_sha256"]["Z30/MODS/"+dst.name])
            mods.append(str(dst))
        card.write_kit(args.stock.resolve(), "photo-lut", kit, menu_tab=True,
                       build_tag="N510Z TEST 1", core_api=True, mods=mods, fat32_compat=True)
        (kit/"Z30/MODS/TEST.RLE").write_bytes(test_pattern())
        for name, expected in REF["test3_sha256"].items():
            if name.endswith("/OGCHECK.PAT"):
                assert REF["app_sha256"]==expected
            elif name.endswith("/MODS.LST"):
                assert hashlib.sha256((kit/name).read_bytes()+b"OGCHECK.PAT\r\n").hexdigest()==expected
            else:
                check(kit/name,expected)
        print("PASS TEST 3 loader, core, module set and test pattern",flush=True)
        failed = []
        for case, golden in REF["simulated_cfg_hex"].items():
            assert case.isascii() and case.replace("-","").isalnum()
            # A new process isolates each simulated boot and its SDK state.
            result = subprocess.run([sys.executable, "-B", HERE/"bench.py", case],cwd=work,
                                    capture_output=True,text=True)
            log = work/"reports"/(case+".CFG")
            if result.returncode or not log.exists() or log.read_bytes().hex()!=golden:
                print("FAIL",case,result.stdout[-500:],result.stderr[-800:])
                failed.append(case)
            else:
                print("PASS",case,flush=True)
        if failed:
            raise SystemExit(f"Failed cases: {failed}")
        print("PASS 17 simulated ARM runs matched. No device tested.")


if __name__=="__main__":
    run()
