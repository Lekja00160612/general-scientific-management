#!/usr/bin/env bash
set -euo pipefail

echo "=== Bootstrapping Scientific Research OS (Linux / WSL2 / macOS / ChromeOS AVF) ==="

if ! command -v pixi >/dev/null 2>&1; then
  if [ -x "$HOME/.pixi/bin/pixi" ]; then
    export PATH="$HOME/.pixi/bin:$PATH"
  else
    echo "Installing Pixi..."
    curl -fsSL https://pixi.sh/install.sh | sh
    export PATH="$HOME/.pixi/bin:$PATH"
  fi
fi

pixi --version
pixi install
pixi run compile-tokens
pixi run doctor
pixi run pre-commit install

echo "Bootstrap complete. Next: pixi run test"
