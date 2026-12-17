param([switch]$Rebuild,[switch]$FullDisk)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONHASHSEED='0'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30R19Bench {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    if ($Rebuild) {
        Invoke-Z30R19Bench r19/core.py
        Invoke-Z30R19Bench r19/build.py
        $FullDisk=$true
    }
    foreach ($case in @('validate','modes','tasks','button','menu','movie','drive','loop','test_evidence','mux','check_mov','limits')) {
        Invoke-Z30R19Bench "r19/$case.py"
    }
    if ($FullDisk) {Invoke-Z30R19Bench r19/disk.py}
    Invoke-Z30R19Bench r19/verify.py
} finally {Pop-Location}
