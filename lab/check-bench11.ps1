param([switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30TransitionCheck {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    Invoke-Z30TransitionCheck bench8/audit.py inputs
    Invoke-Z30TransitionCheck bench11/audit.py inputs
    if ($VerifyOnly) {Invoke-Z30TransitionCheck bench11/audit.py check}
    else {
        Invoke-Z30TransitionCheck bench11/profiles.py r7
        Invoke-Z30TransitionCheck bench11/profiles.py r9
        Invoke-Z30TransitionCheck bench11/routes.py r8
        Invoke-Z30TransitionCheck bench11/routes.py r9
        Invoke-Z30TransitionCheck bench11/recovery.py
        Invoke-Z30TransitionCheck bench11/audit.py save
    }
} finally {Pop-Location}
