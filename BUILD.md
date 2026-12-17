# Windows and macOS build guide

[Home](README.md) · [Русский](BUILD.ru.md)

**PC only. Do not install on a camera.** Start with the short instructions on the home page. Run everything below from the repository root.

## Check MOV files and C code

Choose your platform. The first command creates a Python environment. Plain `build.py` compiles host tests using GCC or Clang and runs quick verification. Compile tests use placeholder hook signatures and empty processing tables. The separate S112 test checks recorded Z50 measurements.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
.\.venv\Scripts\python.exe lab/bench30/s112.py
.\.venv\Scripts\python.exe verify.py --video
```

### macOS Terminal

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py
.venv/bin/python lab/bench30/s112.py
.venv/bin/python verify.py --video
```

Expect 216 decoded frames, 16 seeks and 48 negative tests. Pass `--r22` to `verify.py` for the previous series. Replay checks existing files without making a new capture.

## ARM and diagnostics

Install [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) for your OS with the `arm-none-eabi` target and put its `bin` directory on PATH. Confirm with `arm-none-eabi-gcc --version`. The lab used xPack 15.2.1-1.1.

```powershell
# Windows
.\.venv\Scripts\python.exe -m pip install unicorn==2.1.4
.\.venv\Scripts\python.exe diagnose.py --full
```

```sh
# macOS
.venv/bin/python -m pip install unicorn==2.1.4
.venv/bin/python diagnose.py --full
```

`--full` compiles six objects into `.local/arm-objects`, exercises Stock in Unicorn and verifies the movies. To check your 17 YF4 files, add `--luts folder` pointing to the parent of `Z30/LUT` and `alternate/replace-slot-16`. The `--cmos path_to_WL-CMOS.BIN` option checks the WLC1 v2 header, checksum and four rectangles. S112 and SNS1 have different layouts.

## Reproduce R23 hashes

Optional. Requires Git, Arm GCC and three locally owned files inside `private/`. They are absent from a normal checkout. EG209020.BIN must be the exact R4 preview lab image. A Nikon update container cannot substitute for it. Without these inputs use the tests above.

| File | SHA-256 |
|---|---|
| Z_30_0120.bin | `1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a` |
| EG209020.BIN | `7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd` |
| EG1630YA.BIN | `9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139` |

```sh
git clone https://github.com/WonderLantern/wonder-lantern-z30.git private/sdk
git -C private/sdk checkout --detach 7f42b91b0904a80b478c8706805500ebcaa93b0f
```

```powershell
# Windows
.\.venv\Scripts\python.exe -m pip install -r requirements-lab.txt
.\.venv\Scripts\python.exe rebuild.py private private/sdk
```

```sh
# macOS
.venv/bin/python -m pip install -r requirements-lab.txt
.venv/bin/python rebuild.py private private/sdk
```

R23 reuses the R22 core. [The builder](rebuild.py) checks core and R23 module hashes and 44 sites against the [manifest](lab/r23/build.json), then discards temporary outputs. Tested on Windows. On macOS this step may require compatible Keystone and Arm GCC builds. Generating fresh traces additionally requires the old R4 kit, original LUTs and full lab environment. The historical `check-*.ps1` scripts reference original logs, images and local paths.

## Emulator

[The patch](emulator/z30-lab.diff) adds embedded and preview variants to the WonderLantern board source and runner for QEMU 10.2.4. Benches 29 and 30 use Unicorn. They do not require QEMU. Check patch compatibility on either system.

```sh
git clone https://github.com/WonderLantern/z30-qemu.git private/qemu
git -C private/qemu checkout --detach e365ac4ed21359c6f9fa4203efd41549cc0c0925
git -C private/qemu apply --check ../../emulator/z30-lab.diff
git -C private/qemu apply ../../emulator/z30-lab.diff
```

Use the [upstream Linux build instructions](https://github.com/WonderLantern/z30-qemu/tree/e365ac4ed21359c6f9fa4203efd41549cc0c0925) for the board. There is no bundled executable. The historical `lab/build_qemu.py` expects a pre-existing Windows build tree.
