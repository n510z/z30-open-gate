param([switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30LifecycleCheck {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    Invoke-Z30LifecycleCheck bench8/audit.py inputs
    Invoke-Z30LifecycleCheck bench19/audit.py inputs
    Invoke-Z30LifecycleCheck bench20/audit.py inputs
    if ($VerifyOnly) {Invoke-Z30LifecycleCheck bench20/audit.py check}
    else {
        Invoke-Z30LifecycleCheck bench20/lifecycle.py 1
        Invoke-Z30LifecycleCheck bench20/lifecycle.py 2
        Invoke-Z30LifecycleCheck bench20/audit.py save
    }
} finally {Pop-Location}
