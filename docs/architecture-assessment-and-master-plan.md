> **HISTORICAL STATUS BANNER (`2026-11-27` Pre-Phase 3/4 Snapshot)**  
> This document is an archived architectural baseline from `2026-11-27` (prior to Phase 3–4 remediation and Milestone M1 fixes) and is **superseded by `v0.3.0-phase4`**.  
> Specifically, the repository intentionally pivoted to a **daemon-free architecture** (`research_kit/config.py`): there is **no** Ollama runtime, **no** `local_llm.py`, **no** `summarize-confidential` command, and **pre-commit** (`.pre-commit-config.yaml`) is used rather than `prek`.  
> For current setup, workflows, and assessment status, see:
> - [Repository Entry Hub (`README.md`)](../README.md)
> - [Complete Initial Setup Guide (`docs/chair-onboarding.md`)](chair-onboarding.md)
> - [Concrete Daily Usage Workflows (`docs/daily-workflows.md`)](daily-workflows.md)
> - [Platform, Sync & Safe Backup Guide (`docs/platform-and-sync-guide.md`)](platform-and-sync-guide.md)
> - [Unified Book Capsule Guide (`docs/book-capsule-guide.md`)](book-capsule-guide.md)
> - [Critical Assessment `v0.3.0-phase4` (`docs/critical-assessment-v0.3.0-phase4.md`)](critical-assessment-v0.3.0-phase4.md)

# Scientific Research OS (`scientific-research-life`): Evidence-Grounded Architecture Assessment & Comprehensive Master Plan

**Document Scope:** Independent architectural evaluation and Phases 1–4 execution roadmap for `d:\scientific-research-life`, serving both a solo PhD research lifecycle and a cloneable chair-wide blueprint.  
**Baseline Date:** 2026-11-27  
**Baseline Verification Status:** `pixi run test` (`16 passed`, exit `0`), `pixi run lint` (`ruff` + strict `mypy`, exit `0`), `pixi run validate-vault` (`0 errors, 0 warnings`, exit `0`), `git status` (`On branch main`, `No commits yet`).

---

## 1. Executive Summary & Observed Baseline Status

`scientific-research-life` implements a coherent **Phases 1–2** foundation in Python (`research_kit/`), starter vault (`vault-starter/`), and AAIF-portable skills (`.agents/skills/`). Its core architectural thesis—separating a lifelong **Plane 1 Knowledge Commons** (`raw/`, `human-notes/`, `wiki/`, `assets/figures/`) from ephemeral **Plane 2 Paper/Code Labs**, enforcing Three-Zone ownership boundaries, and compiling single-source design tokens (`tokens.yml`)—is structurally sound and passes all baseline unit and static checks.

However, direct code inspection and environment probing reveal that **the system is not yet production-ready for daily PhD operation, multi-platform portability, or chair-wide cloning**:
1. **Git & CI Hygiene Are Uninitialized:** The repository has **0 commits**, no `.gitattributes`, no `.github/workflows/` CI, and `.pre-commit-config.yaml` references `prek`/`pre-commit` which are uninstalled, while its `check-boundaries --staged` hook defaults to `--actor agent` and blocks human commits to `human-notes/`.
2. **Silent Ingestion & Boundary Bugs:** `check_boundaries.py` silently bypasses `raw/` immutability at path depth `>= 2` (including all Windows absolute paths), and `zotero_sync.py` silently truncates libraries at 200 items and fails to resolve Zotero **Stored Files** (`storage:<file>.pdf` / HTTP enclosure URLs), breaking PDF full-text extraction and Zotero Android compatibility.
3. **Cross-OS & Chair-Blueprint Portability Gaps:** Python writers omit `newline="\n"` on Windows (`core.autocrlf=true`), creating CRLF drift across all 7 compiled tokens and generated vault files. `vault-starter/` lacks a `.gitignore`, `AGENTS.md`, OKF subfolders, and `research-os.local.yml` separation, while `pixi.toml` omits `linux-aarch64` (needed for ARM64 ChromeOS AVF VMs).
4. **Phases 3–4 Stacks Are Uninstalled or Stubbed:** `qmd` hybrid search is a no-op stub (`pass`), `needs_math_ocr` is a dead flag, `confidential/` lacks an Ollama runtime client and `.geminiignore`/harness deny rules for the **RTX 3050 4 GB VRAM** envelope, and `copier`, `mystmd`, `python-pptx`, `sympy`, `soffice`, `rclone`, `restic`, `ollama`, and `qmd` are not yet installed.

### 1.1 Hardware, Software & Platform Envelope

| Dimension | Verified Host / Target Envelope | Operational Implication |
| :--- | :--- | :--- |
| **Host OS & Virtualization** | Windows 11 native host + WSL2 `Ubuntu` (`x86_64`, currently minimal `/usr/bin/python3` only) | Must maintain LF/CRLF parity, `core.symlinks=false` compatibility, and identical CLI behavior across Windows/WSL2/Linux. |
| **Compute & GPU** | Intel i5-12500H, 15.7 GB RAM, **NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB VRAM**, driver `610.62`) | Windows desktop + browser + Obsidian already consume ~0.6–1.2 GB VRAM. Local LLM (`qwen3:4b` Q4_K_M ~2.5 GB) requires `num_ctx <= 4096`, chunked map-reduce, and zero concurrent GPU embedding models. |
| **Target Client Platforms** | Windows 11, WSL2/Linux (`x86_64`), ChromeOS AVF Debian VM (`x86_64` & `aarch64`), Android (Obsidian Mobile + Zotero Android) | `pixi.toml` requires `linux-aarch64`; Android Zotero uses Stored Files (WebDAV/Cloud), not ZotMoov linked paths. |
| **Cloud Storage** | Google AI Pro **5 TB Google Drive** | Safe for encrypted `restic + rclone` backups and Google Play Books exports; unsafe for live `.git/` repos or `zotero.sqlite`. |
| **Installed Toolchain** | `pixi 0.85.0` (not on default `PATH`), `uv 0.11.16`, Python `3.12.16` (`.pixi`), `pandoc 3.14`, `marimo 0.26.0`, `typst 0.15.1`, `node v24.15.0` / `npm 11.12.1`, `git 2.54.0.windows.1`, Zotero Desktop, Obsidian | Phase 1–2 Python core + Marimo + Typst + Node 24 are ready; `pixi` must be added to `PATH` or invoked explicitly. |
| **Missing Phase 3–4 Tools** | `prek`/`pre-commit`, `copier`, `myst` (`mystmd`), `python-pptx`, `sympy`, `soffice` (LibreOffice), `ollama`, `qmd`, `rclone`, `restic` | Must be installed/staged across Phases 2–4 per the Master Plan below. |

### 1.2 Baseline Verification & Environment Table

All commands below were executed directly in `d:\scientific-research-life` using `C:\Users\ADMIN\.pixi\bin\pixi.exe` (`pixi` was absent from default non-interactive `PATH`):

| Check / Probe | Command Executed | Exit Code | Observed Output / Result |
| :--- | :--- | :--- | :--- |
| **Unit Tests** | `pixi run test` (`pytest -q`) | `0` | `16 passed in 10.88s` across 9 test modules |
| **Static Lint & Types** | `pixi run lint` (`ruff check research_kit tests && mypy research_kit`) | `0` | `All checks passed!` / `Success: no issues found in 17 source files` |
| **Vault Validator** | `pixi run validate-vault` (`python -m research_kit.cli validate-vault vault-starter`) | `0` | `Summary: 0 error(s), 0 warning(s).` |
| **Git Status** | `git status` | `0` | `On branch main` / `No commits yet`; 11 untracked root entries (`.agents/`, `.gitignore`, `.pre-commit-config.yaml`, `AGENTS.md`, `README.md`, `pixi.lock`, `pixi.toml`, `pyproject.toml`, `research_kit/`, `tests/`, `vault-starter/`) |
| **Git Log** | `git log -n 10 --oneline` | `128` | `fatal: your current branch 'main' does not have any commits yet` |
| **Line Endings (Compiled Tokens)** | Read-only byte check on `research_kit/design_tokens/compiled/*` | `0` | All 7 compiled files (`paper-*.mplstyle`, `myst-theme-tokens.yml`, `deck-theme.json`, `veusz-default.vst`) contain `\r\n` (CRLF) |
| **Line Endings (Vault Generated)** | Read-only byte check on `vault-starter/` | `0` | `wiki/figures/dfg-token-scaling-example.md`, `wiki/figures/index.md`, `assets/figures/dfg-token-scaling-example/{manifest.yml,figure.svg,source.py}`, and `.obsidian/bases/figures.base` contain `\r\n` (CRLF); hand-authored Markdown/YAML files use LF |
| **Zotero Local API** | HTTP GET `http://127.0.0.1:23119/api/users/0/collections` | N/A | Connection closed (Zotero Desktop closed / Local API disabled during probe) |
| **Ollama Local Endpoint** | HTTP GET `http://127.0.0.1:11434/api/tags` | N/A | Connection timed out (`ollama` not installed) |
| **Vault FTS5 Cache** | Read-only SQLite query of `vault-starter/.cache/research_fts.sqlite` | `0` | 32,768 bytes; `docs_meta` contains 4 indexed rows (`concepts/bounded-autonomy-okf.md`, `index.md`, `figures/dfg-token-scaling-example.md`, `figures/index.md`) |

### 1.3 Phase 1–2 Implementation Inventory

| Component | Status | Evidence (Exact Path & Lines) |
| :--- | :--- | :--- |
| **Design Token Compiler** (`tokens.yml` -> `.mplstyle`, `myst-theme-tokens.yml`, `deck-theme.json`, `.vst`) | **Implemented** (CRLF drift on Windows) | `research_kit/design_tokens/tokens.yml:1-99`, `compile_tokens.py:101-161` |
| **OKF v0.3 Validator & Trust Hash Engine** | **Implemented** (6 edge/schema bugs) | `research_kit/validators/validate_okf.py:47-380` |
| **No-AI-Slop Linter** (budgets, bullet walls, citations, clichés, Jaccard dedup) | **Implemented** (heuristic gaps) | `research_kit/validators/lint_slop.py:12-203` |
| **Figure Linter** (`.py`, `.svg`, `.png`) | **Implemented** (SVG/script blindspots) | `research_kit/validators/lint_figures.py:31-259` |
| **Three-Zone Boundary & Air-Gap Checker** | **Buggy** (`raw/` depth bypass; blocks human pre-commit) | `research_kit/validators/check_boundaries.py:18-83`, `.pre-commit-config.yaml:21` |
| **AI Disclosure TSV Logger & Renderer** | **Implemented** (CWD default & missing CLI flags) | `research_kit/validators/disclosure_log.py:20-85`, `cli.py:245-267` |
| **Zotero 6-Color Sync & PyMuPDF4LLM Staging** | **Buggy** (200-cap, `storage:`/HTTP PDF failure, prefix leak) | `research_kit/pipelines/zotero_sync.py:19-448` |
| **Lifelong Figure Vault** (`register-figure`, `manifest.yml`, `figures.base`) | **Implemented** (`SameFileError`, PNG preference, clobber bugs) | `research_kit/pipelines/figure_catalog.py:23-227` |
| **Four-Route Search: Routes 1, 2, 4** (`exact`, `graph`, SQLite FTS5 BM25) | **Implemented** (`OR`-join & stem-collision issues) | `research_kit/pipelines/search_index.py:31-209` |
| **Four-Route Search: Route 3** (`qmd` hybrid escalation) | **Stubbed / Dead Code** (`pass` after `subprocess.run`) | `research_kit/pipelines/search_index.py:212-233`, `cli.py:224` |
| **`needs_math_ocr` OCR Handoff** | **Flag-Only Stub** (never read or executed) | `research_kit/pipelines/zotero_sync.py:200-201,392` |
| **Unified Typer CLI** (11 subcommands) | **Implemented** (ignores `research-os.yml`, missing flags) | `research_kit/cli.py:43-267` |
| **Local `confidential/` Ollama Client** | **Missing** (only endpoint URL in `config.py`) | `research_kit/config.py:13-27` |
| **CLI Integration Tests (`CliRunner`)** | **Missing** (0 tests invoke `cli.py` or HTTP bundle mocks) | `tests/` (9 files, 16 unit tests) |
| **Phase 3–4 Tooling & Pipelines** (Copier, MyST, PPTX builder, Books, SymPy probe, `rclone`/`restic`) | **Missing** (design seams pre-seeded) | `validate_okf.py:23-24`, `compile_tokens.py:126-156`, `pixi.toml` |

---

## 2. Evidence-Grounded Eight-Criteria Assessment Rubric

### Criterion 1: Collaboration, Efficiency, and Cognitive Off-Loading

**Verdict:** *Strong core ergonomics for solo PhD focus, but premature for multi-author chair collaboration and incomplete on human-review triage.*

- **Observed Strengths (Evidence):**
  - **Two-Plane Decoupling & Effort Symmetry:** `lint_slop.py:12-25` enforces hard conciseness caps (`LiteratureNote <= 900` words / `<= 6` H2, `Concept/Method <= 1200`, `FigureResource <= 400`, `<= 12` consecutive bullets), off-loading reading compression onto agents without burying the researcher in multi-page AI prose.
  - **Cryptographic Trust Anchoring:** `frontmatter.py:21-23` + `validate_okf.py:47-78, 211-245` compute canonical body SHA-256 hashes on `promote-trust`, deterministically catching silent agent drift (`OKF-TRUST-STALE`).
  - **Zero-Token Change Detection:** `zotero_sync.py:342-360` hashes metadata, annotations, and PDF mtime/size (`content_sha256`), skipping unchanged papers without LLM calls.
  - **Obsidian Native Integration:** `vault-starter/.obsidian/bases/figures.base` and `zotero-6color-highlights.css` expose Figure Vault metadata and 6-color highlights natively in Obsidian without custom plugins.

- **Concrete Failure Modes & Gaps (Evidence):**
  1. **Unpruned `inbox-queue.md` & Noisy `review-queue.md`:** `zotero_sync.py:436-448` appends forever to `wiki/inbox-queue.md` without removing citekeys once `wiki/literature/<citekey>.md` exists. Conversely, `validate_okf.py:243-244, 348-380` overwrites `wiki/review-queue.md` wholesale and places all `machine-confirmed` `wiki/figures/*.md` cards into `Pending Verification`, drowning high-signal contradictions in routine figure registrations.
  2. **Stale Queue & Missing Provenance in `promote-trust` / `register-figure`:** `cli.py:85-92` (`promote-trust`) does not refresh `wiki/review-queue.md` or log to `wiki/log.md`. `.agents/skills/graduate-project/SKILL.md:17` requires git provenance on authored figures, yet `cli.py:180-208` omits `--git-repo` and `--git-sha` options despite `figure_catalog.py:39-40` implementing them.
  3. **Prose-Only `feynman-probe`:** `.agents/skills/feynman-probe/SKILL.md:14-20` describes a Socratic + Python/SymPy loop, but `sympy` is absent from `pixi.toml` and no deterministic probe runner or probe record exists.
  4. **Chair Multi-Author Merge Hotspots & Missing Vault `.gitignore`:**
     - `vault-starter/` has **no `.gitignore`** (repo root `.gitignore` does not travel when cloned), risking commits of `.cache/research_fts.sqlite`, `.obsidian/workspace*.json`, `confidential/`, and `.env`.
     - `vault-starter/research-os.yml:1-14` mixes shared chair settings (`zotero_watch_collections`, `default_venue`) with per-user machine settings (`researcher_id`, `hardware_profile`, `local_llm_endpoint`, `vault_path: "vault-starter"`).
     - Shared mutable files (`wiki/index.md`, `wiki/log.md`, `wiki/review-queue.md`, `wiki/inbox-queue.md`, `wiki/figures/index.md`) create Git merge conflicts whenever two chair members run sync/validation concurrently.
     - `vault-starter/` omits `confidential/`, `raw/{papers,books}`, and `wiki/{literature,methods,syntheses,computations,books}` listed in `AGENTS.md:9-10`.

- **Architectural Trade-Offs:**
  - *Single centralized `log.md`/`index.md` vs. auto-generated indexes + per-author/monthly sharded logs:* Maintaining `wiki/index.md` and `wiki/figures/index.md` as deterministic build outputs (or gitignored/CI-rebuilt views) and sharding `wiki/logs/YYYY-MM-<researcher_id>.md` eliminates merge conflicts at the minor cost of adding a `rebuild-indexes` step.

---

### Criterion 2: Platform Specifics (GoogleOS/ChromeOS, Google Drive, Android Support, and Linux/WSL2/Windows Enablement)

**Verdict:** *Cross-platform intent is encoded in path normalization, but Windows CRLF drift, missing `linux-aarch64`, Zotero Android Stored-Files incompatibility, and unguarded Google Drive sync rules currently break multi-device operation.*

- **Observed Strengths (Evidence):**
  - `check_boundaries.py:15` normalizes `\` to `/`, `config.py:79` uses `.as_posix()`, and `tests/test_skills_aaif.py:26-29` forbids symlinks under `.agents/skills/`—compatible with Windows `core.symlinks=false`.
  - `pixi.toml:6` explicitly targets `win-64`, `linux-64`, and `osx-arm64`.

- **Concrete Failure Modes & Gaps (Evidence):**
  1. **Windows CRLF Drift & Checksum Instability:** `frontmatter.py:45` promises `"UTF-8 LF newlines"`, yet `validate_okf.py:59,76,380`, `figure_catalog.py:95,153,202,227`, `zotero_sync.py:363,366,374,376,398,448`, `config.py:82`, and `compile_tokens.py:121,137,154,158` all call `Path.write_text(..., encoding="utf-8")` without `newline="\n"`. With host `git config core.autocrlf = true` and no `.gitattributes`, all 7 compiled files and 4 generated `vault-starter/` files on disk contain `\r\n` bytes. Because `figure_catalog.py:19-20` hashes raw bytes (`path.read_bytes()`), cross-OS line-ending conversions silently alter `manifest.yml` SHA-256 digests.
  2. **Non-PATH `pixi` & Repo-Coupled Figure Scripts:** `pixi.exe` (`0.85.0`) is absent from default non-login Windows `PATH`, causing subagent shell failures. `vault-starter/assets/figures/dfg-token-scaling-example/source.py:2` hardcodes `plt.style.use('research_kit/design_tokens/compiled/paper-dfg-a4.mplstyle')`, failing whenever executed from inside `vault-starter/` or a standalone Copier vault.
  3. **ChromeOS / GoogleOS ARM64 Exclusion:** `pixi.toml:6` omits `linux-aarch64`, preventing ARM64 Chromebooks running Debian AVF Linux VMs from solving the Pixi workspace. No AVF port-forwarding or shared-folder setup docs exist.
  4. **Google Drive (5 TB Google AI Pro) Sync Hazards:** Placing `.git/` repositories or live `zotero.sqlite` inside Google Drive Desktop sync folders risks `.git/index.lock` / object corruption and SQLite journal corruption. Neither `rclone` nor `restic` is installed, and no backup/Play Books sync scripts exist.
  5. **The Zotero Android Wall & Obsidian Mobile:** Zotero Android requires **Stored Files** (Zotero Cloud or WebDAV), whereas `zotero_sync.py:109-120, 286-288` fails on `storage:<file>.pdf` and `http://127.0.0.1:23119/.../file` enclosures (breaking Zotero Android PDF ingestion!). Meanwhile, `vault-starter/` lacks `.gitignore` for `.obsidian/workspace-mobile.json`, and Android has no `pixi` runtime.

- **Architectural Trade-Offs:**
  - *Google Drive Desktop folder sync vs. `git` + `restic`/`rclone`:* Keep Plane 1 plain-text (`wiki/`, `human-notes/`, `assets/figures/`) in **Git** (using Obsidian Git or Android Termux/Working Copy/GitSync) and isolate Google Drive exclusively for **encrypted `restic` snapshots** of `raw/`, `confidential/`, and `zotero.sqlite` plus **Google Play Books Markdown pulls** via `rclone`.
  - *Zotero Android PDF Storage — Option 1 (Native Stored Files + WebDAV) vs. Option 2 (ZotMoov + Syncthing-Fork + Rectoly):* Option 1 is zero-friction natively inside Zotero Desktop + Zotero Android once `zotero_sync.py` downloads HTTP enclosures / resolves `storage:`, whereas Option 2 avoids Zotero Cloud quota limits and WebDAV setup at the cost of maintaining Syncthing-Fork across Android/Windows/Linux. Supporting Stored Files natively in `zotero_sync.py` makes Option 1 default while keeping Option 2 compatible via `file://` linked paths. **Mutual-exclusion warning:** Never enable ZotMoov on a Zotero Desktop profile that shares Zotero Cloud/WebDAV with Zotero Android—ZotMoov moves attachments out of Zotero storage, stripping Stored Files from Zotero Cloud/WebDAV and deleting them from Zotero Android.

---

### Criterion 3: Long-Term Maintainability, Non-Agent & Agent Automation, and Self-Evolution

**Verdict:** *Exemplary "Inverted Pyramid of Agent Trust" design in Python, undermined by missing Git commits, missing CI, broken pre-commit actor defaults, and broken audit history dependencies.*

- **Observed Strengths (Evidence):**
  - `AGENTS.md` is strictly **38 lines** (enforced `< 150` by `tests/test_skills_aaif.py:38-41`), pushing rules out of brittle prompt prose into deterministic validators (`validate_okf.py`, `lint_slop.py`, `lint_figures.py`, `check_boundaries.py`).
  - All 11 Typer CLI subcommands (`research_kit/cli.py`) and 7 `pixi.toml:29-36` tasks operate **with zero LLM calls**, enabling deterministic cron/CI/human execution.

- **Concrete Failure Modes & Gaps (Evidence):**
  1. **Human-Commit Pre-Commit Deadlock:** `.pre-commit-config.yaml:21` executes `pixi run python -m research_kit.cli check-boundaries --staged`. Because `cli.py:128` defaults `actor = "agent"`, any human researcher staging `vault-starter/human-notes/note.md` and running `git commit` fails with `BOUNDARY-HUMAN-NOTES-READONLY` (`check_boundaries.py:44-53`).
  2. **Uninstalled Hook Runner & Missing CI:** Neither `prek` nor `pre-commit` is declared in `pixi.toml` or installed on the host. No `.github/workflows/` exists, and `pixi run lint` (`pixi.toml:32`) omits `ruff format --check`, `validate-vault`, and compiled-token drift checks (`tokens.yml` vs `compiled/`).
  3. **Broken `correct-audit` Self-Evolution Loop:** `.agents/skills/correct-audit/SKILL.md:15` inspects `git log -n 30 --oneline`, `<vault>/wiki/review-queue.md`, and `AI_DISCLOSURE_LOG.tsv`. With 0 Git commits and `AI_DISCLOSURE_LOG.tsv` gitignored at root (`.gitignore:35`), recurring agent mistakes cannot be audited across machines or time.

- **Architectural Trade-Offs:**
  - *`--actor human` default in `.git/hooks/pre-commit` vs. explicit agent wrapper:* Git pre-commit hooks run primarily for human terminal commits and should pass `--actor human` (blocking only `confidential/` leaks, never `human-notes/`), while agent execution harnesses or CI PR checks targeting agent branches invoke `check-boundaries --actor agent --cloud`.
  - *Gitignoring `AI_DISCLOSURE_LOG.tsv` vs. tracking vault-level disclosure logs:* Keep `AI_DISCLOSURE_LOG.tsv` **tracked inside each vault** (excluding `confidential/` paths by logging redacted task tags like `confidential:redacted`) so `correct-audit` and manuscript `render-disclosure` retain full longitudinal auditability.

---

### Criterion 4: Tech Stack Evaluation & Unexploited Better Alternatives

**Verdict:** *Well-chosen core stack (`Pixi`, `Ruff`, `MyPy`, `PyMuPDF`, `SQLite FTS5`, `Marimo`, `Typst`), with four high-leverage unexploited optimizations—especially around 4 GB VRAM embeddings and LibreOffice+PyMuPDF visual QA.*

- **Stack Evaluation & Alternatives (Evidence):**

| Layer | Current Choice & Evidence | Assessment | Better / Refined Alternative |
| :--- | :--- | :--- | :--- |
| **Env & Packaging** | `pixi.toml:8-27` + `pyproject.toml:12-21` | `marimo` is in `pixi.toml:24` only, and `pixi.toml:23` already declares `research-kit = { path = ".", editable = true }`, but runtime dependencies (`pixi.toml:15-20` vs `pyproject.toml:12-21`) are still duplicated manually across both files. | Consolidate duplicated runtime deps (`pixi.toml:15-20` vs `pyproject.toml:12-21`) into `pyproject.toml` while preserving `pixi.toml:23`'s editable `research-kit` entry, and add `linux-aarch64` to `pixi.toml:6`. |
| **Lint/Test/Hooks** | `ruff`, `mypy --strict`, `pytest`, `.pre-commit-config.yaml` | Fast and strict (`16 passed`, `0` mypy errors), but lacks `ruff format --check`, `CliRunner` tests, and an installed hook binary. | Add `prek` (single Rust binary, avoids Windows virtualenv overhead) + `pytest-cov` + `typer.testing.CliRunner` suite + GitHub Actions. |
| **Search (Route 3/4)** | SQLite FTS5 BM25 (`search_index.py:31-160`) + dead `qmd` stub (`lines 212-233`) | FTS5 is instant and deterministic. However, running local GPU `qmd` (GGUF embed + reranker) alongside `qwen3:4b` will **OOM a 4 GB VRAM RTX 3050**. | **Split by hardware profile:** On `laptop-4gb`, use FTS5 + CPU-only quantized ONNX embeddings (`fastembed` pinned to `providers=["CPUExecutionProvider"]` / `model2vec`, ~60–120 MB RAM, **0 VRAM**) stored in SQLite; reserve `qmd` hybrid/reranking for `workstation-16gb` / `remote-chair-gpu` and implement JSON parsing in `qmd_search_or_fallback`. |
| **PDF & Math Extraction** | `pymupdf` + `pymupdf4llm` (`zotero_sync.py:191-237`) | Zero-token and fast, but `extract_image(xref)` misses vector PDF figures and `needs_math_ocr` is unused. | Add vector figure bounding-box detection (`page.get_drawings()` clustering -> `page.get_pixmap(clip=...)` / SVG crop) and route `needs_math_ocr=True` to optional `pix2text`/`marker-pdf` (or remote chair GPU Docling). |
| **Publishing & Slides** | `marimo 0.26.0` + `typst 0.15.1` + `myst-theme-tokens.yml` + `deck-theme.json` | Clean single-source tokens; `mystmd` and `python-pptx` not yet installed. | Complete `mystmd` (`dfg-a4` Typst PDF) + `python-pptx` (`chair-slide-16x9`). For slide visual QA (`PPTX -> PDF -> PNG`), use `soffice --headless --convert-to pdf` + **already-installed `pymupdf`** (`fitz`) to render PNGs—eliminating Poppler (`pdftoppm`) as an extra dependency. |

---

### Criterion 5: Project Structure & AI Understandability

**Verdict:** *`research_kit/` itself is clean, strictly typed, and easy for agents to navigate, but `vault-starter/`, `AGENTS.md`, and `cli.py` have structural disconnects that break standalone vault usage.*

- **Observed Strengths (Evidence):**
  - Clean separation of `models.py` (46 lines), `frontmatter.py` (55 lines), `config.py` (82 lines), `design_tokens/`, `pipelines/`, `validators/`, and `cli.py` (270 lines).
  - Structured `Diagnostic(file, code, severity, message, hint)` (`models.py`) provides machine-parseable `Fix:` hints in CLI output (`cli.py:74-76`).

- **Concrete Failure Modes & Gaps (Evidence):**
  1. **Repo-Root vs. Standalone Vault Split:** `AGENTS.md` (38 lines) and `.agents/skills/` live only at the mono-repo root, not inside `vault-starter/`. A researcher cloning/scaffolding `vault-starter/` gets no agent charter or skills.
  2. **`AGENTS.md` & `cli.py` Documentation Errors:**
     - `AGENTS.md:26-28` instructs `research-kit search --mode exact` / `--mode graph`, which fails because `cli.py:222-223` requires positional `<vault>` and `<query>` arguments.
     - `cli.py:45` docstring references `design-tokens/tokens.yml` (actual path: `research_kit/design_tokens/tokens.yml`).
     - `AGENTS.md:28` promises `qmd` hybrid search (`--mode hybrid`), which `cli.py:224` does not accept (`Literal["bm25", "exact", "graph"]`).
  3. **Broken Starter Vault Provenance:** `vault-starter/wiki/concepts/bounded-autonomy-okf.md:6-7` declares `sources: ["karpathy2026llmwiki"]` and cites `[@karpathy2026llmwiki]`, yet `vault-starter/raw/papers/karpathy2026llmwiki/` does not exist.
  4. **Disconnected `research-os.yml`:** Only `cmd_sync_zotero` (when `--config` is explicitly passed, `cli.py:165`) reads `ResearchOSConfig`. The other 10 CLI commands—and even `sync-zotero --vault my-vault` without `--config`—ignore `<vault>/research-os.yml` completely.

- **Architectural Trade-Offs:**
  - *Positional `<vault>` vs. auto-discovered `<vault>` + `research-os.yml`:* Keeping explicit `<vault>` for multi-vault chair safety while auto-loading `<vault>/research-os.yml` (overridden by `research-os.local.yml` and explicit CLI flags) preserves multi-vault determinism and removes redundant `--config` flags.

---

### Criterion 6: Ingress of Research Papers and Research Goals

**Verdict:** *6-color Zotero highlight grammar is cleanly modeled, but Zotero Local API ingestion fails on real Zotero Stored Files and >200-item libraries, and both Book Ingress and Research Goal Ingress are unimplemented.*

- **Observed Strengths (Evidence):**
  - `zotero_sync.py:19-38` and `vault-starter/.obsidian/snippets/zotero-6color-highlights.css` align Zotero hex codes (`#ffd400`, `#5fb236`, `#2ea8e5`, `#f19837`, `#ff6666`, `#a28ae5`/`#e56eee`) with semantic buckets and RGB fallback heuristics (`lines 63-78`).
  - `resolve_citekey` (`lines 82-106`) cleanly cascades from Zotero 10 `citationKey` -> BBT `Citation Key:` in `extra` -> deterministic `authorTitleYear`.

- **Concrete Failure Modes & Gaps (Evidence):**
  1. **PDF Stored Files & Local API Enclosure Bug (`zotero_sync.py:109-120, 286-288`):** Zotero Stored Files store `data.path = "storage:<file>.pdf"`, and Zotero Local API attaches download URLs in `links.enclosure.href` (`http://127.0.0.1:23119/api/users/0/items/<key>/file`). At `zotero_sync.py:286-288`, `pdf_path = str(cdata.get("path") or "")` is `"storage:<file>.pdf"` (truthy!), so `if not pdf_path and ...` skips reading `links.enclosure.href` entirely. Moreover, `_resolve_local_pdf_path()` handles only `file://` and plain filesystem paths, returning `None` for both `storage:` and `http://`—silently skipping `fulltext.md` and `extracted_figures/` for all Stored-File libraries (including Zotero Android libraries).
  2. **200-Item Pagination Cap (`zotero_sync.py:260`):** `client.get(..., params={"limit": 200})` makes a single request with no `start` / `Total-Results` / `Link: rel="next"` pagination loop (and Zotero Local API caps page size at 100), silently truncating libraries.
  3. **Collection Prefix Over-Match (`zotero_sync.py:257`):** `name == w or name.startswith(w)` leaks sibling collections (e.g., `10_Active-Projects` matches `10_Active-Projects-Archive`).
  4. **UNC `file://` Path Bug (`zotero_sync.py:112-117`):** `urlparse(raw_path)` discards `parsed.netloc`, breaking Windows UNC paths (`file://server/share/paper.pdf`).
  5. **Raster-Only Figures & Dead `needs_math_ocr` (`zotero_sync.py:200-236`):** Vector figures in LaTeX/Typst PDFs are ignored, and `needs_math_ocr` is never surfaced in `inbox-queue.md` or acted upon.
  6. **No Offline SQLite / BBT Fallback:** When Zotero Desktop is closed (as observed during baseline probing), `sync-zotero` fails unless `--from-json` was pre-exported manually; there is no read-only snapshot fallback on `zotero.sqlite` or Better BibTeX JSON-RPC (`23119/better-bibtex/json-rpc`).
  7. **Zero Book Ingress & Zero Research Goal Ingress:**
     - `AGENTS.md:9`, `research-os.yml:9`, `validate_okf.py:23` reference `books/`, `20_Reading-Books`, and `BookChapter`, but no book splitter or Google Play Books Markdown/DOCX parser exists.
     - No `ProjectGoal` / `Hypothesis` / work-package OKF schema or intake command exists to capture research goals, DFG work packages, or Plane 2 -> Plane 1 feedback loops.

- **Architectural Trade-Offs:**
  - *Zotero Local HTTP API primary vs. `zotero.sqlite` snapshot fallback:* Local HTTP API is safer (no SQLite lock risk) when Zotero is open, while copying `zotero.sqlite` to a temp snapshot (read-only) or querying `zotero-native-mcp` enables headless/CLI sync when Zotero is closed.

---

### Criterion 7: Potential Improvements & Failing Aspects (Consolidated Defect Register)

Every defect below was directly verified in source files:

| ID | Severity | File & Exact Lines | Defect & Concrete Failure Mode |
| :--- | :--- | :--- | :--- |
| **D-01** | **CRITICAL** | `research_kit/validators/check_boundaries.py:55-58` | `idx = lowered.index("raw"); if idx <= 1:` silently disables `BOUNDARY-RAW-IMMUTABLE` whenever `raw/` is at depth `>= 2` (e.g., `D:/scientific-research-life/vault-starter/raw/x.md` has `idx == 3`, or `projects/p1/vault/raw/x.md`). |
| **D-02** | **CRITICAL** | `research_kit/pipelines/zotero_sync.py:109-120, 260, 286-288` | Single-page `limit=200` truncates libraries; at `287`, `if not pdf_path and ...` skips `links.enclosure.href` whenever `cdata["path"]` is `"storage:<file>.pdf"` (truthy), and `_resolve_local_pdf_path` returns `None` for both `storage:` and `http://.../file` enclosures; `file://` drops `netloc` (UNC paths); `startswith(w)` leaks sibling collections. |
| **D-03** | **CRITICAL** | `.pre-commit-config.yaml:21`, `cli.py:128` | Pre-commit runs `check-boundaries --staged` with default `--actor agent`, blocking human commits to `human-notes/` and `raw/`. |
| **D-04** | **HIGH** | `frontmatter.py:45`, `compile_tokens.py`, `figure_catalog.py`, `validate_okf.py`, `zotero_sync.py`, `config.py` | `Path.write_text(..., encoding="utf-8")` omits `newline="\n"`, writing CRLF on Windows across compiled tokens and vault files; missing `.gitattributes` + `core.autocrlf=true` causes cross-OS diff & SHA-256 drift. |
| **D-05** | **HIGH** | `research_kit/validators/validate_okf.py:39-40, 86-92, 47-59, 287-290` | (a) `_WIKILINK_RE`/`_MDLINK_RE` scan inside fenced code blocks & backticks causing false `OKF-DEAD-WIKILINK`/`OKF-DEAD-LINK`; (b) stem resolution collides (`wiki/index.md` vs `wiki/figures/index.md`); (c) `sources` citekeys never verified against `raw/papers/`; (d) `FigureResource` asset paths & `manifest.yml` SHA-256 never verified; (e) `promote_to_human_reviewed` doesn't enforce `wiki/` path or clear `stale_reason`; (f) `"## Red Contradictions"` mismatch with `ingest-zotero` & `annotations.md`. |
| **D-06** | **HIGH** | `research_kit/pipelines/figure_catalog.py:59-60, 71, 104-153` | (a) `shutil.copy2` raises `PermissionError [WinError 32]` on Windows (`SameFileError` on POSIX) on in-place re-registration; (b) unconditionally overwrites `human-reviewed` figure cards without trust downgrade; (c) discards `lint_png_file()` warnings; (d) embeds `preview.png` instead of vector `.svg`/`.pdf` with duplicate `(fig-id)=` + `:name: fig-id` MyST targets. |
| **D-07** | **HIGH** | `research_kit/validators/lint_figures.py:16, 77, 90-96, 181-192` | (a) `not text_nodes` skips `FIG-OUTLINED-TEXT` if 1 `<text>` node exists among outlined glyph paths; (b) `_FONT_SIZE_RE` misses XML attribute `font-size="4pt"`; (c) `lint_plot_script` misses `plt.rc("text", usetex=True)` and passes `uses_style` if `#0072B2` is in a comment. |
| **D-08** | **HIGH** | `research_kit/pipelines/search_index.py:212-233`, `config.py:13-17` | `qmd_search_or_fallback` is a `pass` stub; no 4 GB VRAM guard (`num_ctx`, `keep_alive`, mutual exclusion) or CPU-only semantic fallback exists for `laptop-4gb`. |
| **D-09** | **HIGH** | `research_kit/cli.py:165, 180-208, 224, 249` | `sync-zotero` reads `research-os.yml` only when `--config` is explicitly passed (ignoring `<vault>/research-os.yml` by default), and the other 10 subcommands never read `research-os.yml`; `register-figure` omits `--git-repo`/`--git-sha`/`--palette`/`--variables`/`--tags`; `log-disclosure` defaults log to CWD & omits `--compliance-tier`/`--human-reviewer`; `search` lacks `--mode hybrid`. |
| **D-10** | **MEDIUM** | `research_kit/pipelines/search_index.py:127, 168`, `lint_slop.py:74` | `fts_search` joins terms with `OR` (low multi-term precision); `exact_lookup` scans `EXEMPT_FILENAMES`; `lint_slop` counts raw LaTeX/MyST/URL tokens in word budgets. |
| **D-11** | **MEDIUM** | `tests/` | Zero `typer.testing.CliRunner` tests covering `cli.py`, zero mocked HTTP pagination/enclosure tests for `_fetch_zotero_local_bundle`, and zero end-to-end boundary/pre-commit tests. |

---

### Criterion 8: Clarity of Data & Guidelines for Agents

**Verdict:** *AAIF skills and 38-line `AGENTS.md` follow best-in-class concise design, but implicit frontmatter contracts, pipeline ownership ambiguities, and an unenforced `confidential/` air-gap create predictable agent errors.*

- **Observed Strengths (Evidence):**
  - All 6 `.agents/skills/*/SKILL.md` files pass `tests/test_skills_aaif.py` (`ALLOWED_AAIF_KEYS`, non-symlinked, `< 150` lines in `AGENTS.md`).
  - Diagnostic messages include `Fix:` hints (`models.py`, `validate_okf.py`, `lint_slop.py`).

- **Concrete Failure Modes & Gaps (Evidence):**
  1. **Implicit YAML Frontmatter Contracts:** Neither `AGENTS.md` nor `.agents/skills/*/references/` documents the exact YAML schema per OKF `type` (`LiteratureNote`, `Concept`, `Method`, `Synthesis`, `BookChapter`, `Computation`, `FigureResource`). `vault-starter/` only provides examples of `BundleIndex`, `Concept`, and `FigureResource`.
  2. **`raw/` vs. `wiki/` Pipeline Ownership Ambiguity:** `AGENTS.md:7` states deterministic pipelines write only to `raw/`, yet `sync_zotero_items` writes `wiki/inbox-queue.md` (`zotero_sync.py:402`) and `register_figure` writes `wiki/figures/` (`figure_catalog.py:100`). Agents need explicit rules stating which `wiki/` index/queue files are pipeline-owned vs. agent-owned.
  3. **Skill-to-Code Contract Drift:**
     - `ingest-zotero/SKILL.md:26` asks agents to surface Red contradictions without specifying the literal `## Red Contradictions` heading or `contradiction` tag checked by `validate_okf.py:287-289`.
     - `graduate-project/SKILL.md:17` requires git provenance flags absent from `cli.py:180-208`.
     - `build-figure/SKILL.md:16` hardcodes repo-relative `.mplstyle` paths that break in standalone vaults.
  4. **Enforceability Gap on `confidential/` Air-Gap:** Because `.gitignore:25` hides `**/confidential/`, `git diff --cached` never sees `confidential/` unless forced (`git add -f`), and no `.geminiignore`, `.claude/settings.json` deny rule, or local Ollama inference CLI (`research-kit summarize-confidential`) exists to stop a cloud agent from calling `read_file` on `confidential/`.

- **Architectural Trade-Offs:**
  - *Bloat `AGENTS.md` with schemas vs. `vault-starter/schemas/` + skill `references/`:* Keep `AGENTS.md` strictly `< 100` lines and place canonical per-type OKF templates in `.agents/skills/ingest-zotero/references/okf-schemas.md` (and `research_kit/schemas/`), validated deterministically in `validate_okf.py`.

---

## 3. Comprehensive Master Plan

### Part A — Phase 1–2 Remediation Sprint (Prioritized P0 -> P1 -> P2)

Execute these fixes in `d:\scientific-research-life` before starting Phase 3 template rollout so every downstream Copier vault inherits a sound, verified baseline.

#### Priority P0 (Correctness, Air-Gap & Data-Loss Blockers)

1. **Initialize Git Baseline & Cross-OS Line-Ending Determinism**
   - **Targets:** `.gitattributes` (new), `.gitignore`, `vault-starter/.gitignore` (new), `research_kit/{frontmatter.py,config.py}`, `research_kit/design_tokens/compile_tokens.py`, `research_kit/pipelines/{figure_catalog.py,zotero_sync.py}`, `research_kit/validators/validate_okf.py`.
   - **Action:**
     - Create `.gitattributes` with `* text=auto eol=lf` and binary rules (`*.png binary`, `*.pdf binary`, `*.epub binary`, `*.sqlite binary`).
     - Replace every `Path.write_text(..., encoding="utf-8")` across the 6 modules with a shared `write_utf8_lf(path: Path, content: str) -> None` helper in `frontmatter.py` (`with path.open("w", encoding="utf-8", newline="\n") as f: f.write(...)`).
     - Re-run `pixi run compile-tokens` and re-generate `vault-starter/` generated files so all files on disk are LF, then create the initial tagged Git commit (`v0.1.0-phase2-baseline`).
2. **Fix `check_boundaries.py` `raw/` Bypass, Pre-Commit Human Deadlock & Binary PDF Git-Leak Prevention**
   - **Targets:** `research_kit/validators/check_boundaries.py:55-68`, `.pre-commit-config.yaml:21`, `.geminiignore` (new), `.gitignore`, `vault-starter/.gitignore` (new).
   - **Action:**
     - Replace `if idx <= 1:` in `check_boundaries.py:58` (and accept an optional `vault_root: Path | None = None`) so when `"raw"` appears at any depth it is treated as protected if **(a)** `idx == 0` or `parts[idx - 1]` is a vault root (detected via sibling `wiki/` or `research-os.yml` on disk when present, or matching `vault_root`), **OR (b)** the subpath under `raw/` matches OKF raw zone conventions (`raw/(papers|books|readme\.md|_playbooks_inbox)`), while permitting non-vault fixtures only under explicit `idx >= 1 and lowered[idx - 1] in {"data", "src", "fixtures", "experiments"}` when no vault marker or OKF subpath matches (blocking both `D:/data/raw/papers/x.md` and `projects/p1/vault/raw/x.md` while allowing `experiments/raw/sensor.csv` and `src/raw/fixture.json`, preserving synthetic string-only unit tests).
     - Change `.pre-commit-config.yaml:21` to pass `--actor human` (blocking `confidential/` commits while permitting human edits to `human-notes/`), and add a separate `ci-agent-boundaries` mode (`--actor agent --cloud`).
     - Add `.geminiignore` (`**/confidential/**`, `**/.cache/**`), and add `raw/**/*.pdf`, `raw/books/**/*.epub`, and `raw/papers/**/extracted_figures/` to **both** repo `.gitignore` and `vault-starter/.gitignore` (alongside `confidential/`, `.cache/`, `*.sqlite*`, `.obsidian/workspace*.json`, `research-os.local.yml`, `.env*`) so staged copyrighted PDFs/EPUBs are backed up strictly via `restic + rclone` and never committed to Git.
3. **Fix `zotero_sync.py` Pagination, Stored-Files PDF Resolution & Collection Leak**
   - **Targets:** `research_kit/pipelines/zotero_sync.py:109-120, 240-303`.
   - **Action:**
     - Add `start` / `Total-Results` pagination loop (`limit=100`) on `/api/users/0/collections`, `/api/users/0/items/top`, and `/children`.
     - Change collection filter (`line 257`) to exact match or hierarchical sub-collection check using `parentCollection` keys (eliminating `startswith` leaks).
     - Fix `_resolve_local_pdf_path()` UNC `file://server/share/...` handling via `parsed.netloc`.
     - Fix the `zotero_sync.py:286-288` truthiness bug (`if not pdf_path and ...` skips `links.enclosure.href` whenever `cdata["path"]` is `"storage:<file>.pdf"`): read `links.enclosure.href` **independently** of `cdata["path"]` (carrying both `storage_path` and `enclosure_url`), then resolve Zotero **Stored Files** (`storage:<filename>.pdf`) by (a) probing `zotero_storage_dir / child["key"] / filename` (from `research-os.local.yml`), and (b) downloading `links.enclosure.href` (`http://127.0.0.1:23119/api/users/0/items/<key>/file`) into `raw/papers/<citekey>/source.pdf` (gitignored via `raw/**/*.pdf` and backed up via `restic + rclone`, never committed to Git), handling Zotero "download as needed" HTTP `404` / offline enclosure responses gracefully with a warning + `pdf_missing_offline: true` metadata flag instead of aborting the sync.
     - Prune `wiki/inbox-queue.md` automatically whenever `wiki/literature/<citekey>.md` already exists.

#### Priority P1 (Validator Accuracy, CLI Wiring & Skill-to-Code Parity)

4. **Wire `ResearchOSConfig` Auto-Discovery & Missing CLI Options**
   - **Targets:** `research_kit/cli.py`, `research_kit/config.py`, `research_kit/design_tokens/__init__.py`.
   - **Action:**
     - Auto-load `<vault>/research-os.yml` overlaid by `<vault>/research-os.local.yml` in `sync-zotero`, `validate-vault`, `index-vault`, `search`, `register-figure`, and `log-disclosure` (defaulting `--log` to `<vault>/AI_DISCLOSURE_LOG.tsv`).
     - Expose `--git-repo`, `--git-sha`, `--palette`, `--variables`, `--tags` on `register-figure` (`cli.py:180-208`).
     - Expose `--compliance-tier` and `--human-reviewer` on `log-disclosure` (`cli.py:245-257`).
     - Add `research_kit.design_tokens.get_mplstyle_path(venue)` via `importlib.resources` so plotting scripts inside standalone Copier vaults never hardcode `research_kit/design_tokens/compiled/...`.
5. **Harden `validate_okf.py`, `lint_figures.py`, `figure_catalog.py`, and `lint_slop.py`**
   - **Targets:** `research_kit/validators/{validate_okf.py,lint_figures.py,lint_slop.py}`, `research_kit/pipelines/figure_catalog.py`.
   - **Action:**
     - `validate_okf.py`: strip fenced code blocks (```` ```...``` ````) and inline backticks before link scanning; disambiguate `rel_no_ext` collisions when multiple stems match (emit `OKF-AMBIGUOUS-WIKILINK` warning); cross-check `sources: [citekey]` for `LiteratureNote` cards against `raw/papers/<citekey>/` (when `raw/papers/` exists) and for `BookChapter` cards against `raw/books/<citekey>/` (when `raw/books/` exists), while emitting a `warning` (not `error`) for `Concept`/`Method`/`Synthesis`/`Computation` cards citing books or external BibTeX keys without local `raw/` captures; verify `FigureResource` asset paths and `manifest.yml` SHA-256; enforce `path` inside `wiki/` and clear `stale_reason` in `promote_to_human_reviewed`; refresh `review-queue.md` on `promote-trust` and separate `wiki/figures/*.md` (`machine-confirmed`) into a collapsible/secondary section; also scan `raw/papers/*/annotations.md` for non-empty `## Red` buckets to surface unresolved Red contradictions in `review-queue.md`.
     - `figure_catalog.py`: handle in-place re-registration (`src.resolve() == dest.resolve()`) without `PermissionError`/`SameFileError`; downgrade `trust_tier` if updating a `human-reviewed` card; surface `lint_png_file()` warnings; prefer `.svg` (or `.pdf`) in MyST `{figure}` blocks when present, **keeping `(fig-<id>)=` above the directive** (preserving `tests/test_figure_catalog.py:59` and `myst.xref.json` target resolution) and dropping duplicate `:name: fig-<id>` from the `{figure}` directive options.
     - `lint_figures.py`: strip comments/strings appropriately before checking `uses_style`; detect `plt.rc("text", usetex=True)`; parse XML `font-size` attributes (`root.iter()`) in addition to CSS `font-size:`; detect outlined text when `len(path_nodes) > 50` and glyph-like short subpaths exist even if a few `<text>` nodes remain.
     - `lint_slop.py`: strip fenced code/display-math blocks and URLs before counting prose words; fix `AGENTS.md:26-28` and `cli.py:45` docstrings.
6. **Improve `search_index.py` Precision & Add `vault-starter/` Completeness**
   - **Targets:** `research_kit/pipelines/search_index.py:124-188`, `vault-starter/`.
   - **Action:**
     - Change `fts_search` to execute `AND` first and fall back to `OR` only when `AND` returns 0 hits; skip `EXEMPT_FILENAMES` in `exact_lookup`.
     - Add canonical `raw/papers/karpathy2026llmwiki/{metadata.json,citation.bib,annotations.md}` provenance in `vault-starter/` (keeping `validate-vault` at `0 errors, 0 warnings` without `Concept` missing-source warnings) and create `.gitkeep` folders for `raw/{papers,books}`, `wiki/{literature,methods,syntheses,computations,books}`, and `confidential/`.

#### Priority P2 (Test Coverage, CI & Hook Tooling)

7. **Add `prek` + CI Workflow + `CliRunner` & Mocked Integration Tests**
   - **Targets:** `pixi.toml`, `.github/workflows/ci.yml` (new), `tests/test_cli_and_integration.py` (new).
   - **Action:**
     - Add `prek` (or `pre-commit`), a dedicated `format-check = "ruff format --check research_kit tests"` task in `pixi.toml`, and a `tokens.yml` compiled-drift test (`test_compiled_tokens_up_to_date`).
     - Add `CliRunner` tests covering all 11 CLI subcommands, mocked `httpx` Zotero pagination + `storage:`/`http://` PDF enclosure sync (including HTTP `404` "download as needed" graceful fallback), `check_boundaries.py` nested `raw/` depth cases (`D:/data/raw/papers/x.md` blocked vs. `experiments/raw/sensor.csv` allowed), and `validate_okf.py` code-block/`BookChapter`/`Concept` citation checks.

---

### Part B — Phase 3 Detailed Specifications & Roadmap

#### Milestone 3.1: Copier Templates & Multi-Author Chair Blueprint

**Objective:** Turn `d:\scientific-research-life` into a cloneable chair blueprint using `copier` (`>= 9.3` added to `pixi.toml` `[pypi-dependencies]` and `pyproject.toml`).

1. **Three Canonical Templates under `templates/` & Safe `copier update` Rules:**
   - `templates/plane1-vault/` (Lifelong Commons):
     - Scaffolds `AGENTS.md` (self-contained vault charter), `.agents/skills/` (copied materialized AAIF folders, never symlinks), `.gitignore` (excluding `raw/**/*.pdf`, `raw/books/**/*.epub`, `raw/papers/**/extracted_figures/`, `confidential/`, `.cache/`, `*.sqlite*`, `.obsidian/workspace*.json`, `research-os.local.yml`, `.env*`), `.gitattributes` (`* text=auto eol=lf`), `.geminiignore`, `wiki/myst.yml` (making Plane 1 `wiki/` a valid MyST project for cross-plane references), a thin `pixi.toml` (with `validate-vault = "research-kit validate-vault ."`, `doctor = "research-kit doctor ."` for standalone vaults when `research-kit` is installed globally via `uv tool install --editable <repo>` or `pixi global`), `raw/{papers,books}/`, `human-notes/`, `confidential/README.md`, `wiki/{index.md,log.md,review-queue.md,inbox-queue.md,literature,concepts,methods,syntheses,computations,figures,books}/`, `assets/figures/`, `.obsidian/{bases/figures.base,snippets/zotero-6color-highlights.css}`, and `AI_DISCLOSURE_LOG.tsv`.
   - `templates/plane2-project/` (Paper / Thesis / Grant Lab):
     - Scaffolds `pyproject.toml`, `pixi.toml`, `notebooks/` (`marimo` reactive analysis), `src/`, `figures/` (local scripts importing `research_kit.design_tokens.get_mplstyle_path("dfg-a4")`), `paper/` (`myst.yml` + `main.md` + `myst.xref.json` pointing to Plane 1 vault), `slides/` (`deck.yml` for `chair-slide-16x9`), and `Makefile` / Pixi tasks (`build-paper`, `build-slides`, `graduate`).
   - `templates/book-lab/` (Monograph / Textbook Lab):
     - Scaffolds `book-labs/<book-slug>/` with `book.yml`, `notes/`, and `computations/` linked to `raw/books/<citekey>/` and `wiki/books/`.
   - **Non-Destructive `copier.yml` `_skip_if_exists` Rules:** Configure `_skip_if_exists` in `copier.yml` for `wiki/**`, `human-notes/**`, `raw/**`, `confidential/**`, `assets/figures/**`, `research-os.yml`, `research-os.local.yml`, and `AI_DISCLOSURE_LOG.tsv` so running `copier update` rolls out `.agents/skills/**` and `AGENTS.md` updates across chair vaults without overwriting or conflicting with researcher data.
2. **Config Split (`research-os.yml` vs. `research-os.local.yml`):**
   - `research-os.yml` (Git-tracked, shared chair config): `chair_name`, `zotero_watch_collections`, `zotero_watch_tags`, `default_venue`, `okf_version: "0.3"`.
   - `research-os.local.yml` (Gitignored, per-machine): `researcher_id`, `hardware_profile` (`laptop-4gb` | `workstation-16gb` | `remote-chair-gpu`), `local_llm_endpoint`, `local_llm_model`, `ollama_num_ctx: 4096`, `zotero_api_url`, `zotero_storage_dir`, `rclone_remote`.
3. **Merge-Conflict-Free Multi-Author Vault Layout:**
   - Replace single append-only `wiki/log.md` writes in pipelines with sharded monthly/author logs (`wiki/logs/YYYY-MM-<researcher_id>.md`) and keep `wiki/index.md`, `wiki/figures/index.md`, and `wiki/review-queue.md` deterministically generated by `research-kit rebuild-indexes` (either CI-updated on `main` or pre-commit regenerated).

#### Milestone 3.2: Marimo + MyST Publishing Stack (`dfg-a4`)

**Objective:** Connect Plane 2 computation (`marimo 0.26.0`, already installed) and Plane 1 figures (`assets/figures/`) to reproducible `dfg-a4` Typst PDFs (`typst 0.15.1`, already installed).

1. **Dependencies & Font Portability:** Install `mystmd` (`npm install -g mystmd` or `pixi` `nodejs` + local `node_modules/.bin/myst`), `sympy`, and verify `typst 0.15.1` on `PATH`. Update `tokens.yml:46-48` to add open-source Linux/AVF font fallbacks (`Liberation Sans`, `Noto Sans` for `sans`/`presentation`; `Liberation Serif` for `serif`) alongside the existing `DejaVu Sans`, `DejaVu Serif`, `Arial`, and `Cambria` entries so Typst/Matplotlib builds succeed without missing-font errors on Linux and ChromeOS AVF.
2. **Authored `dfg-a4` Typst Template & `wiki/myst.yml` Project:**
   - Because upstream `mystmd` does not ship a `dfg-a4` template, author `templates/typst/dfg-a4/` (`template.yml` + Typst `.typ` layout consuming `myst-theme-tokens.yml`) inside the repository/template pack.
   - Include `wiki/myst.yml` in `vault-starter/` and `templates/plane1-vault/` so Plane 1 `wiki/` is a valid MyST project for `references: plane1:` resolution.
3. **Cross-Plane Transclusion via `myst.xref.json`:**
   - Plane 1 `research-kit build-xref <vault>` (or `myst build` inside `wiki/`) generates `wiki/myst.xref.json` mapping `(fig-<id>)=` anchors in `wiki/figures/<id>.md` and `[[concept]]` slugs.
   - Plane 2 `paper/myst.yml` configures `references: plane1: ../<vault>/wiki` (using `wiki/myst.yml` + `myst.xref.json`) and `exports: [{ format: typst, template: ../../templates/typst/dfg-a4, output: build/paper.pdf }]` consuming `myst-theme-tokens.yml`.
   - `figure_catalog.py` stores relative paths to `.svg`/`.pdf` vectors for Typst/LaTeX builds with `.png` previews for Obsidian/HTML.
4. **`graduate-project` Automation:**
   - Add `research-kit graduate <plane2-dir> --vault <vault> --tag <vX.Y>` that checks clean `git status` + tag SHA (or `--doi`), copies validated authored figures via `register-figure --origin authored --git-repo ... --git-sha ...`, scaffolds a `Synthesis` or `Concept` draft, runs `validate-vault` + `index-vault`, and logs disclosure.

#### Milestone 3.3: Independent Declarative PPTX Builder (`chair-slide-16x9`)

**Objective:** Build an editable PowerPoint (`16:9`) deck generator decoupled from Quarto/Marp, driven by `deck-theme.json` (`compile_tokens.py:140-155`).

1. **Dependencies:** Add `python-pptx` to `pixi.toml` / `pyproject.toml`; install LibreOffice (`soffice`) on host/CI; reuse already-installed `pymupdf` (`>=1.25`) for PDF-to-PNG rendering (zero Poppler needed).
2. **Declarative Assertion-Evidence Schema (`deck.yml`):**
   - Deck metadata (`title`, `author`, `venue: chair-slide-16x9`, `vault_path`) + `slides:` list where each slide specifies:
     - `layout`: `title` | `assertion-figure` | `assertion-two-col` | `assertion-table` | `section`
     - `headline`: Assertion sentence strictly **`<= 14` words** (`deck-theme.json` `headline_max_words: 14`, 24 pt Arial)
     - `evidence`: `fig_id` (resolved from `<vault>/assets/figures/<fig_id>/manifest.yml`, preferring `.png` at `>= 200` DPI or SVG-to-PNG rasterization for Office compatibility) or `bullets` (`<= 4` bullets, `<= 12` words each, 14 pt) or `table`
     - `citation` & `notes` (speaker notes).
3. **CLI & Visual QA Loop (`research-kit build-deck deck.yml`):**
   - Lints `deck.yml` deterministically (headline word count `<= 14`, figure existence & `chair-slide-16x9` aspect check, no cliché filler).
   - Builds `build/deck.pptx` (`13.333 x 7.5 in`) using `python-pptx` and `deck-theme.json` Okabe-Ito/semantic colors.
   - Runs `soffice --headless --convert-to pdf build/deck.pptx --outdir build/` -> renders each PDF page via `pymupdf` at `150 DPI` into `build/qa_slides/slide_01.png ...` so human or vision-capable agent QA inspects text clipping/overlap before presenting.

#### Milestone 3.4: Feynman-Probe Execution & Research Goal Ingress

1. **Executable `feynman-probe` (`research-kit probe <card.md>`):**
   - Add `sympy` to `pixi.toml`/`pyproject.toml`. Extract `python`/`sympy` verification blocks (or run companion `wiki/computations/<slug>.py` / Marimo script), record pass/fail + timestamp in `meta["probe_status"]` and `wiki/logs/`, and guide `promote-trust --human <id>`.
2. **Research Goal & Hypothesis Ingress (`ProjectGoal` OKF Card):**
   - Add `ProjectGoal` to `OKF_ALLOWED_TYPES` (`validate_okf.py:17-26`) and `wiki/goals/` with frontmatter (`type: ProjectGoal`, `status: active|paused|graduated`, `plane2_repo`, `target_venue`, `key_questions`, `linked_concepts`, `linked_papers`).
   - Add `research-kit add-goal <vault> --title "..." --venue dfg-a4` and include active `ProjectGoal` open questions in `search` / `ingest-zotero` context so newly ingested Zotero papers automatically map against active PhD/chair research questions.

---

### Part C — Phase 4 Detailed Specifications & Roadmap

#### Milestone 4.1: Book & Monograph Pipeline

1. **Ingestion (`research-kit sync-book`):**
   - Ingests items in Zotero collection `20_Reading-Books` or local EPUB/PDF monographs into `raw/books/<citekey>/`.
   - Splits PDF/EPUB TOC into chapter-bounded `chapters/ch01_<slug>.md` chunks (avoiding full-book context overflow) + `metadata.json` + `toc.json`.
   - Adds **Google Play Books Markdown pull**: `rclone copy gdrive:"Play Books Notes" <vault>/raw/books/_playbooks_inbox/` -> deterministic parser normalizes Play Books exported Google Docs (via `rclone` `--drive-export-formats md` or `docx` + `pandoc`) into `raw/books/<citekey>/annotations.md` mapped to the 6-color/heading convention.
2. **Synthesis (`BookChapter` & `Computation` Workflows):**
   - Compiles bounded `BookChapter` cards (`<= 1200` words, `wiki/books/<citekey>-ch01.md`) and links derivations to `book-labs/<book-slug>/` Marimo/SymPy notebooks (`type: Computation`, `<= 800` words).

#### Milestone 4.2: Cross-Platform Sync, Encrypted Backup & 4 GB VRAM Local Inference

1. **Google Drive (5 TB) Safe Boundary + `restic` + `rclone` Architecture:**
   - **Rule:** Never place `.git/`, `.pixi/`, `.cache/`, or live `zotero.sqlite` inside a Google Drive Desktop mirror folder.
   - **Plain-Text Git Remote:** `wiki/`, `human-notes/`, `assets/figures/`, `AI_DISCLOSURE_LOG.tsv`, and Plane 2 code sync via standard Git (`GitHub`/`GitLab`/chair Git server), with `raw/**/*.pdf`, `raw/books/**/*.epub`, and `raw/papers/**/extracted_figures/` strictly excluded by `.gitignore`.
   - **Binary & Confidential Backup (`research-kit backup <vault>`):** Uses `restic` over `rclone` (`gdrive:research-os-backups/<researcher_id>`) with client-side encryption (`RESTIC_PASSWORD` in OS keyring / `.env` outside Drive) to back up `raw/`, `confidential/`, and a clean `sqlite3 .backup` snapshot of `zotero.sqlite` on a non-agent schedule.
2. **Android Support (Zotero Android + Obsidian Mobile):**
   - **Primary Path (Option 1 — Zotero Stored Files):** Android uses Zotero Android + WebDAV/Zotero Cloud; desktop Zotero syncs `storage:<key>/<file>.pdf`, and fixed `zotero_sync.py` resolves `storage:` / HTTP enclosures into `raw/papers/` (handling "download as needed" HTTP `404` / offline status gracefully). Obsidian Mobile syncs the Git vault via GitSync/Termux while `.obsidian/workspace-mobile.json` remains gitignored.
   - **Alternative Path (Option 2 — ZotMoov + Syncthing-Fork + Rectoly):** Documented for users exceeding free Zotero Cloud storage without WebDAV; Syncthing-Fork mirrors the linked PDF folder to Android (`file://` / relative paths), avoiding Google Drive lock conflicts. **Explicit Mutual-Exclusion Warning:** Do **not** enable ZotMoov on a Zotero Desktop profile shared with Zotero Android—ZotMoov moves attachments out of Zotero storage, stripping Stored Files from Zotero Cloud/WebDAV and deleting them from Zotero Android on the same profile.
3. **ChromeOS AVF & Linux/WSL2 Parity:**
   - Add `"linux-aarch64"` to `pixi.toml:6`.
   - Address **ChromeOS AVF localhost (`127.0.0.1`) VM isolation**: services running on ChromeOS/Android (e.g., Zotero Android or host Ollama on `127.0.0.1:23119`/`11434`) are **not** reachable on `127.0.0.1` inside the AVF Debian VM. On ChromeOS AVF, use Zotero `--from-json` bundle export via the ChromeOS shared folder (`/mnt/chromeos/...`), `zotero-native-mcp` / Zotero WebDAV sync, and CPU-only `research-kit` or remote `remote-chair-gpu` endpoints instead of assuming host `127.0.0.1`.
   - Provide `scripts/bootstrap-wsl-or-avf.sh` and `scripts/bootstrap-windows.ps1` that install `pixi`, add `~/.pixi/bin` to `PATH`, install `prek`, `mystmd`, `rclone`, `restic`, and verify `typst` + `soffice` + open-source fonts (`Liberation`/`Noto`/`DejaVu`).
4. **4 GB VRAM (`laptop-4gb`) Local Inference & CPU Hybrid Search:**
   - Implement `research_kit/pipelines/local_llm.py` targeting Ollama's native `/api/chat` endpoint (`http://127.0.0.1:11434/api/chat`)—explicitly normalizing `cfg.local_llm_endpoint` via `endpoint.rstrip("/").removesuffix("/v1")` before appending `/api/chat` (since `research_kit/config.py:26` and `vault-starter/research-os.yml:3` default `local_llm_endpoint` to `http://127.0.0.1:11434/v1`)—with hard `laptop-4gb` safeguards: `num_ctx: 4096`, **`think: false`** (explicitly disabling Qwen3 `<think>` reasoning trace bloat so reasoning tokens do not exhaust the `4096`-token context during map-reduce), `keep_alive: "2m"`, chunked map-reduce (`<= 2500` tokens/chunk) for `confidential/` PDFs/reviews (`research-kit summarize-confidential <file>`), and `check_boundaries` enforcement rejecting any cloud endpoint if path contains `confidential/`.
   - Implement CPU-only semantic hybrid search (`fastembed` quantized ONNX explicitly pinned with **`providers=["CPUExecutionProvider"]`** so `onnxruntime` never allocates CUDA/DirectML VRAM alongside Ollama, or `model2vec`, 0 VRAM) in `search_index.py` for `laptop-4gb`, and real JSON parsing in `qmd_search_or_fallback()` for `workstation-16gb` / `remote-chair-gpu` (`--mode hybrid` on `cli.py`).

#### Milestone 4.3: Chair-Wide Blueprint Onboarding & Non-Agent Self-Evolution

1. **15-Minute Chair Onboarding Runbook (`docs/chair-onboarding.md`):**
   - `pixi` + `uv tool install --editable <repo>` (or `pixi global` / thin vault `pixi.toml`) -> `copier copy gh:<chair>/scientific-research-life my-vault` -> configure `research-os.local.yml` -> run `research-kit doctor my-vault` (new preflight command checking `pixi`, `git`, `typst`, `zotero` API, `ollama`, `rclone`, `restic`, `soffice`, and VRAM profile).
2. **Zero-LLM Scheduled Maintenance (`pixi run maintain`):**
   - Windows Task Scheduler / Linux `systemd --user` timer executes weekly without invoking any LLM: `sync-zotero` -> `validate-vault --write-queue --downgrade-stale` -> `rebuild-indexes` -> `index-vault` -> `backup` (`restic + rclone`).
3. **Monthly `correct-audit` Loop:**
   - Automated report summarizes `git log -n 30`, `review-queue.md`, and tracked `AI_DISCLOSURE_LOG.tsv`; recurring agent failure modes are promoted into `research_kit/validators/` + `tests/` while keeping `AGENTS.md < 150` lines.

---

### Part D — Step-by-Step End-to-End Verification Checklist

Run these sequential checks after each remediation/implementation milestone. On native **Windows PowerShell 5.1**, `&&` is a `ParserError` (`InvalidEndOfLine`), so run each command on its own line (or chain with `; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }`) and invoke `& "$env:USERPROFILE\.pixi\bin\pixi.exe"` if `pixi` is not yet on `PATH`:

#### Phase 1–2 Baseline & Remediation Gates
- [ ] **Step 1 — Git, Line Endings & Hook Check:**
  - Run (line-by-line in PowerShell 5.1):
    ```powershell
    git status
    git log -n 3 --oneline
    prek run --all-files
    ```
    *(Or `pre-commit run --all-files` if using `pre-commit`.)*
  - Expect: Clean working tree on committed `main`, zero CRLF violations under `.gitattributes`, all hooks pass, and committing a test change in `vault-starter/human-notes/` succeeds with `--actor human` while `pixi run research-kit check-boundaries --actor agent vault-starter/raw/x.md` exits `1` (`BOUNDARY-RAW-IMMUTABLE`) at any path depth (including `D:/data/raw/papers/x.md`, while allowing non-vault `experiments/raw/sensor.csv`).
- [ ] **Step 2 — Unit, Lint, Format, Type & Vault Gates:**
  - Run (line-by-line in PowerShell 5.1; `pixi run validate-vault` targets `vault-starter` per `pixi.toml:34`, while non-starter vaults use `pixi run research-kit validate-vault <vault>`):
    ```powershell
    pixi run compile-tokens
    pixi run ruff format --check research_kit tests
    pixi run lint
    pixi run test
    pixi run validate-vault
    ```
    *(Once `format-check = "ruff format --check research_kit tests"` is added to `pixi.toml` per Part A Item 7, `pixi run format-check` replaces line 2; avoid `pixi run format --check` because Pixi forwards extra flags verbatim after task arguments.)*
  - Expect: `All checks passed!`, `Success: no issues found`, all tests pass (including new `CliRunner` + mocked Zotero pagination/`storage:`/`404` fallback tests), `Summary: 0 error(s), 0 warning(s).`

#### Zotero Ingress, Search & Confidential 4 GB VRAM Gates
- [ ] **Step 3 — Zotero 6-Color Ingress & Four-Route Search:**
  - Run (with Zotero Local API active or `--from-json` fixture containing `storage:` PDF + 6-color annotations):
    ```powershell
    pixi run research-kit sync-zotero --vault vault-starter
    pixi run research-kit index-vault vault-starter
    pixi run research-kit search vault-starter "<citekey>" --mode exact
    pixi run research-kit search vault-starter "bounded autonomy" --mode hybrid
    ```
  - Expect: `raw/papers/<citekey>/{metadata.json,citation.bib,annotations.md,fulltext.md,figures_manifest.json}` staged (and any downloaded `source.pdf` ignored by `raw/**/*.pdf` in `.gitignore`); 6 color headings in `annotations.md`; `inbox-queue.md` lists paper and prunes it once `wiki/literature/<citekey>.md` is validated; all 4 search routes return ranked hits with `fastembed` pinned to `CPUExecutionProvider` (0 VRAM).
- [ ] **Step 4 — Confidential Air-Gap & 4 GB VRAM Guard:**
  - Run: `pixi run research-kit check-boundaries vault-starter/confidential/review.pdf --cloud`
  - Expect: Exit `1` (`BOUNDARY-CONFIDENTIAL-AIRGAP`).
  - Run (with Ollama `qwen3:4b` active): `pixi run research-kit summarize-confidential vault-starter/confidential/review.pdf`
  - Expect: Summary generated via `127.0.0.1:11434` with `num_ctx <= 4096` and `think: false`; `nvidia-smi` peak VRAM `< 3.8 GiB`; `git status` shows `confidential/` completely ignored.

#### Phase 3 Publishing, PPTX & Goal Gates
- [ ] **Step 5 — Lifelong Figure Vault & `dfg-a4` MyST Transclusion:**
  - Run:
    ```powershell
    $scriptPath = "vault-starter/assets/figures/dfg-token-scaling-example/source.py"
    pixi run research-kit lint-figure $scriptPath --venue dfg-a4
    pixi run research-kit register-figure --vault vault-starter --fig-id test-scaling --title "Test Scaling" --claim "..." --source $scriptPath --svg "vault-starter/assets/figures/dfg-token-scaling-example/figure.svg" --png "vault-starter/assets/figures/dfg-token-scaling-example/preview.png" --git-sha "<sha>"
    ```
  - Run inside Plane 2 `paper/`: `myst build --typst`
  - Expect: `manifest.yml` records `git_sha` and LF checksums; `wiki/myst.yml` + `myst` resolves `(fig-test-scaling)=` via `myst.xref.json` and compiles `build/paper.pdf` using `templates/typst/dfg-a4/` and `typst 0.15.1` without errors.
- [ ] **Step 6 — `chair-slide-16x9` Declarative PPTX + Visual PNG QA:**
  - Run: `pixi run research-kit build-deck slides/deck.yml`
  - Expect: Assertion-Evidence linter verifies every slide headline `<= 14` words; produces `build/deck.pptx`, runs `soffice --headless --convert-to pdf`, and renders `build/qa_slides/slide_*.png` via `pymupdf` for visual inspection.
- [ ] **Step 7 — Feynman Probe & Goal Traceability:**
  - Run:
    ```powershell
    $reviewerId = "<id>"
    pixi run research-kit probe vault-starter/wiki/concepts/bounded-autonomy-okf.md
    pixi run research-kit promote-trust vault-starter/wiki/concepts/bounded-autonomy-okf.md --human $reviewerId
    ```
  - Expect: SymPy/Python checks pass, `verified_hash` stamped, `review-queue.md` refreshed.

#### Phase 4 Book, Backup & Chair Blueprint Gates
- [ ] **Step 8 — Book Split, Encrypted Backup & Standalone Copier Clone:**
  - Run (from `d:\scientific-research-life`):
    ```powershell
    $bookCitekey = "<book_citekey>"
    pixi run research-kit sync-book --vault vault-starter $bookCitekey
    pixi run research-kit backup vault-starter --dry-run
    ```
  - Standalone chair vault clone check (using globally installed `uv tool install --editable d:\scientific-research-life`, or `pixi run` inside `test-chair-vault`'s template-generated `pixi.toml`, or `pixi run` from `d:\scientific-research-life` targeting `test-chair-vault`):
    ```powershell
    $chairVault = "test-chair-vault"
    copier copy templates/plane1-vault $chairVault
    research-kit doctor $chairVault
    research-kit validate-vault $chairVault
    ```
    *(If `research-kit` is not installed globally via `uv tool` / `pixi global`, run `pixi run research-kit doctor test-chair-vault` and `pixi run research-kit validate-vault test-chair-vault` from `d:\scientific-research-life` or inside `test-chair-vault` via its scaffolded `pixi.toml`.)*
  - Expect: Chapter chunks created under `raw/books/<citekey>/`; `restic + rclone` dry-run targets `raw/`, `confidential/`, and `zotero.sqlite` snapshot outside Git; newly cloned chair vault passes `doctor` and `validate-vault` with `0` errors on first run.
