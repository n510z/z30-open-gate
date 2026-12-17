"""Reproduce R22 core and R23 hashes with user-owned lab inputs. All generated files stay temporary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if sys.flags.optimize or os.getenv("PYTHONOPTIMIZE"):
    raise SystemExit("Run without optimization")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("inputs", type=Path, help="folder with Z_30_0120.bin, EG209020.BIN and EG1630YA.BIN")
parser.add_argument("sdk", type=Path, help="WonderLantern Z30 SDK checkout at 7f42b91b")
args = parser.parse_args()
lab = Path(__file__).resolve().parent / "lab"
expected = json.loads((lab / "r23/build.json").read_bytes())
sdk = args.sdk.resolve()
revision = subprocess.check_output(["git", "-C", sdk, "rev-parse", "HEAD"], text=True).strip()
if revision != "7f42b91b0904a80b478c8706805500ebcaa93b0f":
    raise SystemExit("Wrong SDK version")
env = dict(os.environ, Z30SDK=str(sdk), PYTHONHASHSEED="0", PYTHONUTF8="1")
with tempfile.TemporaryDirectory() as temp:
    work = Path(temp) / "lab"
    for name, sha, path in [
        ("Z_30_0120.bin", "1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a", work),
        ("EG209020.BIN", expected["rom"], work / "Z30-R4"),
        ("EG1630YA.BIN", "9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139", work.parent / "test/out-YA"),
    ]:
        path.mkdir(exist_ok=True, parents=True)
        source = args.inputs / name
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != sha:
            raise SystemExit(f"Missing or mismatched {name}, expected SHA-256 {sha}")
        shutil.copyfile(source, path / name)
    for rel in ["port/test_loader30.py", "r23/og.c", "r23/refs.py", "r23/edges.py", "r22/core.py"]:
        (work / rel).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(lab / rel, work / rel)
    # Run just the compilation section of the original script, stopping before kit packaging.
    script, marker, _ = (lab / "r23/build.py").read_text("utf8").partition("if not kit.exists():")
    assert marker and "build_mod.compile_mod" in script
    script += "print('module',sha(blob))\nassert sha(blob)==%r and report['hooks']==%r\n" % (expected["module"],expected["sites"])
    (work / "r23/compile_only.py").write_text(script, "utf8")
    for name in ("r22/core.py", "r23/compile_only.py"):
        subprocess.run([sys.executable, "-B", name], cwd=work, env=env, check=True)
    core = hashlib.sha256((work / "r22/core-out/Z30/WL.PATCH").read_bytes()).hexdigest()
    assert core == expected["core"], core
    print("PASS R22 core, R23 module and 44 sites. No card or firmware package exported.")
