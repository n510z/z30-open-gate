param([switch]$VerifyOnly)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:Z30SDK=Join-Path $PSScriptRoot 'r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30FrameBench {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:PYTHONOPTIMIZE) {throw 'Unset PYTHONOPTIMIZE for checks'}
    Invoke-Z30FrameBench bench8/audit.py inputs
    if (!$VerifyOnly) {
        Invoke-Z30FrameBench bench8/mux.py
        foreach ($mode in @(1,2)) {
            foreach ($fault in @('pitch','nal')) {
                Invoke-Z30FrameBench bench8/fault.py $mode $fault
            }
        }
    }
    Invoke-Z30FrameBench bench8/check_mov.py
    if ($VerifyOnly) {Invoke-Z30FrameBench bench8/audit.py check}
    else {Invoke-Z30FrameBench bench8/audit.py save}
} finally {Pop-Location}
