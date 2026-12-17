param([switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONHASHSEED='0'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30DMACheck {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    Invoke-Z30DMACheck bench8/audit.py inputs
    Invoke-Z30DMACheck bench19/audit.py inputs
    Invoke-Z30DMACheck bench20/audit.py inputs
    Invoke-Z30DMACheck bench21/audit.py inputs
    Invoke-Z30DMACheck bench22/audit.py inputs
    Invoke-Z30DMACheck bench23/audit.py inputs
    Invoke-Z30DMACheck bench24/audit.py inputs
    Invoke-Z30DMACheck bench25/audit.py inputs
    Invoke-Z30DMACheck bench26/audit.py inputs
    if ($VerifyOnly) {Invoke-Z30DMACheck bench26/audit.py check}
    else {
        foreach ($v in @(1,2)) {Invoke-Z30DMACheck bench26/pipeline.py r19 $v}
        Invoke-Z30DMACheck bench26/audit.py save
    }
} finally {Pop-Location}
