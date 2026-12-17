param([switch]$Rebuild,[switch]$FullDisk)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30R5Bench {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($Rebuild) {
        Invoke-Z30R5Bench r5/core.py
        Invoke-Z30R5Bench r5/build.py
        $FullDisk=$true
    }
    foreach ($case in @('validate','modes','tasks','movie','drive','loop','test_evidence')) {
        Invoke-Z30R5Bench "r5/$case.py"
    }
    if ($FullDisk) {Invoke-Z30R5Bench r5/disk.py}
    Invoke-Z30R5Bench r5/verify.py
} finally {Pop-Location}
