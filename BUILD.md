# Windows and macOS build guide

[Home](README.md) · [Русский](BUILD.ru.md)

**For OG CHECK 1.1** use the [TEST 3 build guide](og-check/BUILD.md). It uses Wonder Lantern v0.8.2 in `private/wl-082`. The R23 lab below uses a different SDK revision.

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

## Build R23 from two local inputs

**The output is a PC model. Do not install it on a camera.** [The builder](build_lab.py) regenerates the R4 intermediate, the R22 core and five modules. No prebuilt R4 is required. Skip this section for the [basic tests](sensor-tests/README.md).

1. Extract the [source ZIP](https://github.com/n510z/z30-open-gate/archive/refs/heads/main.zip) to a short path. Open a terminal beside `build_lab.py`. Create a folder named `private` there.
2. Place your original [Nikon Z30 C1.20](https://downloadcenter.nikonimglib.com/en/download/fw/556.html) file in that folder as `Z_30_0120.bin`.
3. Follow the [Z50 YA instructions](https://github.com/n510z/z50-open-gate/blob/main/README.md) on your computer. Copy the resulting `SD-card/EG1630YA.BIN` to `private`. YA supplies preview and 30p tables. Neither camera needs an update. XZ will fail the input check.
4. Install Git, Python 3.12 and [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) with `arm-none-eabi-gcc` on PATH. Reference version xPack 15.2.1-1.1. Clone the SDK once using the commands below. Skip git clone on repeat builds. Keep the SDK checkout clean.

### Windows · PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lab.txt
git clone https://github.com/WonderLantern/wonder-lantern-z30.git private/sdk
git -C private/sdk checkout --detach 7f42b91b0904a80b478c8706805500ebcaa93b0f
arm-none-eabi-gcc --version
.\.venv\Scripts\python.exe -B build_lab.py --run --save
```

### macOS · Terminal

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lab.txt
git clone https://github.com/WonderLantern/wonder-lantern-z30.git private/sdk
git -C private/sdk checkout --detach 7f42b91b0904a80b478c8706805500ebcaa93b0f
arm-none-eabi-gcc --version
.venv/bin/python -B build_lab.py --run --save
```

### SHA-256

| File | SHA-256 |
|---|---|
| Z_30_0120.bin | `1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a` |
| EG1630YA.BIN | `9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139` |
| EG209020.BIN (intermediate) | `7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd` |

### Outputs

- Without flags the builder checks compilation, hashes and [44 integration sites](lab/r23/build.json). `--run` exercises both profile orders against the [archived results](lab/bench30/README.md). `--save` retains a private `.local/r23-…/R23-PC-ONLY.zip` and prints its path. In Finder press ⌘⇧. to show hidden folders.
- The archive contains .fixture model files, a report, loader, core, guides, Snake, Level, Dendy with the project's own test cartridge and Open Gate. Do not rename files or copy them to SD. Keep this archive private because it includes locally derived firmware.
- Expect two `PASS direct control` messages with status 0, 0, 1. This reproduces the missing-bank refusal. Look for `PASS regenerated synthetic boot` for each order and finally `PASS R23 PC build`. The 17 personal LUT files are checked separately via `diagnose.py --luts` and are excluded from this build archive.
- Full regeneration was verified on Windows. On macOS check Keystone, GCC and codec compatibility. Different compilers or codecs may change the hashes. Keep the checks enabled. Without the two inputs use `verify.py` and `sensor-tests/compare.py` to verify published results.
- The original [rebuild.py](rebuild.py) remains available for checking a prebuilt R4. [Comparison method](sensor-tests/README.md) · [Future experiments](sensor-tests/NEXT.md).

## Emulator

[The patch](emulator/z30-lab.diff) adds embedded and preview variants to the WonderLantern board source and runner for QEMU 10.2.4. Benches 29 and 30 use Unicorn. They do not require QEMU. Check patch compatibility on either system.

```sh
git clone https://github.com/WonderLantern/z30-qemu.git private/qemu
git -C private/qemu checkout --detach e365ac4ed21359c6f9fa4203efd41549cc0c0925
git -C private/qemu apply --check ../../emulator/z30-lab.diff
git -C private/qemu apply ../../emulator/z30-lab.diff
```

Use the [upstream Linux build instructions](https://github.com/WonderLantern/z30-qemu/tree/e365ac4ed21359c6f9fa4203efd41549cc0c0925) for the board. There is no bundled executable. The historical `lab/build_qemu.py` expects a pre-existing Windows build tree.
