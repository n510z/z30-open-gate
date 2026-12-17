# Nikon Z30 C1.20 · TEST 3 and OG CHECK 1.1

[Русский](README.ru.md) · [Home](../README.md) · [App source](ogcheck.c) · [17 samples and SHA-256 hashes](evidence.json) · [Open Gate lab](../lab/bench30/README.md)

**What has been tested.** Wonder Lantern [reports loading extensions and using the menu on a Z30](https://github.com/WonderLantern/wonder-lantern-z30/blob/v0.8.2/docs/card-loader.md#L9-L17). Its [device checklist for a different module set](https://github.com/WonderLantern/wonder-lantern-z30/blob/v0.8.2/docs/device-test-checklist.md#L165-L172) specifies Loader 2.5 with ID `0x6926a9df`. Our TEST 3 uses that ID and [Wonder Lantern v0.8.2](https://github.com/WonderLantern/wonder-lantern-z30/releases/tag/v0.8.2). We reproduced the build and 17 scenarios in an ARM emulator on Windows. We have no results from a physical Z30 running the exact TEST 3 combination yet.

| Project | Purpose |
|---|---|
| TEST 3 | Photo LUT core, Core API 8, GUIDES, Snake, LEVEL, Dendy with a test pattern and OG CHECK 1.1. The local kit includes 16 photo LUTs. It has no video LUTs or `OG.PAT`. The app observes ordinary modes. |
| [R23](../BUILD.md) | A PC model of Open Gate with simulated tables and a known difference in stock mode. **Do not install on a camera.** |

## One-minute check without a camera

Download and extract the [repository ZIP](https://github.com/n510z/z30-open-gate/archive/refs/heads/main.zip). Open a terminal in the project root. Only Python 3.12 is required. Run the command for your system.

| Windows PowerShell | macOS Terminal |
|---|---|
| `py -3.12 og-check/verify.py` | `python3.12 og-check/verify.py` |

Expect two `PASS` lines. The [check](verify.py) verifies the source hash and decodes saved synthetic inputs. To execute compiled ARM code, see the [build guide](BUILD.md).

## What to measure on a Z30

**Start with an unmodified camera.** Set up a tripod and a chart with markers near all four edges. Take a photo and a standard 3840×2160 25p clip. Note the lens, focal length, crop, stabilization, frame rate and firmware version. Keep the original clip without transcoding. It provides a reference for field of view and frame timing. [Check a MOV or MP4](../sensor-tests/README.md).

The steps below assume TEST 3 is already running. This public repository contains no installation kit. Do not flash a camera for this test. If it restarts, freezes or reports an SD error, stop the experiment and preserve the available files.

1. Disable LUTs and other apps. Open the lantern tab → Experimental → Mods → OG CHECK → Tests. Some menus start with Extensions → Mods. Choose a test, press OK, then select **Start test**. All is the default.
2. For the first run choose **Drive**. Exit the menu to photo live view and wait about 10 seconds. Check Status and WL.CFG. Repeat with **Bank 3** in a separate session. Both finish automatically without REC.
3. For **Buffers** or **All**, leave the camera in photo live view for 5 seconds. Manually record a regular 4K 25p clip for 5–10 seconds. Stop recording, wait for SD activity to finish, then return to photo live view for 10 seconds. If the status remains `Watching`, select **Finish and save**, close the menu and wait another 5 seconds in photo live view. `Wait photo` means this view is required.
4. Note the menu readings. Expect `Saved` and `Both OK`. Shut down normally and copy the files to your computer **before the next run**. Only one session is available per boot. A new session may overwrite the previous data. Stop using the card for tests after a write error.

## Read the report

Keep both copies of `WL.CFG` if present, `Z30/WL.LOG` and the original clip locally. The [reader](read_check.py) extracts only OG CHECK fields. It treats `Z30/WL.CFG` and the root `WL.CFG` separately. Adjust the card path and choose a **new** JSON filename for every session.

**Windows**
```powershell
New-Item -ItemType Directory -Force private
py -3.12 og-check/read_check.py E:/ --out private/run01.json
```

**macOS**
```sh
mkdir -p private
python3.12 og-check/read_check.py "/Volumes/NIKON Z 30" --out private/run01.json
```

Cross-check `source`, `session`, `tests` and the menu status. `OGA1` captures the start. `OGB1` summarizes the entire session including the start. Both share a settings file. If both writes fail, an earlier result may remain. For discussion share only reviewed JSON, the kit version, shooting mode and menu readings. Keep full settings, logs, serial numbers and personal images private.

## Interpret the results and plan the next test

| Observation | Meaning and next step |
|---|---|
| `complete_pair=false`, `Partial`, `Stopped`, `SD error` or a checksum warning | Preserve the surviving record and check the other path. Never merge separate sessions. Resolve write problems first. |
| Drive shows `Other ptr` | The value resembles an aligned pointer. R23 assumes `0x55000000`, which needs independent verification. Compare the classes in photo mode and All after a cold boot. The report omits the exact address. |
| Bank 3 shows `Zero` | The field was zero at the sampled times. Compare with All during ordinary recording. Late initialization or a different field interpretation remains possible. |
| Bank 3 shows `Other ptr` | The slot may be populated. Its contents and purpose remain unknown. Keep testing rejection of missing data. Do not substitute Z50 calibration. |
| `Lab value`, `Unusual`, `Changed` or `counter_above_254=true` | Check version, report origin and repeatability. A match with a lab marker cannot validate an address. Changed preserves only the observed classes. |
| `No ring` or `ring_handle_samples=0` in Buffers/All | No nonzero handle was sampled. Check the clip and observation window. Callbacks may pause during recording. |
| `observed_with_handle` includes 30, 40, 60 or multiple values | These are counter flags captured with a nonzero handle. They cannot establish order, buffer size or whether recording occurred. Repeat in the same mode, then separately at 29.97p. Compare with the original clip. |

OG CHECK requests a callback every 250 ms. The observation timeout occurs after 360 callbacks, about 90 seconds if dispatched continuously. A zero or unusual field leaves the other checks running. The app never follows pointers, dumps calibration or starts recording. A camera crash could still damage the shared settings file.

**Next R23 change.** The [virtual table test](../tests/stock.py) shows 60 → 40 even with Open Gate disabled. Preserve that result as a baseline. Require 60 → 60 with the same inputs in the next revision and keep other stock counts unchanged. Preserve rejection of missing data in the [bank test](../tests/bank.py). Repeat REC → STOP in both boot orders. Real Open Gate still requires separate checks of field of view, banding, autofocus, playback and repeated SD recording. [Further experiments](../sensor-tests/NEXT.md).
