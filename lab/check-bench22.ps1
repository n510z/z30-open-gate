param([switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONHASHSEED='0'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30RestoreCheck {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    Invoke-Z30RestoreCheck bench8/audit.py inputs
    Invoke-Z30RestoreCheck bench19/audit.py inputs
    Invoke-Z30RestoreCheck bench20/audit.py inputs
    Invoke-Z30RestoreCheck bench21/audit.py inputs
    Invoke-Z30RestoreCheck bench22/audit.py inputs
    if ($VerifyOnly) {Invoke-Z30RestoreCheck bench22/audit.py check}
    else {
        foreach ($v in @(1,2)) {
            Invoke-Z30RestoreCheck bench22/restore.py r16 $v once
            foreach ($case in @('once','persistent','late')) {
                Invoke-Z30RestoreCheck bench22/restore.py r17 $v $case
            }
        }
        Invoke-Z30RestoreCheck bench22/alternate.py r17
        Invoke-Z30RestoreCheck bench22/audit.py save
    }
} finally {Pop-Location}
