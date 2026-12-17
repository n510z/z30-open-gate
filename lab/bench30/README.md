# Bench 30 · Z30 C1.20 and Z50 input

**PC only. Never install on a camera.** [Русский](README-RU.md) · [Run locally](../../README.md) · [R23 module](../r23/og.c) · [Runner](s112.py) · [Manifest](verified.json)

See [OG CHECK 1.1](../../og-check/README.md) for testing assumptions about Drive, Bank 3 and buffer counts in normal modes.

A Z50 YA sample agreed byte for byte with the previous S112 measurement in 24 mode records and eight calibration blocks. The 1,920 mode bytes also match the [published S22 data](https://github.com/n510z/z50-qemu-emulator/blob/main/workspace-2026-12-16/emulator/hardware-inputs/sensor-modes-s22.json). Only the mode records are used here. Individual calibration files remain private. This is a partial Z50 measurement, not a Z30 WLC1 file.

| Input | Observation |
|---|---|
| R22 with Z50 table | REC refused. Rows 12 and 20 contain two-line entries. R22 expected two full frames per pair. |
| R23 with Z50 table, no third bank | Both starts returned 0, 0, 1. The native lookup requires data outside the 24 records. No successful movie. |
| R23 with Z50 table and modeled third bank | Five requests per boot, twice through REC/STOP. The active heights switch between 3174 and 3780. |

The test leaves all mode bytes unchanged. It models lookup index 7, size 8 halfwords, and 16 zero bytes at a virtual address. This exercises the control flow only. The imagery and H.264 are synthetic. The [sequence](../bench19/sequence.py) still contains 33 marker packets. Nothing here measures physical timing, calibration quality, focus or SD I/O.

Run `python lab/bench30/s112.py` for the table and `python verify.py --video` for archived movies. Repeat both refusals and all four synthetic recordings using the [two-input build](../../BUILD.md) with `--run --save`. It regenerates R4 automatically. [Two Z50 measurements](../../sensor-tests/README.md) · [Next experiments](../../sensor-tests/NEXT.md).

[25p first](boot-1/capture.json) · [29.97p first](boot-2/capture.json) · [R22 baseline](../bench29/README.md)

## Third-bank selector

Run `python tests/bank.py` from the project root to check the [77 recorded cases](../../tests/bank_cases.json). With the exact R4 preview image and Unicorn, `python tests/bank.py private/EG209020.BIN` executes the C1.20 routine again in isolation. Input identity is checked by SHA-256. The final transfer device is simulated. No camera connection is made.

For request 6 the test supplies ten synthetic sizes for each of seven indices from 7 to 13. Each count is in halfwords and transfer lengths round up to 16 bytes. The routine accepts 63 nonzero cases and rejects seven zero counts, six out-of-range indices and one absent bank. These results cannot determine which entry an actual body selects.

The corresponding Z50 YA routine checks 15 indices from 16 to 30. A card capture confirmed 24 mode records and eight blocks from the second bank. Third-bank contents remain unknown. A separate Z50 SENSOR SIZES experiment produced no log and a possible reboot. It has been disabled and is excluded here. Do not assume that indices or bank contents are interchangeable between bodies.
