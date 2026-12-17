# Next experiments and comparison across cameras

[Home](../README.md) · [Results and tests](README.md) · [Русский](NEXT.ru.md)

For the Z30 start with [OG CHECK 1.1 and report interpretation](../og-check/README.md). The WL.CFG report contains no WLC1 tables.

These are proposals. No Z5 or Z6 results are claimed. Start with stock modes. The first two checks need only a tripod and ordinary captures.

| Priority | Experiment | Interpretation |
|---|---|---|
| 1 | Film one scene in stock 25p and 30p. Lock shutter, lighting and camera position. Run [the analyzer](collect.py) | Compare timing gaps and row brightness. Repeat any anomaly under different steady light |
| 2 | Photograph and record a grid with marked edges from a fixed tripod. Keep focal length fixed, disable electronic stabilization and record crop settings | Extra top and bottom marks with unchanged width support increased field of view. Stretched existing cells suggest scaling |
| 3 | Compare existing compatible records from two units of one model after a cold start in the same mode | Separate common fields from individual calibration. When layouts differ, compare verified field meanings instead of row indices |
| 4 | Check an existing Z30 WLC1 v2 file against the [driver notes](https://github.com/WonderLantern/wonder-lantern-z30/blob/7f42b91b0904a80b478c8706805500ebcaa93b0f/docs/open-gate-32-readout.md) and [geometry test](https://github.com/n510z/z30-open-gate/blob/main/lab/port/check_cmos.py) | Check version, checksum and rectangles. A match cannot supply the separate third bank. Do not install R23 to obtain a measurement |
| 5 | Replay REC → STOP in both orders, with a missing bank and with a simulated entry. Return to Stock | Check statuses, frame counts, buffers and restoration. Investigate any stock difference before considering a hardware test |
| 6 | After separate hardware review, evaluate AF, flat fields, repeated starts and playback from SD | Synthetic movies cannot test these properties. Compare originals on the same body against stock mode |

## Applying the method to Z5, Z6 and other models

Record model, firmware C version, sensor mode, rate, crop, stabilization, input window, output size and state after STOP. Start with one body and one revision. A shared processor can coexist with different sensors, table order, scaling, row alignment and memory budgets.

For example, going from 3840×2160 to 3840×2560 at the same frame rate adds 400 output rows or about 18.5% more pixels per frame. Use that estimate to plan a memory check. Actual load also depends on pixel format, stride, buffer count and intermediate ISP stages.

The examined Z50 YA and Z30 C1.20 routines accept different selector ranges, 16–30 and 7–13 respectively. Verify what each index means on each body. Never transfer addresses, apps, firmware or individual calibrations between cameras. [Z30 results](https://github.com/n510z/z30-open-gate/blob/main/lab/bench30/README.md) · [Z50 test sources](https://github.com/n510z/z50-open-gate/tree/main/sensor-tests/ya).
