# Comparing sensor modes and video

[Home](../README.md) · [Next experiments](NEXT.md) · [Русский](README.ru.md) · [Recorded results](observations.json)

**Finding.** Two runs on one Z50 C2.60 YA returned identical mode records and calibration blocks. This gives the emulator a repeatable input. Compatibility with the Z30, Z5 or Z6 remains unproven.

## One-minute offline check

Run one command from the project root. Only Python 3.12 is required. No camera or firmware is needed.

| Windows PowerShell | macOS Terminal |
|---|---|
| `py -3.12 sensor-tests/compare.py` | `python3.12 sensor-tests/compare.py` |

[The check](compare.py) verifies the public S22 table hash and four rows. It builds synthetic logs in both formats, rejects six malformed inputs and locates deliberate changes in row 13 and block 8. Expect `PASS`. Calibration is synthetic. This public check cannot independently reproduce the private captures.

## Physical Z50 results

1. SENSOR TABLES produced SNS1. A separate SIZES experiment produced no log and the owner observed a possible restart. Its cause is unknown. SIZES was disabled.
2. SENSOR PLUS read each of nine regions twice, compared the copies before saving and wrote SNP1 on the same camera. The owner reported normal completion for this run. Additional selectors and the third bank were excluded.
3. Both checksums passed. Each file holds 182,944 bytes including a 32-byte header. The payload matched across both runs and the S112 archive. Different headers explain different file hashes.

| Comparison | Result | Value |
|---|---|---|
| 24 × 80 bytes | 1,920 bytes, 0 rows changed | Replay configuration parsing and spot shifted indices |
| 8 × 22,624 bytes | 180,992 bytes, 0 blocks changed | Check consistency on one body. Calibrations can differ across units |
| Two reads per region in SENSOR PLUS | All nine pairs matched | Detect a change during copying. This cannot guarantee an atomic snapshot across all regions |

The [public S22 table](../lab/bench30/sensor-modes-s22.json) has 40 values per record. These five values have zero-based indices 8 through 12. Validate units and semantics independently on each new camera.

| Row | Values | Interpretation to check |
|---|---|---|
| 12 | 5656, 12, 0, 0, 2 | Short record before 13 |
| 13 | 5656, 5600, 56, 186, 3174 | Candidate stock video geometry |
| 20 | 5656, 12, 0, 0, 2 | Short record before 21 |
| 21 | 5656, 5600, 56, 190, 3728 | Candidate still geometry |

A height of 2 on a neighboring record does not imply two-line movies. R22 expected two full frames in a pair and refused to start. R23 models a short record followed by the main one. The Z50 records give 3174 and 3728. The model targets 3780. Encoded heights of 2560 and 2160 describe output after processing. MOV dimensions cannot prove sensor readout.

## Compare your local logs

Keep personal files under `private`. On macOS replace `py -3.12` with `python3.12`.

```sh
py -3.12 sensor-tests/compare.py private/SNS00001.LOG private/SNP00001.LOG
```

Empty lists mean no differences. One input compares against S22. A `null` calibration result means that comparison is unavailable. Independently validated JSON following the S22 schema is accepted. Z30 WLC1 has a different layout. Do not rename it to LOG. Share only aggregate findings. Logs contain per-body data.

## Inspect a stock clip from any camera

Save your original MOV or MP4 under `private` without transcoding. In an activated Python 3.12 virtual environment run

```sh
python -m pip install av==19.0.2 numpy==2.5.4
python sensor-tests/collect.py private/stock.MOV private/stock.json --frames 60
```

[The analyzer](collect.py) reads up to 600 initial frames. It reports resolution, codec, frame rate, timestamps and the 99th percentile of absolute differences between adjacent row means. Object edges can cause large jumps. Compare evenly lit flat surfaces to screen for banding. Expect about 40 ms at 25p or 33.37 ms at 30000/1001. Regular timestamps can coexist with duplicate frames. Reports include a file hash and omit images and serial numbers. The label `unverified` only means the hash is absent from the [synthetic sample list](synthetic-sha256.json).

[Build R23](../BUILD.md) · [Z30 results](../lab/bench30/README.md) · [13 Z50 tests](https://github.com/n510z/z50-open-gate/blob/main/sensor-tests/ya/README.md)
