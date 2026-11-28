# Platform, Sync & Safe Backup Guide

This guide covers cross-platform operation across **Windows 11**, **Linux / WSL2**, **ChromeOS AVF**, and **Android**, plus safe Git sync and encrypted off-Git backups to Google Drive.

## 1. Sync Transport Safety Matrix

| Data Class | Recommended Sync / Backup | Never Do This |
| :--- | :--- | :--- |
| **Plain-Text Vault & Curated Figures (`wiki/`, `wiki/figures/`, `assets/figures/`, `human-notes/`, `books/*/chapters/`, `code/`)** | Git remote (`GitHub`/`GitLab`) + Obsidian Git / Android GitSync / Termux | Never put `.git/` inside Google Drive Desktop mirror mounts (causes `.git/index.lock` and object corruption). |
| **Zotero Library (`zotero.sqlite`)** | Zotero Native Sync + `research-kit backup ... --zotero-sqlite ...` (hot SQLite `.backup()` snapshot) | Never sync live `zotero.sqlite` via Google Drive Desktop or Syncthing (triggers SQLite database corruption). |
| **Copyrighted PDFs, EPUBs, Extracted Paper Figures, `companion-repo/`, `confidential/`** | Gitignored locally + encrypted `restic` over `rclone` archive to Google Drive (`5 TB`) | Never commit `confidential/`, `research-os.local.yml`, or copyrighted `*.pdf`/`*.epub` to Git. |

Vault `.gitignore` rules (in both `templates/plane1-vault/template/.gitignore` and `vault-starter/`) automatically exclude `.cache/`, `*.sqlite`, `*.sqlite3`, `confidential/`, `research-os.local.yml`, `.env*`, `raw/**/*.pdf`, `raw/books/**/*.epub`, `raw/papers/**/extracted_figures/`, `books/*/source/*.pdf`, `books/*/source/*.epub`, `books/*/companion-repo/`, `books/*/data/*.duckdb*`, and `.obsidian/workspace*.json`.

## 2. Platform-Specific Setup & Operational Notes

### Windows 11
- **Pixi & PATH:** `.\scripts\bootstrap-windows.ps1` adds `%USERPROFILE%\.pixi\bin` to your User `Path` (unless `-NoPersistPath` is passed). Open a new terminal before running `pixi` or `research-kit`.
- **Line Endings:** `.gitattributes` enforces `* text=auto eol=lf` so cross-OS collaboration with Linux/WSL2/macOS/Android stays free of CRLF noise.
- **Zotero & LibreOffice:** `zotero_api_url` defaults to `http://127.0.0.1:23119`, `zotero_storage_dir` falls back to `~/Zotero/storage`, and `doctor` / `build-deck` automatically probe `C:/Program Files/LibreOffice/program/soffice.exe` if `soffice` is not on `PATH`.

### Linux & WSL2
- **Filesystem Placement (WSL2):** Keep Git repositories, Plane 1 vaults, and Plane 2 projects on the native Linux `ext4` filesystem (e.g., `~/research/`) rather than `/mnt/c/`—SQLite (`research_fts.sqlite`), `git`, and Pixi environments are dramatically faster and avoid cross-filesystem lock quirks.
- **Zotero Local API Across WSL2 <-> Windows Host:** By default `zotero_api_url` is `http://127.0.0.1:23119` and `zotero_storage_dir` defaults to `~/Zotero/storage`. If Zotero 10 runs on the Windows host while your vault runs in WSL2:
  - Enable WSL2 **mirrored networking** (`networkingMode=mirrored` in `%USERPROFILE%\.wslconfig`) so `127.0.0.1:23119` reaches Windows Zotero, and set `zotero_storage_dir: "/mnt/c/Users/<WinUser>/Zotero/storage"` in gitignored `research-os.local.yml`; **or**
  - Run `research-kit sync-zotero` from Windows PowerShell against the same Git-synced vault (or stage via `--from-json` bundle).

### ChromeOS / Googlebook OS (AVF Debian Linux VM)
- **Architecture & `[feature.vision]` Exclusion:** `pixi.toml` supports `linux-aarch64` alongside `win-64`, `linux-64`, and `osx-arm64` for the `default` environment. However, `[feature.vision]` (`fastembed` and `rapidocr-onnxruntime`) explicitly targets `["win-64", "linux-64", "osx-arm64"]` only and **excludes `linux-aarch64`**. On ARM64 AVF VMs, do **not** run `pixi install -e vision`; use BM25/exact/graph search (`search --mode bm25|exact|graph`) and `ocr_backend: "pymupdf4llm"`.
- **`127.0.0.1` Isolation & `--from-json` Schema Limitation:** Inside the AVF Debian Terminal VM, host/Android `127.0.0.1` ports are isolated from the VM, so Zotero's Local API (`127.0.0.1:23119`) is unreachable from inside AVF. When using `research-kit sync-zotero --vault <vault> --from-json <bundle.json>` (e.g., via ChromeOS shared folder `/mnt/chromeos/...`), note that `research_kit/pipelines/zotero_sync.py` expects a **custom internal JSON bundle schema**:
  - Either a JSON list of bundle objects: `[{"item": {...}, "collections": [...], "pdf_path": "...", "annotations": [...]}]`
  - Or `{"items": [{...}]}` where each item carries optional `"collections"`, `"pdf_path"`, `"enclosure_url"`, `"attachment_key"`, and `"annotations"` keys.
  - **Gap:** Native Zotero CSL-JSON and Better BibTeX JSON exports are **not** directly accepted by `--from-json` without a converter script.

### Android (Zotero Android + Obsidian Mobile)
- **Zotero Android Mutual-Exclusion Rule:**
  - **Recommended Default (Option 1 — Stored Files + Zotero Cloud / WebDAV):** Works seamlessly between Zotero 10 Desktop and Zotero Android. `research-kit sync-zotero` resolves `storage:` paths and Local API HTTP enclosures automatically.
  - **Alternative (Option 2 — ZotMoov + Syncthing-Fork + Rectoly):** Only for linked-file desktop/mobile workflows without WebDAV.
  - **CRITICAL WARNING:** **Never** enable ZotMoov on a Zotero Desktop profile that shares Zotero Cloud or WebDAV with Zotero Android—ZotMoov moves attachments out of Zotero storage, stripping Stored Files from Zotero Cloud/WebDAV and deleting them on Zotero Android.
- **Obsidian Mobile & Git Sync:** Clone your plain-text Plane 1 vault on Android using **GitSync** or **Termux** (`git`), and open it in Obsidian Mobile. Because `.gitignore` excludes `.obsidian/workspace*.json`, `.cache/`, `confidential/`, `research-os.local.yml`, and raw PDFs/EPUBs, mobile workspace state will not pollute desktop Git history.
- **Google Play Books Gap:** There is currently **no** automated `rclone` Google Play Books pull or parser in `research-kit`. Export EPUB/PDF annotations manually on desktop and feed clean PDF/EPUB sources into `research-kit init-book`.

## 3. Encrypted Backup (`restic` + `rclone`)

`research-kit backup` collects `raw/papers/` (including gitignored PDFs and `extracted_figures/`), `confidential/`, `<books_dir>/*/source/`, and an optional hot `sqlite3.backup()` snapshot of `--zotero-sqlite` (staged at `.cache/zotero-backup.sqlite`). Curated Lifelong Figure Vault assets (`wiki/figures/` and `assets/figures/`) are **not** included in `research-kit backup`—they are tracked and synced via Git.

> **SECURITY WARNING (`research_kit/pipelines/backup_and_doctor.py`):**  
> `research-kit backup` invokes encrypted `restic` **only** when `--remote` (or `backup_remote` in `research-os.local.yml`) starts with `restic:` **or** `RESTIC_REPOSITORY` is set in the environment (together with `RESTIC_PASSWORD` or `RESTIC_PASSWORD_FILE`).  
> If you omit `restic:` and `RESTIC_REPOSITORY` (for example passing `--remote gdrive:research-os-backups`), `research-kit backup` falls back to plain `rclone copy`, which uploads `confidential/`, `raw/papers/`, and `<books_dir>/*/source/` **unencrypted** unless your `rclone` remote is already configured as an `rclone crypt` remote.

### One-Time `restic` Initialization

1. Configure your Google Drive `rclone` remote (`rclone config`, e.g., named `gdrive`).
2. Store your `restic` passphrase **outside Git** (e.g., in an OS keyring, password manager, or gitignored `.env` loaded into `RESTIC_PASSWORD` / `RESTIC_PASSWORD_FILE`).
3. Initialize the repository once:

```bash
export RESTIC_PASSWORD="<strong-passphrase-stored-outside-git>"
restic -r rclone:gdrive:research-os-backups init
```

### Dry-Run & Encrypted Backup Commands

```bash
# Dry-run preview (snapshots zotero.sqlite safely and counts gitignored binaries)
research-kit backup <vault> --zotero-sqlite ~/Zotero/zotero.sqlite --dry-run

# Encrypted restic backup over rclone to Google Drive
research-kit backup <vault> \
  --zotero-sqlite ~/Zotero/zotero.sqlite \
  --remote restic:rclone:gdrive:research-os-backups
```

You can also store `backup_remote: "restic:rclone:gdrive:research-os-backups"` in your gitignored `<vault>/research-os.local.yml` and omit `--remote` on daily runs. (Inside a checkout of `scientific-research-life`, prefix commands with `pixi run`.)
