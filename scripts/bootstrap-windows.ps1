$ErrorActionPreference = "Stop"

Write-Output "=== Bootstrapping Scientific Research OS (Windows) ==="

$pixiBinDir = Join-Path $env:USERPROFILE ".pixi\bin"
if (-not (Get-Command pixi -ErrorAction SilentlyContinue) -and -not (Test-Path (Join-Path $pixiBinDir "pixi.exe"))) {
    Write-Output "Installing Pixi..."
    irm -useb https://pixi.sh/install.ps1 | iex
}
if ($env:PATH -notlike "*$pixiBinDir*") {
    $env:PATH = "$pixiBinDir;$env:PATH"
}

pixi --version
pixi install
pixi run compile-tokens
pixi run doctor
pixi run pre-commit install

Write-Output "Bootstrap complete. Next: pixi run test"
