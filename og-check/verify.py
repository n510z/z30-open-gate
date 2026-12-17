"""Offline checks for the TEST 3 report reader. Only synthetic inputs are used."""
import hashlib
import json
from pathlib import Path
import sys

from read_check import decode

if sys.flags.optimize:
    raise SystemExit("Run without -O so checks are enabled")

root = Path(__file__).resolve().parent
ref = json.loads((root / "evidence.json").read_bytes())
assert hashlib.sha256((root / "ogcheck.c").read_bytes()).hexdigest() == ref["source_sha256"]
assert ref["app_sha256"] == ref["test3_sha256"]["Z30/MODS/OGCHECK.PAT"]
raw = {k: bytes.fromhex(v) for k, v in ref["simulated_cfg_hex"].items()}
assert set(raw) == set("""drive bank buffers full clean stock previous missing odd mixed
    no-ring model manual first-fail second-fail idle cancel""".split())

for case, data in raw.items():
    row = decode(data)
    assert row["session"] == (4 if case == "previous" else 1), case
    expected = {"initial", "summary"}
    if case == "first-fail":
        expected.remove("initial")
    if case in ("cancel", "second-fail"):
        expected.remove("summary")
    assert set(row["records"]) == expected, case
    assert row["complete_pair"] == (len(expected) == 2), case
    for label, record in row["records"].items():
        assert record["tests"] == {"drive":"Drive", "bank":"Bank 3", "buffers":"Buffers"}.get(case,"All")
        assert record["bank3_contents"] == "NOT READ" and not record["recording_proven"]
        assert bool(record["drive_slot"]) == (case not in ("bank", "buffers"))
        assert bool(record["bank3_slot"]) == (case not in ("drive", "buffers"))
        assert (record["ring_handle_samples"] is None) == (case in ("drive", "bank"))
        if label == "initial":
            assert record["samples"] == 1
            continue
        if case in ("idle", "no-ring", "drive", "bank"):
            assert record["peak_with_handle"] is None
        else:
            values = {"mixed":[40,60], "model":[40]}.get(case, [60])
            assert record["observed_with_handle"] == values, case
            assert record["peak_with_handle"] == max(values)
        if case == "stock":
            assert record["bank3_slot"] == ["zero"]
        if case == "missing":
            assert record["drive_slot"] == ["zero", "other_aligned_pointer"]
        if case == "model":
            assert record["drive_slot"] == record["bank3_slot"] == ["emulator_marker"]
        if case == "odd":
            assert record["drive_slot"] == record["bank3_slot"] == ["unexpected"]
            assert record["counter_above_254"]

print("PASS OG CHECK 1.1 source and 17 simulated reports")
clean = raw["clean"]
assert len(clean) == 56
for offset in (8 + 20, 32 + 20):
    damaged = bytearray(clean)
    damaged[offset] ^= 1
    row = decode(damaged)
    assert not row["complete_pair"] and len(row["records"]) == 1 and row["warnings"]
assert list(decode(clean[:-1])["records"]) == ["initial"]
for data in (clean[:17], b"invalid header"):
    try:
        decode(data)
    except ValueError:
        continue
    raise AssertionError("Unusable data accepted")

# Valid checksums alone do not make two different tests or runs a pair.
for other in ("drive", "previous"):
    row = decode(clean[:32] + raw[other][-24:])
    assert not row["complete_pair"] and row["warnings"]
    if other == "previous":
        assert row["session"] == 4 and set(row["records"]) == {"summary"}
print("PASS checksum recovery, truncation, invalid input, mixed tests and sessions")
