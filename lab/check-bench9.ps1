param([switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30RecoveryCheck {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    Invoke-Z30RecoveryCheck bench8/audit.py inputs
    Invoke-Z30RecoveryCheck bench9/audit.py inputs
    if ($VerifyOnly) {Invoke-Z30RecoveryCheck bench9/audit.py check}
    else {
        Invoke-Z30RecoveryCheck bench9/recovery.py
        Invoke-Z30RecoveryCheck bench9/audit.py save
    }
} finally {Pop-Location}
