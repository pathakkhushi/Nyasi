$ErrorActionPreference = 'Stop'
$nativeLibs = 'F:\NyasiTools\msys64\ucrt64\bin'
if (Test-Path $nativeLibs) {
    $env:WEASYPRINT_DLL_DIRECTORIES = $nativeLibs
    $env:Path = "$nativeLibs;$env:Path"
}
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Create the backend virtual environment first. See README.md.' }
Push-Location $PSScriptRoot
try {
& $python -m uvicorn app.main:app --reload
} finally {
    Pop-Location
}
