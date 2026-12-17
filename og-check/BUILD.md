# Reproduce TEST 3 on a computer

[Русский](BUILD.ru.md) · [Instructions and report interpretation](README.md) · [Build runner](run_lab.py) · [ARM tests](bench.py) · [Reference data](evidence.json)

For a quick replay of 17 reports, run `py -3.12 og-check/verify.py` on Windows or `python3.12 og-check/verify.py` on macOS. The steps below rebuild the code separately. We ran the full ARM cycle on Windows. For OG CHECK, CI checks saved reports and source on three operating systems. The full macOS ARM cycle remains unverified.

## 1. Compile and verify the app

Open a terminal in the project root. Install Git, Python 3.12 and the [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) targeting `arm-none-eabi` on PATH. Check with `arm-none-eabi-gcc --version`. For identical hashes use the same xPack 15.2.1-1.1 build. Other versions can produce different bytes. TEST 3 uses its own SDK directory separate from the [R23 lab](../BUILD.md). Skip the clone command on subsequent runs.

**Windows PowerShell**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lab.txt
git clone --depth 1 --branch v0.8.2 https://github.com/WonderLantern/wonder-lantern-z30.git private/wl-082
.\.venv\Scripts\python.exe og-check/run_lab.py
```

**macOS Terminal**
```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lab.txt
git clone --depth 1 --branch v0.8.2 https://github.com/WonderLantern/wonder-lantern-z30.git private/wl-082
.venv/bin/python og-check/run_lab.py
```

The [runner](run_lab.py) checks for a clean SDK at the pinned commit, compiles [ogcheck.c](ogcheck.c) and checks its ID, SHA-256 and absence of hooks. Expect `PASS OG CHECK 1.1 exact build, no hooks`. No Nikon file is required for this step.

## 2. Replay the ARM code

Place your [original Nikon Z30 C1.20 file](https://downloadcenter.nikonimglib.com/en/download/fw/556.html) at `private/Z_30_0120.bin`. The runner verifies its SHA-256. No Z50 input is required.

**Windows**
```powershell
.\.venv\Scripts\python.exe og-check/run_lab.py --stock private/Z_30_0120.bin
```

**macOS**
```sh
.venv/bin/python og-check/run_lab.py --stock private/Z_30_0120.bin
```

The temporary build checks the loader, core, modules, list and test pattern against TEST 3 hashes. The base build retains its TEST 1 label for byte compatibility. The `full` case loads all five modules. The remaining cases load OG CHECK alone. Photo LUTs are excluded from emulation. Each run uses a fresh virtual SD card in memory. All 17 outputs must match byte for byte. Expect `PASS 17 simulated ARM runs matched. No device tested.` Temporary files are discarded. The runner produces no SD installation kit.

## Test coverage

| Cases | Expected result in the model |
|---|---|
| drive, bank, buffers, full | Individual selections skip reads of excluded fields. Five module pages are available in full. |
| clean, previous | Start without an existing file and advance from session 3 to 4. Preserve an unrelated setting if present. |
| stock, model | The inputs specify a zero Bank 3 and 60, or model markers and 40. These values are supplied by the fixture. |
| missing, odd | Sampling continues as zero changes to another class. Unusual values and a counter above 254 are flagged. |
| mixed | Both 40 and 60 are flagged without ordering. |
| no-ring, manual, idle | Manual finish without and with a ring, automatic timeout. |
| first-fail, second-fail, cancel | Summary only, initial only, or the initial record after cancellation. |

[Separate reader tests](verify.py) cover corruption of each checksum, truncation, invalid headers, mixed modes and mismatched sessions. If a case fails, keep its name and command output with private paths removed. Preserve the original reference data for comparison.
