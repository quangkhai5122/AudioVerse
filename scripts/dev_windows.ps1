param(
    [switch]$SkipTests,
    [switch]$InstallDeps,
    [int]$Port = 8765
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    $VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
    if (-not (Test-Path $VenvPython)) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            py -3.11 -m venv .venv
        } else {
            python -m venv .venv
        }
    }
    if ($InstallDeps) {
        & $VenvPython -m pip install -e '.[dev]'
    }
    if (-not $SkipTests) {
        & $VenvPython scripts/check_repo.py
        & $VenvPython -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"
        Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue
    }
    $env:AUDIOVERSE_ENV = 'demo'
    $env:AUDIOVERSE_DB_PATH = Join-Path $Root 'local_data\audioverse.db'
    $env:AUDIOVERSE_PORT = "$Port"
    Write-Host ""
    Write-Host "AudioVerse Local Demo starting on http://127.0.0.1:$Port/" -ForegroundColor Cyan
    Write-Host "  - Web Player:     http://127.0.0.1:$Port/"
    Write-Host "  - Content Studio: http://127.0.0.1:$Port/studio"
    Write-Host "  - API Docs:       http://127.0.0.1:$Port/docs"
    Write-Host ""
    & $VenvPython -m audioverse.main
} finally {
    Pop-Location
}
