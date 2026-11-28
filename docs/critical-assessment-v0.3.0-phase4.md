# Critical Assessment: `scientific-research-life` (`v0.3.0-phase4`)

**Audit Date:** 2026-11-28  
**Target:** `d:\scientific-research-life` (post-Milestone M1/M2 repository state)  
**Baseline Reference:** [`docs/architecture-assessment-and-master-plan.md`](architecture-assessment-and-master-plan.md) (`2026-11-27` historical snapshot) and chair-blueprint criteria.

---

## Executive Verdict: Is It Really Fully Done?

**No — `scientific-research-life` (`v0.3.0-phase4`) is not fully done as a frictionless, end-to-end standalone chair operating system.**

At the same time, the **repo-local deterministic core engine is genuine, cohesive, well-typed, and verified**:
- **`25` Python modules** (`research_kit/`), **`27` Typer CLI subcommands** (`research_kit/cli.py`), **`13` Pixi tasks** (`pixi.toml:47-60`), **`8` AAIF agent skills** (`.agents/skills/`), **`42` passing pytest tests** (`tests/`, `12` files), and **`0 error(s), 0 warning(s)`** on `pixi run validate-vault`.
- All Milestone **M1** code/validator/template/bootstrap bug fixes and Milestone **M2** documentation/skill reconciliations are verified in place.

What keeps the project short of *"fully done"* is a set of **real packaging, pipeline, test-coverage, and operational-ergonomics gaps** intentionally left open for future work rather than disguised behind stubbed docs:
1. **`templates/` is excluded from built Python wheels** (`pyproject.toml:31-37`), forcing standalone vaults and Plane 2 projects into a manual dual-scope editable installation (`uv tool install --editable` + `pixi add --pypi --editable`).
2. **`compile-paper` bypasses `mystmd` and ignores `paper/references.bib`** (`research_kit/pipelines/myst_xref.py:149-270`)—no `--citeproc` or Typst `#bibliography(...)` is emitted.
3. **`needs_math_ocr` is a dead flag** (`research_kit/pipelines/zotero_sync.py:228-229, 530`), PDF figure extraction captures **embedded raster bitmaps only** (`:238-261`), and `--from-json` requires an internal wrapper schema (`:449, 551-581`) rather than native Zotero/BBT JSON.
4. **`search --mode hybrid` silently degrades to BM25** with zero notice when `qmd` and `[feature.vision]` (`fastembed`) are absent (`research_kit/pipelines/search_index.py:300-330`), and `linux-aarch64` (ChromeOS AVF) is explicitly excluded from `[feature.vision]` (`pixi.toml:36-37`).
5. **External/integration tests rely heavily on mocks** (`httpx.MockTransport`, `fake_soffice`, monkeypatched `rclone`, monkeypatched `typst`, local git upstream), with **`0` `@pytest.mark.live_zotero` tests** despite the marker in `pyproject.toml:72-73`.
6. **Boundary enforcement is pre-commit/CI-gated (`--staged`)** rather than live runtime sandboxing, and standalone vaults do not ship `.pre-commit-config.yaml`, `.mcp.json`, or `CLAUDE.md`.

Every section below separates observations strictly into:
1. **Verified Working Capabilities**
2. **M1/M2 Remediated Items**
3. **Remaining Gaps, Stubs, Mocks & Failure Modes**

---

## 1. Repository Baseline & Observed Verification Outputs

### 1.1 Verified Working Capabilities
- **Package structure (`research_kit/`):** **25** `.py` files total (21 functional modules + 4 `__init__.py` files, with `design_tokens/__init__.py` providing runtime style-path helpers):
  - Top-level (`5`): `__init__.py`, `cli.py` (`717` lines), `config.py` (`108` lines), `frontmatter.py` (`63` lines), `models.py` (`46` lines).
  - `design_tokens/` (`2` + tokens): `__init__.py` (`24` lines), `compile_tokens.py` (`171` lines), `tokens.yml` (`99` lines), and `7` compiled artifacts under `research_kit/design_tokens/compiled/` (`paper-dfg-a4.mplstyle`, `paper-chair-slide-16x9.mplstyle`, `paper-nature.mplstyle`, `paper-ieee.mplstyle`, `myst-theme-tokens.yml`, `deck-theme.json`, `veusz-default.vst`).
  - `pipelines/` (`12`): `__init__.py`, `backup_and_doctor.py` (`254` lines), `book_capsule.py` (`431` lines), `deck_builder.py` (`526` lines), `feynman_probe.py` (`93` lines), `figure_catalog.py` (`254` lines), `goals.py` (`104` lines), `graduate.py` (`212` lines), `myst_xref.py` (`270` lines), `search_index.py` (`330` lines), `vault_indexes.py` (`151` lines), `zotero_sync.py` (`613` lines).
  - `validators/` (`6`): `__init__.py`, `check_boundaries.py` (`172` lines), `disclosure_log.py` (`85` lines), `lint_figures.py` (`291` lines), `lint_slop.py` (`224` lines), `validate_okf.py` (`827` lines).
- **CLI subcommands (`research_kit/cli.py`):** **27** `@app.command(...)` subcommands:
  `compile-tokens` (`:70`), `validate-vault` (`:78`), `promote-trust` (`:118`), `lint-figure` (`:136`), `check-boundaries` (`:163`), `sync-zotero` (`:189`), `register-figure` (`:233`), `init-book` (`:286`), `split-book` (`:318`), `sync-book-repo` (`:334`), `validate-book` (`:348`), `doctor` (`:365`), `maintain` (`:385`), `backup` (`:400`), `index-vault` (`:427`), `rebuild-indexes` (`:437`), `build-xref` (`:448`), `compile-paper` (`:458`), `graduate` (`:473`), `build-deck` (`:500`), `probe` (`:531`), `add-goal` (`:548`), `list-goals` (`:571`), `scaffold` (`:588`), `search` (`:622`), `log-disclosure` (`:675`), `render-disclosure` (`:707`).
- **Observed runtime checks (post-M1/M2 in `d:\scientific-research-life`):**
  - `pixi run format-check`: `37 files already formatted` (exit `0`).
  - `pixi run lint`: `ruff check research_kit tests` -> `All checks passed!`; `mypy research_kit` (`strict = true`) -> `Success: no issues found in 25 source files` (exit `0`).
  - `pixi run test`: `42 passed` across `12` test files (exit `0`).
  - `pixi run validate-vault`: `Summary: 0 error(s), 0 warning(s).` (exit `0`).
  - `pixi run doctor`: `tool:git`, `tool:python`, `tool:pixi`, `tool:typst`, `tool:pandoc` -> `ok`; `tool:soffice`, `tool:rclone`, `tool:restic`, `tool:qmd` -> `missing-optional`; `pkg:fastembed` -> `ok` (`not-installed (optional vision env)`); `zotero:local-api` -> `info` (`reachable`); `vault:gitignore` -> `ok` (`confidential/ ignored`); `repo:gitattributes` -> `ok` (`.gitattributes`) (exit `0`).
  - `tests/test_cli_and_integration.py:40-55` (`test_compiled_tokens_up_to_date_and_lf`) confirms all `7` committed files in `research_kit/design_tokens/compiled/` match `compile_tokens()` byte-for-byte with LF (`\n`) endings.

---

## 2. Collaboration, Efficiency & Cognitive Off-Loading

### 2.1 Verified Working Capabilities
- **Three-Zone + Book Capsule boundaries (`research_kit/validators/check_boundaries.py:85-158`):** Enforces read-only `raw/` (`BOUNDARY-RAW-IMMUTABLE`) and `<books_dir>/<id>/source/` (`BOUNDARY-BOOK-SOURCE-IMMUTABLE`) for `--actor agent`, read-only `human-notes/` (`BOUNDARY-HUMAN-NOTES-READONLY`) for any non-`human` actor, and air-gapped `confidential/` (`BOUNDARY-CONFIDENTIAL-AIRGAP`) when `--cloud` is enabled. Non-vault data paths (`experiments/raw/`, `src/raw/`) are allowlisted (`:15, 54-61`).
- **Sovereign human review & queues:**
  - `wiki/review-queue.md` (`validate_okf.py:791-827`) separates **5** actionable buckets: *Trust-Downgraded / Integrity Errors*, *Red-Highlight Contradictions & Skepticism*, *Pending Verification*, *Expired `stale_after` Knowledge*, and *Auto-Confirmed Figure Resources* (segregated to reduce review noise).
  - `wiki/inbox-queue.md` (`zotero_sync.py:584-613`) queues newly staged citekeys for bounded digestion and skips unchanged items via `content_sha256` (`:480-499`).
  - `promote_to_human_reviewed` (`validate_okf.py:80-131`) stamps `verified_by: human:<id>`, `verified_date`, and canonical body SHA-256 (`verified_hash`); `downgrade_if_hash_stale` (`:134-149`) and `validate-vault --downgrade-stale` (`cli.py:86-101`) automatically demote edited cards back to `unverified`.
- **Conflict-resistant logs & disclosure (`vault_indexes.py:30-52`, `disclosure_log.py:9-85`):** Appends activity entries to monthly/researcher-sharded `wiki/logs/YYYY-MM-<researcher_id>.md` rather than a single shared log file, and records/renders AI disclosures via `AI_DISCLOSURE_LOG.tsv` (`log-disclosure` / `render-disclosure` supporting `dfg`, `elsevier`, `springer`, `nih`, `nsf`).

### 2.2 M1/M2 Remediated Items
- `validate_okf.py:377`: Exempted `BundleIndex` (`wiki/figures/index.md`) from `review_unverified` in `wiki/review-queue.md`.
- `vault_indexes.py:63-64, 121-140`: Updated `rebuild_vault_indexes` to honor `cfg.books_dir` and index `<books_dir>/*/chapters/*.md` under `## Book Chapters`.
- `vault-starter/`: Added `AI_DISCLOSURE_LOG.tsv` and `wiki/inbox-queue.md`, synced `research-os.yml` and `AGENTS.md`, and cleaned stale `wiki/figures/index.md` from `wiki/review-queue.md`.

### 2.3 Remaining Gaps, Stubs, Mocks & Failure Modes
- **Shared-file Git conflict hotspots:** Even with sharded `wiki/logs/YYYY-MM-<researcher_id>.md`, concurrent authors merging branches that add/modify cards still collide on `wiki/index.md`, `wiki/figures/index.md`, `wiki/review-queue.md`, and `AI_DISCLOSURE_LOG.tsv` unless teammates routinely pull and re-run `research-kit rebuild-indexes <vault>`.
- **Deferred inbox pruning:** `wiki/inbox-queue.md` only prunes digested citekeys (`wiki/literature/<citekey>.md`) on the **next** `sync-zotero` run (`zotero_sync.py:539-541, 600`), not when `ingest-zotero` finishes or when `validate-vault` / `rebuild-indexes` runs.
- **Persistent human cognitive load:** Researchers still must manually apply Zotero 10's 6-color highlights, author sovereign `human-notes/`, write 3–5 line Feynman explanations, execute `promote-trust --human <id>`, manually enable Obsidian CSS snippets/Bases, and remember to run `log-disclosure` after manual/agent skills (`graduate` logs automatically, whereas `ingest-zotero` relies on the agent/human calling `log-disclosure`).

---

## 3. Platform Support & Sync Reality

### 3.1 Verified Working Capabilities
- **Multi-architecture Pixi matrix (`pixi.toml:6`):** `default` environment explicitly targets `win-64`, `linux-64`, `linux-aarch64`, and `osx-arm64`.
- **LF & cross-OS path discipline:** `.gitattributes` enforces `* text=auto eol=lf`; Python writers use `write_utf8_lf` (`frontmatter.py`) and POSIX slashes (`as_posix()`). `backup_and_doctor.py:41, 44` probes `~/.pixi/bin/pixi.exe` and `C:/Program Files/LibreOffice/program/soffice.exe`.
- **Safe binary/SQLite backup primitives (`backup_and_doctor.py:115-227`):** `snapshot_zotero_sqlite` uses read-only SQLite `.backup()` to `.cache/zotero-backup.sqlite`; `run_backup` refuses to write inside `.git` (`:141-143`); `.gitignore` (`templates/plane1-vault/template/.gitignore:1-15`) excludes PDFs, EPUBs, `extracted_figures/`, `companion-repo/`, `*.sqlite*`, `confidential/`, `.cache/`, `research-os.local.yml`, and `.obsidian/workspace*.json`.

### 3.2 M1/M2 Remediated Items
- **`run_backup` multi-book & custom `books_dir` fix (`backup_and_doctor.py:145-160, 199-217`):** Preserves vault-relative paths (e.g., `library/books/book-a/source`, `library/books/book-b/source`, `.cache`) on `rclone copy` instead of colliding at `<remote>/source`.
- **Windows bootstrap hardening (`scripts/bootstrap-windows.ps1:1-39`):** Added `-NoPersistPath`, idempotent User `Path` persistence, and operator reminders for `typst`, `soffice`, `rclone`/`restic`, and `uv tool install --editable .`.
- **Platform & Sync documentation (`docs/platform-and-sync-guide.md`, `docs/chair-onboarding.md`):** Documented WSL2 `ext4` + `networkingMode=mirrored`, Zotero Android Stored Files vs. ZotMoov mutual exclusion, and `restic:` encryption warnings.

### 3.3 Remaining Gaps, Stubs, Mocks & Failure Modes
- **Unverified live OS targets in CI/audit:** `.github/workflows/ci.yml:11-12` tests only `ubuntu-latest` (`linux-64`) and `windows-latest` (`win-64`). `osx-arm64`, WSL2 mirrored networking, ChromeOS AVF (`linux-aarch64`), and Android mobile apps were not executed live in CI or during this audit.
- **ChromeOS AVF (`linux-aarch64`) exclusions & isolation:**
  - `pixi.toml:36-37` explicitly restricts `[feature.vision]` (`fastembed`, `rapidocr-onnxruntime`) to `["win-64", "linux-64", "osx-arm64"]`, excluding `linux-aarch64`.
  - Inside AVF's Debian VM, host/Android `127.0.0.1` ports are isolated (`127.0.0.1:23119` unreachable), forcing `sync-zotero --from-json`—which rejects native Zotero CSL-JSON and Better BibTeX JSON (`zotero_sync.py:449, 551-581`).
- **Android & Google Drive sharp edges:**
  - Android has no native `pixi`/`research-kit` runtime and relies on GitSync/Termux + Obsidian Mobile + Zotero Android **Stored Files + WebDAV** (irreconcilable with desktop ZotMoov).
  - **Silent unencrypted `rclone` fallback (`backup_and_doctor.py:183-217`):** `run_backup` invokes `restic` **only** if `--remote` / `backup_remote` begins with `restic:` or `RESTIC_REPOSITORY` is set. Omitting `restic:` silently runs plain `rclone copy`, uploading `confidential/`, `raw/papers/`, and `<books_dir>/*/source/` **unencrypted** unless the `rclone` remote itself uses `rclone crypt`.
- **Linux/AVF bootstrap gap (`scripts/bootstrap-linux-or-avf.sh:1-22`):** Exports `$HOME/.pixi/bin` only inside the script subshell (`:8, 12`) without persisting to `~/.bashrc`/`~/.zshrc` and omits external-tool / `uv tool install` guidance.

---

## 4. Long-Term Maintainability & Agent vs. Zero-Agent Automation

### 4.1 Verified Working Capabilities
- **Daemon-free simplicity (`research_kit/config.py:1, 37`):** Zero local-LLM daemon or background server is required; legacy `local_llm_*` and `hardware_profile` YAML keys are ignored cleanly for backward compatibility.
- **Strict separation of deterministic CLI vs. bounded agent skills:** `27` zero-LLM subcommands handle all file staging, hashing, validation, indexing, compilation, and disclosure logging, while `8` portable AAIF skills under `.agents/skills/` handle synthesis and drafting.
- **CI & repo-root gates:** `.github/workflows/ci.yml:19-28` runs `compile-tokens`, `format-check`, `lint` (`ruff` + `mypy --strict`), `test`, and `validate-vault` across Ubuntu and Windows; `.pre-commit-config.yaml:1-28` runs local `ruff`, `mypy`, `validate-vault`, and `check-boundaries`.

### 4.2 M1/M2 Remediated Items
- **AAIF skill & charter parity (`tests/test_skills_aaif.py:19-86`):** Enforces `< 150`-line `AGENTS.md` charters across repo root, `vault-starter/`, and `templates/plane1-vault/`, zero `wiki/log.md` drift, LF-only endings, all `8` OKF word budgets, and `9/9` byte-for-byte SHA-256 parity between `.agents/skills/` and `templates/plane1-vault/template/.agents/skills/`.
- **Template `pixi.toml.jinja` comments:** Clarified editable `research-kit` installation (`"research-kit @ <repo>"` in Plane 2 without invalid `pip install -e` calls).

### 4.3 Remaining Gaps, Stubs, Mocks & Failure Modes
- **Version skew:** `pyproject.toml:7` declares `version = "0.1.0"`, whereas `pixi.toml:3` declares `version = "0.3.0"` and the milestone targets `v0.3.0-phase4`.
- **`templates/` omitted from built Python wheels (`pyproject.toml:31-37`):** `packages.find` includes `research_kit*` and `package-data` includes only `research_kit.design_tokens` (`tokens.yml`, `compiled/*`), with no `MANIFEST.in`. `cli.py:59` (`_TEMPLATES_ROOT = Path(__file__).resolve().parent.parent / "templates"`) and `myst_xref.py:22-28` (`DEFAULT_DFG_TEMPLATE`) assume an **editable source checkout**; non-editable `pip install .` or wheel installs break `scaffold` and `compile-paper`.
- **Manual dual-scope editable installation for standalone workspaces:** Neither `templates/plane1-vault/template/pixi.toml.jinja` (`:1-18`) nor `templates/plane2-project/template/pixi.toml.jinja` (`:1-23`) declares `research-kit` in `[pypi-dependencies]`, and Plane 2 omits `pip`. Every researcher must perform **both** `uv tool install --editable <repo>` (global CLI) **and** `pixi add --pypi --editable "research-kit @ <repo>"` inside each Plane 2 project so `notebooks/analysis.py` can import `research_kit.design_tokens`.
- **External tools outside Pixi (`backup_and_doctor.py:38-48`):** While `pandoc` is bundled via conda-forge (`pixi.toml:13`), `typst`, `soffice`, `rclone`, `restic`, `qmd`, Zotero 10, Obsidian, and `gh` remain host-managed dependencies.
- **Pre-commit-only boundary enforcement (no live agent sandbox):**
  - `.pre-commit-config.yaml:26` executes `check-boundaries --staged --actor human` (blocking `confidential/`, allowing `human-notes/`, `raw/`, `books/*/source/`).
  - `pixi.toml:60` (`ci-agent-boundaries`) runs `--staged --actor agent --cloud`, which only inspects **git-staged** paths on manual/CI invocation.
  - Standalone scaffolded vaults and Plane 2 projects do **not** ship `.pre-commit-config.yaml`, and nothing at the OS/tool-call level prevents an LLM agent from editing `raw/` or `human-notes/` or reading `confidential/` (`.geminiignore` is harness-specific).

---

## 5. Tech Stack Choices & Unexploited Alternatives

| Technology | Current Implemented State | Verified Gap / Unexploited Alternative |
| :--- | :--- | :--- |
| **`mystmd` (`>=1.3`, `pixi.toml:31`)** | Installed in repo `.pixi`; used only as schema inspiration for `paper/myst.yml` and `wiki/myst.xref.json`. | Direct `myst build --typst` fails on local `references.plane1` directory paths and local `template: ../../templates/typst/dfg-a4` in `templates/plane2-project/template/paper/myst.yml.jinja:10-16`. `compile_paper_typst_pdf` (`myst_xref.py:149-270`) bypasses `mystmd` via `pandoc` (or pure-Python `#`/`##`/`###` + `![]()` fallback) + `typst compile`, and **ignores `paper/references.bib`, `--citeproc`, and Typst `#bibliography(...)`**. |
| **`qmd` + `fastembed` (`search_index.py:257-330`)** | Four-route retrieval tries `qmd` CLI -> CPU `fastembed.TextEmbedding` re-ranking over `limit * 3` BM25 hits -> SQLite FTS5 BM25. | `qmd` is external (`missing-optional`), `fastembed` is isolated in `[feature.vision]` (`pixi.toml:36-41`, unsupported on `linux-aarch64`), and `except Exception: pass` (`:327-328`) **silently falls back to BM25** with no user warning. `graph_neighbors` (`:232-254`) and `build_vault_xref` (`myst_xref.py:31-85`) scan `wiki/` only, omitting `<books_dir>/*/chapters/`. |
| **`RapidOCR` (`rapidocr-onnxruntime`, `book_capsule.py:30-46, 93-96`)** | Wired as `ocr_backend="native-vlm"` inside `_maybe_native_vlm_ocr`. | Runs plain-text `RapidOCR` (not VLM/LaTeX equation recovery) and triggers **only** when `len(md_text) < 40` (blank/scanned pages, never math-dense PDFs). Meanwhile, `zotero_sync.py:228-229, 530` sets `needs_math_ocr` (`math_hits >= 8`), which **no code reads**, and `cli.py:321` (`split-book`) ignores `book.yml`/`ResearchOSConfig` `ocr_backend`. |
| **`zotero-native-mcp` & `zotero.sqlite`** | `snapshot_zotero_sqlite` (`backup_and_doctor.py:115-128`) snapshots `zotero.sqlite` for `backup` only. | Repo ships **zero** `.mcp.json`, `CLAUDE.md`, or `.cursorrules`. `zotero_sync.py` has **no** offline read-only `zotero.sqlite` sync fallback when Zotero Desktop is closed. |
| **Obsidian Bases & CSS (`vault-starter/.obsidian/`)** | Ships `bases/figures.base` (`figure_catalog.py:233-254`) and `snippets/zotero-6color-highlights.css`. | Both require manual Obsidian UI enablement; no Obsidian CLI automation or community plugin manifest (e.g., Obsidian Git) is preconfigured. |

---

## 6. Project Structure, Data/Guideline Clarity & AI Understandability

### 6.1 Verified Working Capabilities & M1/M2 Remediations
- **Concise, non-contradictory AI charters:** `AGENTS.md` (`34` lines), `templates/plane1-vault/template/AGENTS.md.jinja` (`27` lines), and `vault-starter/AGENTS.md` (`27` lines) align on the 3-Zone + Book Capsule boundaries, Trust Tiers, and all `8` OKF word budgets / `2` H2 limits, while `templates/plane2-project/template/AGENTS.md` (`6` lines) focuses cleanly on Plane 2 workspace rules (`notebooks/analysis.py`, `src/`, `pixi run build-artifacts`, `confidential/`, `project-deps.toml`) without contradiction.
- **Reconciled AAIF skills & schemas:** All `8` skills (`build-deck`, `build-figure`, `correct-audit`, `feynman-probe`, `graduate-project`, `ingest-zotero`, `study-book`, `wiki-maintain`) plus `ingest-zotero/references/okf-schemas.md` (`141` lines covering all `9` `OKF_ALLOWED_TYPES`) are byte-for-byte identical and LF-only between `.agents/skills/` and `templates/plane1-vault/template/.agents/skills/` (`9/9` files).
- **Aligned `docs/` & `vault-starter/`:** `README.md` links `docs/chair-onboarding.md`, `docs/daily-workflows.md`, `docs/book-capsule-guide.md`, `docs/platform-and-sync-guide.md`, `docs/critical-assessment-v0.3.0-phase4.md`, and the archived `docs/architecture-assessment-and-master-plan.md` (clearly bannered as a `2026-11-27` historical snapshot). `vault-starter/` includes `raw/papers/karpathy2026llmwiki/`, `wiki/concepts/bounded-autonomy-okf.md`, `assets/figures/dfg-token-scaling-example/`, `AI_DISCLOSURE_LOG.tsv`, and `wiki/inbox-queue.md`.

### 6.2 Remaining Minor Drift & Operational Notes
- **Legacy `wiki/log.md` stub:** Both `vault-starter/wiki/log.md` (`3` lines) and `templates/plane1-vault/template/wiki/log.md` (`3` lines) still exist alongside `wiki/logs/` (and `validate_okf.py:40` still exempts `log.md`), even though all Phase 3/4 pipelines write to `wiki/logs/YYYY-MM-<researcher_id>.md`.
- **Working-tree untracked additions:** At audit time (`git status -s`), the M2 additions (`docs/daily-workflows.md`, `vault-starter/AI_DISCLOSURE_LOG.tsv`, and `vault-starter/wiki/inbox-queue.md`) and this M3 assessment (`docs/critical-assessment-v0.3.0-phase4.md`) exist in the working tree as untracked files awaiting commit alongside the tracked M1/M2/M3 edits.

---

## 7. Paper/Goal Ingress, Figure Vault, Book Capsules & No AI Slop Enforcement

### 7.1 Paper & Research-Goal Ingress
- **Verified working:** Live Zotero 10 Local API pagination (`_get_paginated_json`, `start`/`limit` + `Total-Results`, `zotero_sync.py:268-292`), exact/child collection matching (`:295-318`), 6-color highlight mapping (`:21-82`), `storage:` / `file://` / HTTP enclosure resolution (`:112-148, 399-415`), `content_sha256` idempotency (`:480-499`), and `add-goal` / `list-goals` (`goals.py:18-104`).
- **Remaining gaps:**
  - `needs_math_ocr` (`zotero_sync.py:228-229, 530`) is written to `metadata.json` and never read anywhere.
  - `_extract_pdf_fulltext_and_figures` (`:232-263`) calls `page.get_images(full=True)` (`>= 150` px), capturing **raster bitmaps only** (missing vector plots/TikZ/Matplotlib paths, missing captions, and never auto-registering into `assets/figures/`).
  - Local Zotero PDFs resolved via `_resolve_local_pdf_path` are referenced in-place via machine-local `pdf_path` (`:528`) rather than copied into `raw/papers/` (only `enclosure_url` HTTP downloads write `raw/papers/<citekey>/source.pdf` at `:472-475`).
  - `--from-json` (`:449, 551-581`) requires a custom wrapper schema (`[{"item": ...}]` or `{"items": [{...}]}`): raw Zotero CSL-JSON lists hit `KeyError: 'item'` at `:449`, while Better BibTeX JSON `attachments`/`notes` fields are ignored (`:564-568`).
  - `add-goal` (`goals.py:18-71`) creates `wiki/goals/<slug>.md` with empty `linked_concepts: []` / `linked_papers: []`, does **not** rebuild `wiki/index.md` or FTS5, and no pipeline (`sync-zotero`, `graduate`, `validate_okf`) links or updates `ProjectGoal` cards.

### 7.2 Lifelong Figure Vault & Slide Decks
- **Verified working:** `tokens.yml` -> `7` compiled artifacts (`compile_tokens.py`), `lint-figure` (`.py` AST `FIG-FORBIDDEN-CMAP`/`FIG-USETEX-SVG`/`FIG-UNSTYLED-PLOT`, `.svg` dimensions/font size/`FIG-OUTLINED-TEXT`, `.png` DPI/resolution), `register-figure` (`manifest.yml` SHA-256 + `FigureResource` card + `figures.base`), and `build-deck` (`16:9` Assertion-Evidence `.pptx`, `M1`-fixed `deck_dir` relative image linting for `assertion-figure` and `assertion-two-col` at `deck_builder.py:56-62, 198-235, 352`, optional 150 DPI `soffice` QA PNGs).
- **Remaining gaps:** `templates/plane2-project/template/pixi.toml.jinja:22` (`build-slides`) omits `--vault`; when `vault_root is None`, `lint_deck_spec` skips `DECK-MISSING-FIGURE` for non-path `fig_id`s (`deck_builder.py:215-219`), silently producing an empty slide body (`:423`). `register-figure` accepts `.vsz`/`.drawio`/`.excalidraw` text extensions (`figure_catalog.py:18`), but no dedicated validator tests exercise those formats.

### 7.3 Unified Book Capsules (`books/<book-id>/`)
- **Verified working:** `init-book` (PDF outline/heading split + EPUB split, `--github --clone`, `--with-sqlite`), `split-book`, `M1`-fixed `sync-book-repo` (`git fetch --depth 1 origin` + `git reset --hard FETCH_HEAD` + `book.yml` SHA pinning at `book_capsule.py:227-269`), `validate-book` (`M1`-added `_WIKILINK_RE` + `_MDLINK_RE` checks with code spans stripped at `validate_okf.py:646-787`), and `cfg.books_dir` support across validators, `vault_indexes.py`, `search_index.py`, and `backup_and_doctor.py`.
- **Remaining gaps:**
  - **Command overlap:** `scaffold book-lab` (Copier-tracked, lacks `--source`/`--with-sqlite`/`--clone`/`books_dir`) vs. `init-book` (Python, omits `.gitattributes` and `.copier-answers.yml`).
  - **Lossy EPUB extraction (`book_capsule.py:129-143`):** Extracts only `h1/h2/h3/p/li/pre` tags, dropping HTML tables, embedded images, and MathML.
  - **Destructive companion sync (`:239-268`):** `sync-book-repo` unconditionally runs `git reset --hard FETCH_HEAD`, discarding local edits and ignoring manually edited `pinned_commit` in `book.yml`.
  - **Missing Google Play Books integration:** No `rclone` Google Play Books pull or annotation parser exists.
  - **Validator asymmetries (`validate_okf.py:403-413, 602-788`):** `validate_vault_okf` checks `BookChapter` `sources` against `raw/books/` rather than `<books_dir>/<id>/source/`, while `validate_book_capsule` omits `OKF-UNSTAGED-SOURCE`, `OKF-STALE-DATE`, and `OKF-BROKEN-SUPERSEDED`. Template `.gitignore:4-6` hardcodes `books/*/source/*` (mitigated per-capsule by `book_capsule.py:298-312`).

### 7.4 No AI Slop & OKF Enforcement
- **Verified working:** Enforces all `8` word budgets (`lint_slop.py:13-22`), H2 caps on `LiteratureNote` (`6`) and `FigureResource` (`5`) (`:24-27`), bullet walls (`> 12`, `:129-147`), decorative emoji headings (`:41, 186-195`), and `>= 0.70` Jaccard title/stem duplicate detection (`:204-222`).
- **Remaining gaps:** `SLOP_CLICHES` (`:29-39`) checks **9** exact lowercase substrings via `phrase in lowered` without stripping fenced/inline code (`:174-176`), `SLOP-NO-SOURCES` and `SLOP-UNCITED-CLAIMS` (`:150-171`) apply **only** to `LiteratureNote` and `Synthesis` (exempting `Concept`, `Method`, `BookChapter`, `Computation`, `ProjectGoal`), and `validate_vault_okf` skips `OKF-MISSING-RAW-SOURCE` whenever `raw/papers/` does not exist yet (`:273-274, 390`).

---

## 8. Concrete Unfinished Paths, Mocked/Stubbed Tests & Failure Modes

### 8.1 Test Suite Reality & Mock Inventory (`tests/`: `12` Files, `42` Tests)
- **Inventory (`pixi run pytest --collect-only -q`):** `test_boundaries_and_disclosure.py` (`2`), `test_cli_and_integration.py` (`6`), `test_figure_catalog.py` (`1`), `test_lint_figures.py` (`2`), `test_lint_slop.py` (`2`), `test_phase3.py` (`8`), `test_phase4.py` (`6`), `test_search_index.py` (`1`), `test_skills_aaif.py` (`3`), `test_tokens.py` (`1`), `test_validate_okf.py` (`8`), `test_zotero_sync.py` (`2`).
- **Mocked / stubbed external integrations:**
  1. **`httpx.MockTransport` (`tests/test_cli_and_integration.py:94-206`):** Mocks Zotero 10 Local API collections, item pagination, child attachments, PDF enclosure downloads, and 404 responses.
  2. **`@pytest.mark.live_zotero` (`pyproject.toml:72-73`):** Marker declared, **`0` tests** decorated with it.
  3. **`fake_soffice` (`tests/test_phase3.py:247-286`):** Python + PyMuPDF stub emitting a 1-page PDF instead of real LibreOffice `soffice`.
  4. **Monkeypatched `rclone` (`tests/test_phase4.py:304-326`):** Intercepts `shutil.which` and `subprocess.run` to assert CLI arguments without running `rclone`.
  5. **Monkeypatched missing `typst` (`tests/test_phase3.py:422-430`):** Simulates missing `typst` binary via `shutil.which`.
  6. **Local git upstream (`tests/test_phase4.py:148-206`):** Tests `sync-book-repo` against a `tmp_path / "upstream-repo"` clone rather than GitHub.
- **Untested code paths (`9` confirmed gaps):**
  1. Live Zotero 10 Local API integration (`0` `live_zotero` tests).
  2. Real `restic` execution (`backup_and_doctor.py:183-194`; `test_phase4.py:226-243` uses `--dry-run` only).
  3. Real LibreOffice `soffice` `.pptx` -> PDF -> PNG conversion.
  4. `qmd` CLI and `fastembed` (`search --mode hybrid`) semantic re-ranking (`test_cli_and_integration.py:413` hits the silent BM25 fallback).
  5. `RapidOCR` / `ocr_backend="native-vlm"` (`book_capsule.py:30-46, 93-96`) and `[feature.vision]` environment.
  6. `xref:<ref>#<target>` and ```` ```{figure} ```` resolution inside `compile_paper_typst_pdf` (`test_phase3.py:147-150` uses plain `![](../figures/scaling_curve.svg)`).
  7. `check-boundaries --staged` (`get_staged_paths`, `check_boundaries.py:161-172`).
  8. `FIG-OUTLINED-TEXT`, `FIG-LOW-DPI`, `FIG-LOW-RES` (`lint_figures.py`), and `.drawio`/`.excalidraw`/`.vsz` asset registration.
  9. `scripts/bootstrap-windows.ps1` and `scripts/bootstrap-linux-or-avf.sh` end-to-end execution.

### 8.2 Concrete Failure Modes & Sharp Edges
1. **`compile-paper` drops bibliography & citations (`myst_xref.py:149-270`):** `paper/references.bib` is scaffolded and listed in `myst.yml.jinja:12-13`, but `compile-paper` neither passes `--citeproc`/`--bibliography` to `pandoc` nor emits Typst `#bibliography(...)`.
2. **`search --mode hybrid` fails silently to BM25 (`search_index.py:300-330`):** When `qmd` and `fastembed` are missing, `except Exception: pass` returns BM25 hits labeled as `Search (hybrid): ...` with zero warning.
3. **`graduate .` produces `"project"` slug (`graduate.py:80, 149`) & hardcoded venue (`:135`):** `Path(".").name == ""`, so `research-kit graduate . --vault <v>` falls back to `proj_slug = "project"`, creating `grad_project_<sha>` and overwriting `wiki/syntheses/project.md`. `graduate` also hardcodes `venue_preset="dfg-a4"` instead of `cfg.default_venue`.
4. **`promote-trust` CLI help & Book Chapter queue refresh (`cli.py:62-67, 120, 130-132`):** `cli.py:120` help string still reads `"Markdown file inside wiki/ to certify."` although `validate_okf.py:88-106` accepts `BookChapter` cards; `_infer_vault_from_wiki_file` only checks `wiki/`, skipping automatic `wiki/review-queue.md` refresh after promoting a `BookChapter`.
5. **`probe` vault inference (`feynman_probe.py:17-22`):** `_infer_vault` only walks for `wiki/`, so running `research-kit probe` on a `BookChapter` without `--vault` skips `append_sharded_log` and relative `probe_script` vault resolution.
6. **`split-book` ignores config `ocr_backend` (`cli.py:321`):** `cmd_split_book` defaults `--ocr-backend` to `"pymupdf4llm"` instead of reading `book.yml` or `ResearchOSConfig`.
7. **`restic:` omission leaks `confidential/` (`backup_and_doctor.py:183-217`):** Passing `--remote gdrive:...` without `restic:` or `RESTIC_REPOSITORY` runs unencrypted `rclone copy`.

---

## 9. Prioritized Roadmap for Future Work

*(Note: Items below are unimplemented recommendations for post-`v0.3.0-phase4` releases.)*

### Tier 1 — Quick Contained Fixes (High ROI, Low Risk)
1. **Unify version & package `templates/` in wheels:** Bump `pyproject.toml` to `0.3.0`, move or package `templates/` under `research_kit` (`importlib.resources`), and wire `research-kit` cleanly into standalone `pixi.toml.jinja` files.
2. **Fix `graduate .` & venue config:** Use `plane2_dir.resolve().name` (`graduate.py:80`) and `cfg.default_venue` (`:135`).
3. **Fix Book Capsule CLI ergonomics:** Update `cli.py:120` help text, support `books/*/chapters/` in `_infer_vault_from_wiki_file` (`cli.py:62-67`) and `feynman_probe._infer_vault` (`feynman_probe.py:17-22`), and read `book.yml`/`ResearchOSConfig` `ocr_backend` in `cmd_split_book` (`cli.py:321`).
4. **Surface `search --mode hybrid` fallback:** Emit a clear diagnostic/warning when `qmd` and `fastembed` are unavailable instead of swallowing `Exception` silently.
5. **Fix `BookChapter` source validation & `backup` safety:** Check `<books_dir>/<id>/source/` in `validate_vault_okf` (`validate_okf.py:403-413`), add `OKF-UNSTAGED-SOURCE`/`OKF-STALE-DATE` to `validate_book_capsule`, and require an explicit `--allow-unencrypted-rclone` flag before falling back from `restic` to `rclone copy`.

### Tier 2 — Medium-Effort Pipeline Completions
1. **Wire citations in `compile-paper`:** Pass `--citeproc --bibliography=references.bib` (or emit Typst `#bibliography("references.bib")`) in `myst_xref.py`, and add unit tests covering `xref:` resolution + citations.
2. **Standard Zotero / BBT JSON adapter:** Support native Zotero CSL-JSON and Better BibTeX JSON exports in `sync-zotero --from-json` (essential for ChromeOS AVF and offline transfers).
3. **Extend `graph` & `build-xref` to Book Capsules:** Include `<books_dir>/*/chapters/*.md` in `graph_neighbors` (`search_index.py:239`) and `build_vault_xref` (`myst_xref.py:37`).
4. **Close `ProjectGoal` & inbox lifecycle loops:** Auto-link `linked_papers` / `linked_concepts` and flip `status: graduated` on `graduate`, and prune `wiki/inbox-queue.md` during `validate-vault --write-queue` / `rebuild-indexes`.
5. **Expand real-tool & edge-case tests:** Add `@pytest.mark.live_zotero` integration tests plus coverage for `--staged` boundaries, `FIG-OUTLINED-TEXT`/`FIG-LOW-DPI`/`FIG-LOW-RES`, `xref:` in `compile-paper`, and `RapidOCR`.

### Tier 3 — Architectural Investments
1. **True VLM/LaTeX math & vector figure extraction:** Route `needs_math_ocr` to an optional LaTeX-capable OCR/VLM pipeline and extract vector PDF figures + captions via bounding-box/caption pairing rather than raster-only `get_images()`.
2. **Offline read-only `zotero.sqlite` sync:** Reuse `snapshot_zotero_sqlite` to allow `sync-zotero` when Zotero Desktop is closed.
3. **Google Play Books ingress:** Implement `rclone` pull + EPUB/annotation parser into `books/<book-id>/source/`.
4. **Shipped harness/hook templates & live agent sandboxing:** Bundle optional `.pre-commit-config.yaml` and `.mcp.json` templates in `plane1-vault` and enforce OS/harness tool-call guards on `raw/`, `human-notes/`, and `confidential/`.
