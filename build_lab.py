"""Build the Z30 R23 PC firmware model. No camera I/O or SD deployment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
REV = "7f42b91b0904a80b478c8706805500ebcaa93b0f"
STOCK = "1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a"
YA = "9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139"

def sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()

def check(path, expected):
    if not path.is_file() or sha(path) != expected:
        raise SystemExit(f"Missing or mismatched {path.name}, expected SHA-256 {expected}")

def main():
    if sys.flags.optimize or os.getenv("PYTHONOPTIMIZE"):
        raise SystemExit("Run without -O")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stock", type=Path, default=ROOT/"private/Z_30_0120.bin")
    p.add_argument("--ya", type=Path, default=ROOT/"private/EG1630YA.BIN")
    p.add_argument("--sdk", type=Path, default=ROOT/"private/sdk")
    p.add_argument("--run", action="store_true", help="repeat both synthetic boot sequences")
    p.add_argument("--save", action="store_true", help="retain a private PC-only fixture archive")
    args = p.parse_args()
    check(args.stock, STOCK)
    check(args.ya, YA)
    sdk = args.sdk.resolve()
    if not (sdk/".git").exists():
        raise SystemExit("Missing SDK checkout. See BUILD.md")
    def git(*cmd):
        return subprocess.check_output(["git", "-C", sdk, *cmd], text=True).strip()
    if git("rev-parse", "HEAD") != REV or git("status", "--porcelain"):
        raise SystemExit("Use a clean Wonder Lantern Z30 checkout at " + REV)
    if not shutil.which("arm-none-eabi-gcc"):
        raise SystemExit("Put arm-none-eabi-gcc on PATH")
    env = dict(os.environ, Z30SDK=str(sdk), PYTHONHASHSEED="0", PYTHONUTF8="1")
    with tempfile.TemporaryDirectory() as tmp:
        lab = Path(tmp)/"lab"
        shutil.copytree(ROOT/"lab", lab, ignore=shutil.ignore_patterns("runs", "__pycache__", "core-out", "local.inc", "temp-s112-*", "Z30-*"))
        shutil.copyfile(args.stock, lab/"Z_30_0120.bin")
        ya = lab.parent/"test/out-YA/EG1630YA.BIN"
        ya.parent.mkdir(parents=True)
        shutil.copyfile(args.ya, ya)
        def run(*cmd):
            subprocess.run([sys.executable, "-B", "-u", *cmd], cwd=lab, env=env, check=True)
        expected = json.loads((lab/"r23/build.json").read_bytes())
        run("port/resident_lab.py")
        run("r22/core.py")
        run("r23/build.py")
        actual = json.loads((lab/"r23/build.json").read_bytes())
        assert actual == expected, "R23 module, core, ROM or sites changed"
        kit = lab/"Z30-R23"
        for name, key in [("EG209020.BIN", "rom"), ("Z30/WL.PATCH", "core"), ("Z30/MODS/OG.PAT", "module")]:
            check(kit/name, expected[key])
        print("PASS resident, core, five modules and 44 sites", flush=True)
        if args.run:
            # The original exercise used Windows separators for the virtual FAT drive.
            script = lab/"r23/exercise.py"
            text = script.read_text("utf8").replace("str(p.relative_to(kit))",
                    "p.relative_to(kit).as_posix().replace('/', chr(92))")
            script.write_text(text, "utf8")
            for order in ("1", "2"):
                # This control must fail at the missing table, never for another reason.
                direct = subprocess.run([sys.executable, "-B", "-u", "bench30/s112.py",
                                         "--run", "direct", "--order", order], cwd=lab,
                                        env=env, capture_output=True, text=True)
                marker = "cold statuses [[0, 0, 1]] requests []"
                if (direct.returncode != 1 or marker not in direct.stdout.splitlines()
                        or not direct.stderr.rstrip().endswith("AssertionError")):
                    raise RuntimeError(direct.stdout + direct.stderr)
                print("PASS direct control", order, marker, flush=True)
                run("bench30/s112.py", "--run", "model", "--order", order)
                golden = ROOT/"lab/bench30"/("boot-"+order)
                output = lab/"bench30/runs/model"/golden.name
                for sample in golden.iterdir():
                    target = output/sample.name
                    if sample.suffix == ".json":
                        assert json.loads(target.read_bytes()) == json.loads(sample.read_bytes()), sample
                    elif sample.suffix == ".mov":
                        check(target, sha(sample))
                print("PASS regenerated synthetic boot", order, flush=True)
        if args.save:
            parent = ROOT/".local"
            parent.mkdir(exist_ok=True)
            out = Path(tempfile.mkdtemp(dir=parent, prefix="r23-"))/"R23-PC-ONLY.zip"
            with zipfile.ZipFile(out, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=2) as z:
                z.writestr("README.txt", "Offline fixtures only. Never install on a camera or copy to SD. Keep private.\n")
                z.write(lab/"r23/build.json", "build.json")
                for f in sorted(kit.rglob("*")):
                    if f.is_file():
                        z.write(f, "model/"+f.relative_to(kit).as_posix()+".fixture")
            with zipfile.ZipFile(out) as z:
                assert z.testzip() is None
            print("Private offline model", out)
        print("PASS R23 PC build. No physical camera test.")
if __name__ == "__main__":
    main()
