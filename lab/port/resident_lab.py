"""Assemble the offline inputs for R23 in a disposable lab tree."""
import hashlib
import itertools
import json
from pathlib import Path
from test_loader30 import base, card
import build_mod
import testrom

old = base / "Z30-R4"
stock = base / "Z_30_0120.bin"
card.write_kit(stock, "photo-lut", old, loader_only=True, build_tag="12-17 app")
expected = json.loads((base / "r23/build.json").read_bytes())
assert hashlib.sha256((old / "EG209020.BIN").read_bytes()).hexdigest() == expected["rom"]
print("PASS C1.20 lab resident", expected["rom"], flush=True)
mods = old / "Z30/MODS"
mods.mkdir(exist_ok=True)
(old / "alternate").mkdir(exist_ok=True)
names = []
for source in ["guides.c", "port/snake.c", "port/level.c", "port/dendy.c"]:
    path = base / source
    _, blob, _ = build_mod.compile_mod([path])
    name = path.stem.upper() + ".PAT"
    (mods / name).write_bytes(blob)
    names.append(name)
# Original GPL test pattern, no commercial game data.
packed = bytearray()
for value, group in itertools.groupby(testrom.build()):
    count = sum(1 for _ in group)
    while count:
        n = min(count, 255)
        packed.extend((n, value))
        count -= n
(mods / "TEST.RLE").write_bytes(packed)
header = ['# Wonder Lantern card mods: one .PAT per line, "#" parks a line',
          '# (Extensions > Experimental > Mods toggles them; takes effect at the next start)']
(mods / "MODS.LST").write_bytes("\r\n".join(header + names + ["OG.PAT", ""]).encode("ascii"))
checks = json.loads((base / "r4/fat.json").read_bytes())
for f in (old / "Z30").rglob("*"):
    if f.is_file():
        key = f.relative_to(old).as_posix()
        assert hashlib.sha256(f.read_bytes()).hexdigest() == checks[key], key
        print("PASS", key)
