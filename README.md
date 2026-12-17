# Nikon Z30 C1.20 · Open Gate R23 · OG CHECK 1.1

**Two separate Z30 projects.** [Wonder Lantern reports testing on a physical camera](https://github.com/WonderLantern/wonder-lantern-z30/blob/v0.8.2/docs/card-loader.md#L9-L17). Our TEST 3 uses Wonder Lantern Loader 2.5 with a custom set of apps. This combination passed 17 ARM emulator scenarios. We have no physical Z30 result for this combination yet.

- **[TEST 3 and OG CHECK 1.1](og-check/README.md)** explains Drive, Bank 3 and Buffers, how to read a report and what to check next. [Build and all 17 tests](og-check/BUILD.md). For a quick check without a camera or Nikon files run `py -3.12 og-check/verify.py` on Windows or `python3.12 og-check/verify.py` on macOS.
- **[Open Gate R23](BUILD.md)** is a PC model. TEST 3 does not include the Open Gate module. **Do not install R23 on a camera or copy it to SD.** No installation image is distributed here.

[Русский](README.ru.md) · [All stages](HISTORY.md) · [R23 and QEMU builds](BUILD.md) · [Bench 30](lab/bench30/README.md) · [CI runs](https://github.com/n510z/z30-open-gate/actions)

**[Two-input Windows and macOS build](BUILD.md#build-r23-from-two-local-inputs) · [Sensor tests and results](sensor-tests/README.md) · [Future tests, Z5 and Z6](sensor-tests/NEXT.md) · [Z50 app and 13 tests](https://github.com/n510z/z50-open-gate/blob/main/sensor-tests/ya/README.md)**

[The R23 PC builder](build_lab.py) regenerates the intermediate image from C1.20, builds the core and five modules and tests both boot orders. The Z50 YA file supplies reference data and tables. **Without firmware**, run `py -3.12 sensor-tests/compare.py` on Windows or `python3.12 sensor-tests/compare.py` on macOS.

**Z50 input test.** All 1,920 bytes of the 24 Z50 YA mode records match S112. With no third bank, both direct runs stop before recording with status codes 0, 0, 1. A modeled selector and a 16-byte dummy third-bank entry allow four REC/STOP cycles. [Details and limits](lab/bench30/README.md).

## Start here

Download and extract the [project ZIP](https://github.com/n510z/z30-open-gate/archive/refs/heads/main.zip). Open a terminal in the folder containing `build.py`. You can also run `git clone https://github.com/n510z/z30-open-gate.git` followed by `cd z30-open-gate`. No Nikon files, SD card or camera are needed.

### Windows

Install [Python 3.12](https://www.python.org/downloads/) with the Python Launcher. To compile C, put GCC or Clang on PATH. If you need GCC, install [MSYS2](https://www.msys2.org/) and run `pacman -S --needed mingw-w64-ucrt-x86_64-gcc` in its **UCRT64** terminal. Then run these commands in PowerShell from the project folder.

```powershell
$env:Path = "C:\msys64\ucrt64\bin;$env:Path"
py -3.12 verify.py
py -3.12 diagnose.py
```

### macOS

Install [Python 3.12](https://www.python.org/downloads/macos/). If Clang is missing, run `xcode-select --install` once and wait for installation to finish. Run these commands in Terminal from the project folder.

```sh
python3.12 verify.py
python3.12 diagnose.py
```

The first command only needs Python. It checks hashes, 44 hook sites, two boot traces and 40 deliberately corrupted cases. The second builds and runs host C tests for guides, profiles and the diagnostics menu, repeats verification and prints the report folder. Look for `PASS` on the last line. Keep assertions enabled by running without `-O`.

## Read your report

Each run creates a folder under `.local/reports/`. In Finder, press **⌘⇧.** to see hidden folders.

- **LUTTEST.TXT** lists checks, 17 looks across 16 slots, profiles and register values during recording and after STOP. Look 17 replaces slot 16. By default the test checks 34 archived NV12/NV16 results. YF4 `SKIP` means you did not supply local LUT files.
- **Z30TEST.JSON** includes three menu snapshots, traces, queues, registers, frame data, Z50 comparisons, test results and skipped checks. The snapshots show idle host state.

[Diagnostics](diagnose.py) invokes [Save snapshot](diag/menu.c) through a host SDK test. A receiver queues the snapshot so the menu callback does no file I/O. The pinned SDK exposes only a read operation via [wl.file](lab/sdk-include/wl_services.h#L25-L33). This menu has no physical SD report writer. The separate [OG CHECK app](og-check/README.md) uses the WL.CFG settings service for two short records.

The [virtual card adapter](diag/card.h) defers the last snapshot to `A:\Z30\Z30TEST.BIN` until recording is idle. [Tests](tests/card.c) use in-memory file services and cover open failure, short write and close failure. The record contains 22 little-endian 32-bit integers in the same order as the report's `plans` fields. No physical SD test has been performed.

## Bench results

| Profile | Check | Example |
|---|---|---|
| Stock 3840×2160 25p | Frame size and queue behavior in isolation | [Source](tests/stock.py) |
| Open Gate 3840×2560 25p | 48 frames per run | [Synthetic MOV](lab/bench30/boot-1/SYNTHETIC-Z30-MOVFS-3840x2560-48.mov) |
| Open Gate 3216×2160 30p | 60 frames per run at 30000/1001 | [Synthetic MOV](lab/bench30/boot-2/SYNTHETIC-Z30-MOVFS-3216x2160-60.mov) |

**Stock in R23 differs from factory firmware.** With the virtual drive table and lab memory layout, [ring()](lab/r23/og.c#L757-L761) reduces the buffer count from 60 to 40 even with Open Gate off. Without the virtual drive it stays at 60. Both cases keep 3840×2160. Reset to stock leaves the module loaded. Ordinary modes could also be affected.

The [builder](lab/r23/build.py) compares four image processing blocks between Z30 C1.20 and Z50 YA and reuses YA tables for preview and 30p. The [sensor model](lab/bench30/s112.py) assumes some geometry values. A virtual register alternates a two-line entry with active heights of 3174, 3780 and 3174. The PC generates frames and encodes H.264. Real sensor readout, timing, banding, autofocus, ISP, SD recording and restart still require hardware testing.

## Explore

- [Advanced checks, video decode, ARM build, R23 reproduction and emulator](BUILD.md)
- [R23 source](lab/r23/og.c) · [Bench 30](lab/bench30/s112.py) · [Trace 1](lab/bench30/boot-1/capture.json) · [Trace 2](lab/bench30/boot-2/capture.json)
- [Guides](lab/guides.c) · [Snake](lab/port/snake.c) · [Level](lab/port/level.c) · [Dendy](lab/port/dendy.c) · [LUTs](lab/looks.json)
- [All n510z projects](https://github.com/n510z) · [Z50 project](https://github.com/n510z/z50-open-gate) · [Origins and licenses](NOTICE.md)

The project series took nearly two months of development. [Support further work](https://donatr.ee/zondst/).
