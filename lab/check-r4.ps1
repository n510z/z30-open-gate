$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:Z30SDK='r5/sdk-7f42b91b'
$env:Path='C:\msys64\mingw64\bin;'+$env:Path
function Invoke-Z30R4Test {
    py -3.12 -B -u @args
    if ($LASTEXITCODE -ne 0) {throw "Failed $args"}
}
Push-Location -LiteralPath $PSScriptRoot
try {
    Invoke-Z30R4Test Z30-R4/verify.py
    if (!(Test-Path -LiteralPath r4.img)) { Invoke-Z30R4Test r4_disk.py }
    Invoke-Z30R4Test r4/validate.py disk
    Invoke-Z30R4Test r4/compat.py
} finally {Pop-Location}
