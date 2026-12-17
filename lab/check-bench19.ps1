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
    Invoke-Z30TransitionCheck bench19/audit.py inputs
    Invoke-Z30TransitionCheck bench19/compare.py
    if ($VerifyOnly) {Invoke-Z30TransitionCheck bench19/audit.py check}
    else {
        Invoke-Z30TransitionCheck bench19/descriptor.py
        Invoke-Z30TransitionCheck bench19/cold_fault.py timeout
        Invoke-Z30TransitionCheck bench19/cold_fault.py bus
        Invoke-Z30TransitionCheck bench19/cold.py 1
        Invoke-Z30TransitionCheck bench19/cold.py 2
        Invoke-Z30TransitionCheck bench19/profiles.py r7
        Invoke-Z30TransitionCheck bench19/profiles.py r16
        Invoke-Z30TransitionCheck bench19/guard.py
        Invoke-Z30TransitionCheck bench19/denied.py
        Invoke-Z30TransitionCheck bench19/recovery.py
        Invoke-Z30TransitionCheck bench19/repeat.py
        Invoke-Z30TransitionCheck bench19/storage.py
        Invoke-Z30TransitionCheck bench19/rs_fault.py 1
        Invoke-Z30TransitionCheck bench19/rs_fault.py 2
        Invoke-Z30TransitionCheck bench19/capacity.py 1
        Invoke-Z30TransitionCheck bench19/capacity.py 2
        Invoke-Z30TransitionCheck bench19/audit.py save
    }
} finally {Pop-Location}
