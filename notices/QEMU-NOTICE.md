# Provenance and scope

GPL-2.0-or-later. See COPYING.

Reference: https://github.com/WonderLantern/z7-qemu at
97abf0b81cd3211f8374a38987a0beaf4549b90f.
`tools/build.py`, `tools/rsp.py` and `tools/guest_call.py` are adapted from that project; the
CPU-less GIC diagnostic guard follows its `qemu/prepare_source.py`.
The diagnostic UART's immediate host-sink behavior follows its UART model,
after checking the matching Z30 initialization/transmit instructions locally.
The Z30 board is reconstructed from Z30 C1.20 firmware interfaces.
The later display port (`qemu/nikon-z30-display.c`, GPU/ISP headers) is adapted
from the pinned WonderLantern board and functional renderer. Its original
Z7-version function addresses in comments are provenance, not Z30 discoveries.
Z30 RAM and additional register contracts are refined from actual local Z30
execution. Shared-EXPEED device semantics remain compatibility hypotheses
until verified on the Z30 execution path. The initial minimal board remains
a separate control. QEMU 10.2.4 retains upstream licensing.
The retained QEMU distribution notice is in `LICENSES/QEMU-LICENSE.txt`.
The upstream archive retains all individual source notices; the overlay's
GPL-2.0-or-later declaration does not replace licenses of QEMU components.

No Nikon firmware is included in this project's source package. Runtime input
is the user's existing extracted local Z30 C1.20 main payload. This emulator
does not connect to, install on, or flash a camera. Nikon is not affiliated.
Source distributions also exclude extracted fonts/icons, calibration data,
ROM/RAM dumps, private traces and original camera UI screenshots. The research
purpose does not restrict rights granted by the GPL, and this license grants
no rights to redistribute Nikon firmware or other private third-party material.
