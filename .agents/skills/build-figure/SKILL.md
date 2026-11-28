---
name: build-figure
description: Author reproducible, colorblind-safe scientific figures styled for DFG A4 or Chair 16:9 presentations, lint them deterministically, and register them in the Lifelong Figure Vault.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit
---

# Build & Register Figure Skill

## Procedure
1. Compile tokens if needed: `pixi run compile-tokens`.
2. In your plotting script or Marimo notebook, resolve the stylesheet portably:
   `from research_kit.design_tokens import get_mplstyle_path`
   `plt.style.use(str(get_mplstyle_path("dfg-a4")))` (or `"chair-slide-16x9"`).
3. Use Crameri (`batlow`, `vik`, `roma`) or `viridis`/`cividis` for continuous fields; never use `jet`/`rainbow` or `text.usetex=True` for editable SVGs.
4. Export both archival vector (`.svg` / `.pdf`) and raster preview (`.png` at >= 300 DPI for `dfg-a4`).
5. Validate deterministically (`.py`, `.svg`, and `.png` are accepted; in standalone vaults/projects invoke `research-kit` directly via editable global install or `--manifest-path <repo>/pixi.toml`):
   - `pixi run research-kit lint-figure <script.py> --venue dfg-a4`
   - `pixi run research-kit lint-figure <figure.svg> --venue dfg-a4`
   - `pixi run research-kit lint-figure <preview.png> --venue dfg-a4`
6. Register into the Lifelong Figure Vault:
   `pixi run research-kit register-figure --vault <vault> --fig-id <id> --title "<title>" --claim "<claim>" --source <script.py> --svg <figure.svg> --png <preview.png> [--pdf <figure.pdf>] [--origin authored|extracted] [--venue dfg-a4|chair-slide-16x9] [--palette okabe-ito] [--citekey <ck>] [--variable <var>] [--tag <tag>] [--git-repo <repo>] [--git-sha <sha>]`
