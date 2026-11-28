# Chair Onboarding Guide (15-Minute Clone-to-Working Setup)

Every member of the chair clones `scientific-research-life` once and scaffolds their own private **Plane 1 Knowledge Vault** and **Plane 2 Paper/Code Workspaces** with **zero local-LLM daemon setup**.

## 1. Prerequisites (Per Machine)
- **Git** (`>= 2.40`)
- **Pixi** (`https://pixi.sh`) — installs Python 3.12, `marimo`, `pandoc`, `mystmd`, `typst` (`0.15+` or winget), `python-pptx`, `sympy`, `pymupdf4llm`, `ebooklib`, `ruff`, `mypy`, `pytest`.
- **Zotero 10 Desktop** + **Obsidian** (for reading, 6-color highlighting, and browsing your vault).

## 2. Bootstrap the Chair Blueprint Repo

On **Windows PowerShell**:
```powershell
git clone <chair-repo-url> scientific-research-life
cd scientific-research-life
.\scripts\bootstrap-windows.ps1
```

On **Linux / WSL2 / macOS / ChromeOS AVF**:
```bash
git clone <chair-repo-url> scientific-research-life
cd scientific-research-life
./scripts/bootstrap-linux-or-avf.sh
```

## 3. Scaffold Your Personal Vault & First Project
```bash
pixi run research-kit scaffold vault ../my-research-vault -d researcher_id=<your_id>
pixi run research-kit doctor ../my-research-vault
pixi run research-kit validate-vault ../my-research-vault
```

Edit `../my-research-vault/research-os.local.yml` (gitignored) to set your local `zotero_storage_dir` or `backup_remote`.

## 4. Daily PhD Loop (Zero-Daemon)
1. **Curate in Zotero 10:** Tag papers `status/to-digest` or put them in `10_Active-Projects`, highlight with the 6-color grammar.
2. **Stage deterministically:** `pixi run research-kit sync-zotero --vault ../my-research-vault`
3. **Digest & Link:** Run `ingest-zotero` skill in your coding agent -> updates `wiki/literature/` and `wiki/concepts/` (edit-over-add).
4. **Study Books:** Keep everything for a textbook in one extensible folder: `pixi run research-kit init-book ../my-research-vault --book-id <id> --title "<Title>" --source book.pdf --github <url> --with-sqlite`.
5. **Weekly Zero-LLM Maintenance:** `pixi run research-kit maintain ../my-research-vault`
