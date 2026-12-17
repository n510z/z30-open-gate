# SPDX-License-Identifier: GPL-2.0-or-later
"""Run the Z30 research machine; firmware remains local and unmodified."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIRMWARE = ROOT / '.local/firmware/eg2090_0120a0.bi'
STOCK_SIZE = 33939514
STOCK_HASH = '8a99ced2d8220729ba067587b0624bf30c81757abc5d728768134b1c7fd457fa'
HOST_HASHES = {
    'preview': (33939514, '7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd'),
    'embedded': (33939514, '171c4a48e8177fd7f9b25171e60b8115851efd60a14d608cc2a70b22d6a65238'),
    '1': (33958810, '231dbc03c11b47050b64c83b334c987c495ac104ac44896b759613f5a874c292'),
    '2': (33958810, '0cd0d0c57b97fc364d7afc6682765218a4d28fe06473c98f4635799dd29ebea5'),
}

def firmware(path, host_version=None):
    path = path.resolve()
    data = path.read_bytes()
    expected = (STOCK_SIZE, STOCK_HASH) if host_version is None else HOST_HASHES[str(host_version)]
    if (len(data), hashlib.sha256(data).hexdigest()) != expected:
        raise ValueError('Expected extracted Z30 C1.20 main, not an update container or Z7 payload')
    return path

def command(binary, image, profile='assisted', cpus=2, gdb_port=None, paused=False, *, host_version=None, sd_image=None):
    if cpus not in (1, 2) or profile not in ('zero', 'assisted'):
        raise ValueError('Unsupported Z30 profile or CPU count')
    name = 'nikon-z30' if profile == 'zero' else 'nikon-z30-assisted'
    args = [str(binary), '-M', name, '-smp', str(cpus), '-accel', 'tcg,thread=single',
            '-display', 'none', '-serial', 'none', '-monitor', 'none',
            '-chardev', 'stdio,id=z30uart',
            '-bios', str(firmware(image, host_version))]
    if sd_image is not None:
        sd_image = Path(sd_image).resolve()
        if not sd_image.is_file() or ',' in str(sd_image):
            raise ValueError('SD image must be a regular local file without comma in its path')
        # Writes go to QEMU's temporary overlay, never to the input card image.
        args += ['-drive', f'file={sd_image},if=sd,index=0,format=raw,snapshot=on']
    for cpu in range(cpus):
        args += ['-device', f'loader,addr=0x10020000,cpu-num={cpu}']
    if gdb_port is not None:
        if not 1024 <= gdb_port <= 65535:
            raise ValueError('GDB port must be 1024..65535')
        args += ['-gdb', f'tcp:127.0.0.1:{gdb_port}']
    if paused:
        args += ['-S']
    return args

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--qemu', type=Path, default=ROOT / '.build/build/qemu-system-arm')
    p.add_argument('--firmware', type=Path, default=DEFAULT_FIRMWARE)
    p.add_argument('--profile', choices=['zero', 'assisted'], default='assisted')
    p.add_argument('--cpus', type=int, choices=[1, 2], default=2)
    p.add_argument('--gdb-port', type=int, default=12330)
    p.add_argument('--paused', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args()
    args = command(a.qemu.resolve(), a.firmware, a.profile, a.cpus, a.gdb_port, a.paused)
    print(json.dumps(args, ensure_ascii=False), flush=True)
    if not a.dry_run:
        subprocess.run(args, check=True)

if __name__ == '__main__':
    main()
