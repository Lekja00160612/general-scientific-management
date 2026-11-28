param(
    [switch]$NoPersistPath
)

$ErrorActionPreference = "Stop"

Write-Output "=== Bootstrapping Scientific Research OS (Windows) ==="

$pixiBinDir = Join-Path $env:USERPROFILE ".pixi\bin"
if (-not (Get-Command pixi -ErrorAction SilentlyContinue) -and -not (Test-Path (Join-Path $pixiBinDir "pixi.exe"))) {
    Write-Output "Installing Pixi..."
    irm -useb https://pixi.sh/install.ps1 | iex
}
$sessionParts = ($env:PATH -split ";") | Where-Object { $_ }
if ($sessionParts -notcontains $pixiBinDir) {
    $env:PATH = "$pixiBinDir;$env:PATH"
}
if (-not $NoPersistPath) {
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $userParts = @()
    if ($userPath) {
        $userParts = ($userPath -split ";") | Where-Object { $_ }
    }
    if ($userParts -notcontains $pixiBinDir) {
        $newUserPath = if ($userPath) { "$pixiBinDir;$userPath" } else { $pixiBinDir }
        [Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")
        Write-Output "Added $pixiBinDir to User Path (open a new terminal to pick it up)."
    }
}

pixi --version
pixi install
pixi run compile-tokens
pixi run doctor
pixi run pre-commit install

Write-Output "Optional external tools (for paper/slide QA/backups): typst, LibreOffice (soffice), rclone, restic."
Write-Output "To expose research-kit to standalone scaffolded vaults/projects: uv tool install --editable . (or pip install -e .)."
Write-Output "Bootstrap complete. Next: pixi run test"
