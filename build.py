"""Build host tests from source and optionally compile ARM objects. No ROM inputs."""
import argparse
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile

if sys.flags.optimize:
    raise SystemExit("Unset PYTHONOPTIMIZE and run without -O")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--arm", action="store_true", help="compile five Cortex-A7 objects as well")
parser.add_argument("--stock", action="store_true", help="run a Stock ARM probe (Arm GCC + unicorn)")
args = parser.parse_args()
root = Path(__file__).resolve().parent
lab = root / "lab"
sdk = lab / "sdk-include"
og = lab / "r23/og.c"
cc = os.getenv("CC") or shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
if not cc:
    raise SystemExit("Install GCC or Clang and add it to PATH, or set CC to the compiler path.")

# Compile unmodified og.c against dummy hook signatures and zero-filled sensor tables.
# Real tables are deliberately absent. Do not link or load these objects.
with tempfile.TemporaryDirectory() as temp:
    d = Path(temp)
    shutil.copyfile(og, d / "og.c")
    names = re.findall(r"\bADD\((\w+),", og.read_text("utf8"))
    names = [n for n in names if n != "name"]
    names.extend(re.findall(r"&h_(\w+)", og.read_text("utf8")))
    sites = json.loads((lab / "r23/build.json").read_bytes())["sites"]
    assert len(set(names)) == len(sites) == 44, names
    hdr = [f"WL_HOOK(h_{name},0,8,0);" for name in sorted(set(names))]
    for name in ("t1_preview", "t2_preview", "t1_30", "t2_30"):
        hdr.append("static const uint8_t %s[%d]={0};" % (name, 376 if name.startswith("t1") else 148))
    (d / "local.inc").write_text("\n".join(hdr), "ascii")
    # ARM module metadata lives in ELF sections. Host-only tests include these
    # headers too, but Mach-O does not accept the ELF section names. Strip just
    # that attribute from disposable host headers, never from ARM builds.
    host_sdk = d / "host-sdk"
    host_sdk.mkdir()
    for header in sdk.glob("*.h"):
        text = re.sub(r'section\("\.wl_[a-z_]+"\),\s*', "", header.read_text("utf8"))
        (host_sdk / header.name).write_text(text, "utf8")
    for test in [lab / "guide_test.c", root / "tests/profiles.c", root / "tests/diagnostic.c", root / "tests/card.c"]:
        exe = d / (test.stem + (".exe" if os.name == "nt" else ""))
        subprocess.run([cc, "-std=c11", "-Wno-int-to-pointer-cast", "-Wno-pointer-to-int-cast",
                        "-I", host_sdk, "-I", d, test, "-o", exe], check=True)
        subprocess.run([exe], check=True)
    if args.stock:
        sys.path.insert(0, str(root / "tests"))
        import stock
        stock.run(d, sdk)
    if args.arm:
        dest = root / ".local/arm-objects"
        dest.mkdir(exist_ok=True, parents=True)
        for src in [d / "og.c", lab / "guides.c", root / "diag/menu.c", *(lab / "port" / f"{n}.c" for n in ("level","snake","dendy"))]:
            subprocess.run(["arm-none-eabi-gcc", "-mcpu=cortex-a7", "-mthumb", "-Os", "-ffreestanding",
                            "-I", sdk, "-c", src, "-o", dest / (src.stem + ".o")], check=True)
        print("PASS six ARM objects with dummy Open Gate inputs (compile test only)")
subprocess.run([sys.executable, "-B", root / "verify.py"], check=True)
