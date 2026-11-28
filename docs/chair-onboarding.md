# Complete Initial Setup Guide (`v0.3.0-phase4`)

This guide takes a clean machine to a verified working **Plane 1 Knowledge Vault** and **Plane 2 Paper/Code Workspace** across **Windows 11**, **Linux / WSL2**, **macOS**, **ChromeOS AVF**, and **Android** companions—with **zero local-LLM daemon setup**.

---

## 1. Prerequisites & Tool Matrix

### Core Required Tools (Install Manually Before Bootstrapping)
- **Git** (`>= 2.40`)
- **Pixi** (`https://pixi.sh`) — installed automatically by the bootstrap scripts below if missing.
- **Python 3.12** (`>=3.12,<3.13`) — installed automatically inside `.pixi/` by `pixi install` (`pixi.toml`).
- **Zotero 10 Desktop** & **Obsidian** — for reading, 6-color highlighting, and browsing your Plane 1 vault.

### What `pixi install` Installs Inside `scientific-research-life` (`pixi.toml`)
- **Default environment (`default`):** Python 3.12, `research-kit` (editable inside the repo `.pixi` env), `copier >= 9.3`, `pandoc`, `pre-commit`, `python-pptx`, `pymupdf >= 1.25`, `pymupdf4llm >= 0.0.17`, `ebooklib >= 0.18`, `marimo >= 0.18`, `mystmd >= 1.3`, `matplotlib`, `pillow`, `pyyaml`, `httpx`, `rich`, `sympy`, `typer`, `beautifulsoup4`, `ruff`, `mypy`, `pytest`.
- **Optional vision environment (`pixi install -e vision`, supported on `win-64`, `linux-64`, `osx-arm64` ONLY):** adds `fastembed >= 0.3` (in-process semantic re-ranking for `search --mode hybrid`) and `rapidocr-onnxruntime >= 1.3` (in-process OCR for `split-book --ocr-backend native-vlm`). **Not supported on `linux-aarch64`** (ARM64 ChromeOS AVF).

### External Tools NOT Installed by `pixi.toml` (Install Separately Per OS)
| Tool | Purpose | Required When | Install Hint |
| :--- | :--- | :--- | :--- |
| **`typst` (`>= 0.15`)** | Compiles Plane 2 manuscripts to PDF | Running `research-kit compile-paper` / `pixi run build-paper` | Windows: `winget install Typst.Typst` · macOS/Linux: `brew install typst` or GitHub release binary |
| **LibreOffice (`soffice`)** | Converts `.pptx` -> PDF -> QA PNGs | Running `research-kit build-deck` without `--no-qa` | Windows: LibreOffice installer (`C:\Program Files\LibreOffice\program\soffice.exe` auto-probed) · Linux: `sudo apt install libreoffice` |
| **`rclone` + `restic`** | Encrypted Google Drive backups | Running `research-kit backup --remote restic:rclone:...` | OS package manager (`winget`/`brew`/`apt`) |
| **`qmd`** *(optional)* | External hybrid search backend | Optional override before `fastembed`/BM25 in `search --mode hybrid` | External CLI on `PATH` |
| **`uv`** *(recommended)* | Clean global editable CLI install | Exposing `research-kit` to standalone vaults & projects | `https://docs.astral.sh/uv/` (`winget`/`curl`) |
| **`gh`** *(optional)* | GitHub CLI convenience | Optional remote repo creation; `research-kit` invokes `git` directly | `winget install GitHub.cli` / `brew install gh` / `apt install gh` |

*(Note on `pandoc` and PDF/EPUB helpers: `pandoc`, `pymupdf`, `pymupdf4llm`, and `ebooklib` are already installed inside the repo `.pixi` environment by `pixi.toml`. If you invoke `compile-paper` via a global `uv tool install` without `pandoc` on your system `PATH`, `myst_xref.py` falls back to its built-in pure-Python Markdown-to-Typst converter.)*

---

## 2. Clone & Bootstrap the Chair Blueprint Repo

Clone `scientific-research-life` to a permanent local directory (for example `~/research/scientific-research-life` or `D:\scientific-research-life`).

### Windows 11 (PowerShell)
```powershell
git clone <chair-repo-url> scientific-research-life
cd scientific-research-life
# If PowerShell blocks local scripts, allow for this session:
# Set-ExecutionPolicy -Scope Process Bypass
.\scripts\bootstrap-windows.ps1
```
- **What `scripts/bootstrap-windows.ps1` does:** installs Pixi if absent, adds `%USERPROFILE%\.pixi\bin` to your session `$env:PATH` and persists it to your User `Path` (pass `-NoPersistPath` to skip registry persistence), then runs `pixi install`, `pixi run compile-tokens`, `pixi run doctor`, and `pixi run pre-commit install`. It also prints reminders for external tools (`typst`, `soffice`, `rclone`, `restic`) and `uv tool install --editable .`.
- **Important:** Open a **new** PowerShell terminal afterward so the updated User `Path` takes effect. `.gitattributes` enforces LF (`\n`) line endings across platforms.

### Linux / WSL2 / macOS / ChromeOS AVF (Bash)
```bash
git clone <chair-repo-url> scientific-research-life
cd scientific-research-life
./scripts/bootstrap-linux-or-avf.sh
```
- **What `scripts/bootstrap-linux-or-avf.sh` does:** installs Pixi if absent, exports `$HOME/.pixi/bin` **for the script's subshell only**, then runs `pixi install`, `pixi run compile-tokens`, `pixi run doctor`, and `pixi run pre-commit install`. It does **not** edit `~/.bashrc`/`~/.zshrc` or print external tool reminders.
- Add Pixi permanently to your shell profile if needed:
  ```bash
  echo 'export PATH="$HOME/.pixi/bin:$PATH"' >> ~/.bashrc
  source ~/.bashrc
  ```
- **Optional Vision Environment (`win-64`, `linux-64`, `osx-arm64` only):**
  ```bash
  pixi install -e vision
  ```

### Verify the Blueprint Repo Health
```bash
pixi run format-check
pixi run lint
pixi run test
pixi run validate-vault
```
All four commands must exit `0` (`validate-vault` prints `Summary: 0 error(s), 0 warning(s).`).

---

## 3. Expose `research-kit` to Standalone Vaults & Plane 2 Projects (Critical Dual-Scope Step)

`pyproject.toml` packages `research_kit*` only—**`templates/` lives at the repository root outside Python wheels**, and standalone `templates/plane1-vault/template/pixi.toml.jinja` and `templates/plane2-project/template/pixi.toml.jinja` do **not** declare `research-kit` as a dependency. Because of this:

1. **Global CLI Access (for `scaffold`, Plane 1 vault tasks, `build-paper`, `build-slides`):**
   Install `scientific-research-life` in **editable mode** globally using `uv` (or your global Python `pip`):
   ```bash
   uv tool install --editable /path/to/scientific-research-life
   # Alternative: pip install -e /path/to/scientific-research-life
   ```
   *(Fallback without global install: prefix commands with `pixi run --manifest-path /path/to/scientific-research-life/pixi.toml research-kit ...`.)*

2. **Plane 2 `.pixi` Python Environment (for `pixi run build-artifacts`):**
   Every scaffolded Plane 2 project runs `python notebooks/analysis.py` inside its own `.pixi/` environment, and `notebooks/analysis.py` imports `from research_kit.design_tokens import get_mplstyle_path`. A global `uv tool install` exposes the `research-kit` CLI executable, **not** the Python module inside Plane 2's `.pixi` interpreter. Inside each Plane 2 project (after `pixi install`), either:
   ```bash
   pixi add --pypi --editable "research-kit @ /path/to/scientific-research-life"
   ```
   *(On Windows, use forward slashes, e.g. `"research-kit @ D:/scientific-research-life"`. Do **not** run `pixi run pip install` inside Plane 2—Plane 2's `pixi.toml` omits `pip` from `[dependencies]`, so `pixi run pip` misses `.pixi/` and falls back to host Python or fails. Fallback without modifying `pixi.toml`: run `pixi run --manifest-path /path/to/scientific-research-life/pixi.toml python notebooks/analysis.py`.)*

---

## 4. Platform Specifics & Caveats

| Platform | Required Configuration & Known Caveats |
| :--- | :--- |
| **Windows 11** | Keep `%USERPROFILE%\.pixi\bin` on User `Path`. Use `Set-ExecutionPolicy -Scope Process Bypass` if `bootstrap-windows.ps1` is blocked. Do not disable `.gitattributes` LF rules. LibreOffice fallback checks `C:/Program Files/LibreOffice/program/soffice.exe`. |
| **Linux, WSL2 & macOS (`osx-arm64`)** | Both `default` and `[feature.vision]` are supported on `linux-64` and `osx-arm64`. On WSL2, store Git repos, vaults, and Plane 2 projects on native Linux `ext4` (`~/research/`), **not** `/mnt/c/` (avoids slow I/O and SQLite lock issues). If Zotero 10 runs on the Windows host while your vault runs in WSL2, enable WSL2 mirrored networking (`networkingMode=mirrored` in `%USERPROFILE%\.wslconfig`) so `127.0.0.1:23119` reaches Windows Zotero and set `zotero_storage_dir: "/mnt/c/Users/<WinUser>/Zotero/storage"` in `research-os.local.yml` (or run `sync-zotero` from Windows PowerShell). |
| **ChromeOS AVF (Debian VM)** | `pixi.toml` supports `linux-aarch64` in `default`, **but `[feature.vision]` excludes `linux-aarch64`**—do not run `pixi install -e vision` on ARM64 AVF. Inside AVF, host/Android `127.0.0.1` ports are isolated (`zotero_api_url` cannot reach host Zotero). Note that `sync-zotero --from-json` expects `research_kit`'s internal JSON bundle schema, **not** native Zotero CSL-JSON or Better BibTeX JSON (see [Platform & Sync Guide](platform-and-sync-guide.md)). |
| **Android + Google Drive Sync** | Android has no native Pixi/Python desktop pipeline or Zotero Local API endpoint (`127.0.0.1:23119`); treat Android as a reading, highlighting, and plain-text Obsidian Mobile companion. **Never** place `.git/` or live `zotero.sqlite` inside Google Drive Desktop sync folders. Use Git (GitSync or Termux) for plain-text vaults + Obsidian Mobile, Zotero Android with **Stored Files + Zotero Cloud/WebDAV** (never enable ZotMoov on the same profile), and `restic:rclone:gdrive:...` from desktop for encrypted binary backups. |

---

## 5. Scaffold & Configure Your Plane 1 Knowledge Vault

### 5.1 Scaffold and Initialize Git
```bash
research-kit scaffold vault ../my-research-vault \
  -d chair_name=my-chair \
  -d vault_title="My Research Vault" \
  -d researcher_id=alice \
  -d default_venue=dfg-a4

cd ../my-research-vault
git init
git add .
git commit -m "Initialize Plane 1 OKF vault"
```
Standalone vaults already ship `.gitignore` (excluding `confidential/`, `research-os.local.yml`, `.cache/`, `*.sqlite*`, `.env*`, raw PDFs/EPUBs, `books/*/companion-repo/`, `.obsidian/workspace*.json`), `.gitattributes`, `.geminiignore`, `.agents/skills/`, `AGENTS.md`, and `AI_DISCLOSURE_LOG.tsv`. *(Note: standalone vaults do not ship a `.pre-commit-config.yaml`; run `research-kit check-boundaries` explicitly or copy pre-commit hooks if desired.)*

### 5.2 Shared `research-os.yml` vs. Local Gitignored `research-os.local.yml`
`ResearchOSConfig.load_for_vault()` merges defaults -> `research-os.yml` -> `research-os.local.yml`:

- **`research-os.yml` (committed, shared across chair/devices):**
  `chair_name`, `okf_version: "0.3"`, `books_dir: "books"`, `ocr_backend: "pymupdf4llm"`, `zotero_watch_collections` (`["99_Test-Sandbox", "10_Active-Projects", "20_Reading-Books"]`), `zotero_watch_tags` (`["status/to-digest", "status/reading"]`), `default_venue: "dfg-a4"`, `vault_path: "."`.
- **`research-os.local.yml` (gitignored, per-machine overrides):**
  ```yaml
  researcher_id: "alice"
  ocr_backend: "pymupdf4llm" # or "native-vlm" if vision env is installed
  zotero_api_url: "http://127.0.0.1:23119"
  # zotero_storage_dir: "/mnt/c/Users/alice/Zotero/storage" # optional; defaults to ~/Zotero/storage
  backup_remote: "restic:rclone:gdrive:research-os-backups"
  ```

### 5.3 Air-Gapped `confidential/` Zone
Place NDA/confidential materials only under `confidential/`. Both `.gitignore` and `.geminiignore` (`**/confidential/**`, `**/.cache/**`) exclude it, and `research-kit check-boundaries <paths...> --actor agent --cloud` rejects cloud exposure.

---

## 6. Zotero 10, Obsidian, Google Drive (`restic`), & Coding-Agent / MCP Setup

### 6.1 Zotero 10 Desktop
1. Open **Zotero 10 -> Settings -> Advanced** and enable **"Allow other applications on this computer to communicate with Zotero"** (exposes the Local API on `http://127.0.0.1:23119`).
2. Create the default watch collections (`10_Active-Projects`, `20_Reading-Books`, `99_Test-Sandbox`) and watch tags (`status/to-digest`, `status/reading`)—or customize `zotero_watch_collections` / `zotero_watch_tags` in `research-os.yml`.
3. Optionally install **Better BibTeX** if you manage custom citekeys in Zotero's `Extra` field (`Citation Key: <key>`); otherwise `sync-zotero` uses Zotero 10's native `citationKey` field or falls back to `authorTitleYear`.
4. Use **Stored Files + Zotero Cloud/WebDAV** if syncing with Zotero Android (never mix with ZotMoov; see [Platform & Sync Guide](platform-and-sync-guide.md)).

### 6.2 Obsidian
1. Open `../my-research-vault` via **Open folder as vault** in Obsidian.
2. Enable the bundled 6-color highlight CSS snippet: **Settings -> Appearance -> CSS snippets -> `zotero-6color-highlights`** (located at `.obsidian/snippets/zotero-6color-highlights.css`).
3. Enable the core **Bases** feature/plugin to browse `.obsidian/bases/figures.base` (cards view over `wiki/figures` where `type == "FigureResource"`).
4. Optionally enable **Obsidian Git** for desktop commits/pulls; `.obsidian/workspace*.json` is already gitignored.

### 6.3 Encrypted Google Drive Backups (`rclone` + `restic`)
1. Configure an `rclone` Google Drive remote (`rclone config`, e.g. `gdrive`).
2. Initialize an encrypted `restic` repository once and keep `RESTIC_PASSWORD` **outside Git**:
   ```bash
   export RESTIC_PASSWORD="<strong-passphrase>"
   restic -r rclone:gdrive:research-os-backups init
   ```
3. Set `backup_remote: "restic:rclone:gdrive:research-os-backups"` in `research-os.local.yml`. **Never** omit the `restic:` prefix (or `RESTIC_REPOSITORY`), or `research-kit backup` will fall back to unencrypted `rclone copy` unless the `rclone` remote uses `rclone crypt`.

### 6.4 Coding-Agent & MCP Harness Setup
- **Included automatically in every scaffolded Plane 1 vault:** `AGENTS.md`, `.agents/skills/` (all 8 AAIF skills + `ingest-zotero/references/okf-schemas.md`), and `.geminiignore`.
- **Included automatically in every scaffolded Plane 2 project:** `AGENTS.md` and `.geminiignore`.
- **External / manual harness configuration (NOT shipped in this repo):** `scientific-research-life` does **not** ship `.mcp.json`, `CLAUDE.md`, `.cursorrules`, or preconfigured `zotero-native-mcp` settings. If you use Antigravity, Claude Code, Codex, or Cursor:
  - Open the vault or project root so your agent loads `AGENTS.md` and `.agents/skills/*/SKILL.md`.
  - Configure optional MCP servers (such as `zotero-native-mcp` or Obsidian MCP) in your agent harness's own external config.
  - If your harness does not honor `.geminiignore`, configure equivalent deny rules for `**/confidential/**` and `**/.cache/**` in your harness settings before running cloud models.

---

## 7. Scaffold Your First Plane 2 Project & Run Post-Setup Verification

### 7.1 Scaffold a Plane 2 Project
```bash
research-kit scaffold project ../2026-pilot-study \
  -d project_slug=2026-pilot-study \
  -d project_title="Pilot Computational Study" \
  -d author_name="Alice Researcher" \
  -d plane1_vault_path=../../my-research-vault/wiki

cd ../2026-pilot-study
pixi install
pixi add --pypi --editable "research-kit @ /path/to/scientific-research-life"
```

### 7.2 Verified Post-Setup Verification Commands

Run these checks from your terminal to confirm both Plane 1 and Plane 2 work end-to-end:

1. **Plane 1 Doctor & Preflight (`../my-research-vault`):**
   ```bash
   research-kit doctor ../my-research-vault
   ```
   Expected: `tool:git` and `tool:python` report `ok`; `vault:gitignore` reports `confidential/ ignored`; `repo:gitattributes` reports `ok`; `zotero:local-api` reports `reachable` (when Zotero 10 Desktop is running with Local API enabled) or `unreachable (Zotero closed or Local API off)`; exit code `0`.

2. **Plane 1 OKF + Anti-Slop Validation, Indexing, Search, & Maintenance:**
   ```bash
   research-kit validate-vault ../my-research-vault
   research-kit index-vault ../my-research-vault
   research-kit search ../my-research-vault "Zotero" --mode bm25
   research-kit maintain ../my-research-vault
   research-kit backup ../my-research-vault --dry-run
   ```
   Expected:
   - `validate-vault`: `Summary: 0 error(s), 0 warning(s).` (exit `0`).
   - `index-vault`: `Indexed <N> updated file(s) in ../my-research-vault/.cache/` (`2` on a fresh scaffolded vault; exit `0`).
   - `search ... --mode bm25`: prints a Rich table (`Search (bm25): Zotero`) matching `wiki/index.md` (`BundleIndex`, `machine-confirmed`) (exit `0`).
   - `maintain`: `Maintenance complete: 0 downgraded, <N> indexed, 0 error(s), 0 warning(s).` (exit `0`).
   - `backup --dry-run`: `Backup (DRY-RUN): <N> file(s), <B> byte(s), snapshot=none` (exit `0`).

3. **Plane 2 Artifacts, Paper, & Slide Deck (`../2026-pilot-study`):**
   ```bash
   cd ../2026-pilot-study
   pixi run build-artifacts
   pixi run build-paper          # requires typst >= 0.15 on PATH
   pixi run build-slides -- --no-qa
   # Or with LibreOffice installed for PNG QA at slides/build/qa_slides/slide_*.png:
   # research-kit build-deck slides/deck.yml --vault ../my-research-vault
   ```
   Expected:
   - `build-artifacts` produces `figures/scaling_curve.svg`, `figures/scaling_curve.png`, and `build/results.json`.
   - `build-paper` produces `paper/build/paper.pdf` (using `compile-paper`).
   - `build-slides -- --no-qa` produces `slides/build/deck.pptx` (`Built deck: slides/build/deck.pptx (0 QA PNG(s))`, exit `0`; with `soffice` and without `--no-qa`, renders `slides/build/qa_slides/slide_*.png`).

Next: follow [Concrete Daily Usage Workflows](daily-workflows.md) for your day-to-day research loops.
