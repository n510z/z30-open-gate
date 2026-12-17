param([switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONHASHSEED='0'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30GeometryCheck {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    Invoke-Z30GeometryCheck bench8/audit.py inputs
    Invoke-Z30GeometryCheck bench19/audit.py inputs
    Invoke-Z30GeometryCheck bench20/audit.py inputs
    Invoke-Z30GeometryCheck bench21/audit.py inputs
    Invoke-Z30GeometryCheck bench22/audit.py inputs
    Invoke-Z30GeometryCheck bench23/audit.py inputs
    Invoke-Z30GeometryCheck bench23/test_compare.py
    if ($VerifyOnly) {Invoke-Z30GeometryCheck bench23/audit.py check}
    else {
        foreach ($v in @(1,2)) {
            Invoke-Z30GeometryCheck bench23/capture.py r18 $v
            foreach ($case in @('raw','tg','once','persistent','late')) {
                Invoke-Z30GeometryCheck bench23/recovery.py r18 $v $case
            }
        }
        Invoke-Z30GeometryCheck bench23/audit.py save
    }
} finally {Pop-Location}
