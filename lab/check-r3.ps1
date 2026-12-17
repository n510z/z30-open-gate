$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8='1'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
$stock='..\..\firmware\extracted\z50-eg-stock.bin'
$evidence='..\..\z50-qemu-emulator\workspace-2026-12-16'
function Invoke-CameraLabCheck {
    py -3.12 -B @args
    if ($LASTEXITCODE -ne 0) { throw "Check failed $args" }
}
Push-Location -LiteralPath $PSScriptRoot
try {
    Invoke-CameraLabCheck Z30-R3/verify.py
    Invoke-CameraLabCheck mapper30.py $evidence
    Invoke-CameraLabCheck rows30.py $stock
    Invoke-CameraLabCheck compare_paths.py $stock
    Invoke-CameraLabCheck lookup30.py $stock
    Invoke-CameraLabCheck readout30.py $stock
    if (!(Test-Path -LiteralPath r3-final.img)) { Invoke-CameraLabCheck r3_disk.py }
    Invoke-CameraLabCheck port/check_r3.py disk
} finally { Pop-Location }
