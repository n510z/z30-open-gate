# Bench 30 · Z30 C1.20 and Z50 input

**PC only. Never install on a camera.** [Русский](README-RU.md) · [Run locally](../../README.md) · [R23 module](../r23/og.c) · [Runner](s112.py) · [Manifest](verified.json)

A Z50 YA sample agreed byte for byte with the previous S112 measurement in 24 mode records and eight calibration blocks. The 1,920 mode bytes also match the [published S22 data](https://github.com/n510z/z50-qemu-emulator/blob/main/workspace-2026-12-16/emulator/hardware-inputs/sensor-modes-s22.json). Only the mode records are used here. Individual calibration files remain private. This is a partial Z50 measurement, not a Z30 WLC1 file.

| Input | Observation |
|---|---|
| R22 with Z50 table | REC refused. Rows 12 and 20 contain two-line entries. R22 expected two full frames per pair. |
| R23 with Z50 table, no third bank | Both starts returned 0, 0, 1. The native lookup requires data outside the 24 records. No successful movie. |
| R23 with Z50 table and modeled third bank | Five requests per boot, twice through REC/STOP. The active heights switch between 3174 and 3780. |

The test leaves all mode bytes unchanged. It models lookup index 7, size 8 halfwords, and 16 zero bytes at a virtual address. This exercises the control flow only. The imagery and H.264 are synthetic. The [sequence](../bench19/sequence.py) still contains 33 marker packets. Nothing here measures physical timing, calibration quality, focus or SD I/O.

Run `python lab/bench30/s112.py` for the table check and `python verify.py --video` for replay. With the complete private lab, `--run direct` reproduces the failure. `--run model --order 1` and `--run model --order 2` generate the two successful traces. The local scripts require the R4 files, R22 core, R23 working kit and SDK.

[25p first](boot-1/capture.json) · [29.97p first](boot-2/capture.json) · [R22 baseline](../bench29/README.md)
