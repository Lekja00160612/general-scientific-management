# Platform, Sync & Safe Backup Guide

## 1. Sync Transport Safety Matrix

| Data Class | Recommended Sync / Backup | Never Do This |
| :--- | :--- | :--- |
| **Plain-Text Vault (`wiki/`, `human-notes/`, `books/*/chapters/`, `code/`)** | Git remote (`GitHub`/`GitLab`) + Obsidian Git / GitSync | Never put `.git/` inside Google Drive Desktop mirror mounts (causes `.git/index.lock` and object corruption). |
| **Zotero Library (`zotero.sqlite`)** | Zotero Native Sync + `research-kit backup --zotero-sqlite ...` (uses hot SQLite `.backup` API) | Never sync live `zotero.sqlite` via Google Drive or Syncthing (triggers SQLite database corruption). |
| **Copyrighted PDFs, EPUBs, `companion-repo/`, `confidential/`** | Gitignored locally + encrypted `restic` / `rclone` archive to Google Drive (`5 TB`) | Never commit `confidential/` or copyrighted `*.pdf`/`*.epub` to Git. |

## 2. Zotero Android Compatibility (Mutual-Exclusion Rule)

- **Recommended Default (Option 1 — Stored Files + WebDAV/Zotero Storage):** Works seamlessly between Zotero 10 Desktop and Zotero Android. `research-kit sync-zotero` resolves `storage:` paths and Local API HTTP enclosures automatically.
- **Alternative (Option 2 — ZotMoov + Syncthing-Fork + Rectoly):** Only for linked-file workflows without WebDAV.
- **CRITICAL WARNING:** **Never** enable ZotMoov on a Zotero Desktop profile that shares Zotero Cloud/WebDAV with Zotero Android—ZotMoov moves attachments out of Zotero storage, stripping Stored Files from Zotero Cloud/WebDAV and deleting them on Zotero Android.

## 3. ChromeOS / Googlebook OS (AVF Debian Linux VM)

- `pixi.toml` supports `linux-aarch64` alongside `win-64`, `linux-64`, and `osx-arm64`.
- Inside the AVF Debian Terminal VM, host/Android `127.0.0.1` ports are isolated: export Zotero collections via `--from-json` into the ChromeOS shared folder (`/mnt/chromeos/...`) when running inside AVF.

## 4. Encrypted Backup Command

```bash
# Dry-run preview (snapshots zotero.sqlite safely and counts gitignored binaries)
pixi run research-kit backup vault-starter --zotero-sqlite ~/Zotero/zotero.sqlite --dry-run

# Push to rclone remote or restic repository
pixi run research-kit backup vault-starter --zotero-sqlite ~/Zotero/zotero.sqlite --remote gdrive:research-os-backups
```
