# Concrete Daily Usage Workflows (`v0.3.0-phase4`)

This document describes the **7 end-to-end daily workflows** for a PhD researcher or chair member using `scientific-research-life` across **Windows 11**, **Linux / WSL2**, **ChromeOS AVF**, **Android / Google Drive**, **Zotero 10**, **Obsidian**, **Pixi**, and **coding-agent / MCP harnesses**.

Every step is tagged explicitly:
- **`[Auto CLI]`** — Deterministic zero-LLM Python command executed by `research-kit` or `pixi`.
- **`[Manual Human]`** — Sovereign human reading, thinking, certification, or OS/app action.
- **`[Agent-Assisted]`** — Bounded coding-agent task using `.agents/skills/*/SKILL.md` (with optional MCP tools).
- **`[Gap]`** — Verified missing link, manual bridge, or limitation in `v0.3.0-phase4`.

*(Command note: inside a standalone vault/project with editable `research-kit` installed, run `research-kit ...`; inside a checkout of `scientific-research-life`, prefix with `pixi run research-kit ...`, or use `pixi run --manifest-path <repo>/pixi.toml research-kit ...`.)*

---

## Workflow 1: Paper & Research-Goal Ingress (Zotero 10 -> `raw/` + `wiki/goals/`)

**Goal:** Register what research questions matter, curate papers in Zotero 10 with 6-color highlights, and stage immutable captures into `raw/papers/`.

1. **`[Auto CLI]` Register and inspect active `ProjectGoal` cards:**
   ```bash
   research-kit add-goal <vault> \
     --title "Sample-Efficient PINN Boundary Preconditioning" \
     --slug pinn-preconditioning \
     --venue dfg-a4 \
     -q "Does domain decomposition reduce condition number linearly?" \
     --plane2-repo ../2026-pinn-study

   research-kit list-goals <vault> --status active
   ```
   Creates `wiki/goals/pinn-preconditioning.md` (`type: ProjectGoal`, `trust_tier: machine-confirmed`) and logs an entry to `wiki/logs/YYYY-MM-<researcher_id>.md`.
2. **`[Manual Human]` Read and highlight in Zotero 10 Desktop or Zotero Android:**
   - Apply the **6-color highlight grammar**: **Yellow** (core claims), **Green** (methods/equations), **Blue** (definitions/assumptions), **Orange** (confusion/open questions), **Red** (contradictions/skepticism), **Purple** (ideas/memorable quotes).
   - Tag the item `status/to-digest` (or `status/reading`) or place it in a watched collection (`10_Active-Projects`, `20_Reading-Books`, `99_Test-Sandbox`).
   - *(Android note)* Zotero Android works via **Stored Files + Zotero Cloud/WebDAV**; never enable ZotMoov on desktop on the same profile.
3. **`[Auto CLI]` Deterministically stage Zotero captures into `raw/papers/`:**
   ```bash
   research-kit sync-zotero --vault <vault>
   ```
   Writes `raw/papers/<citekey>/{metadata.json,citation.bib,annotations.md,fulltext.md,figures_manifest.json,extracted_figures/}` (skipping unchanged items via `content_sha256`) and updates `wiki/inbox-queue.md`.
   *(WSL2 note)* Run `sync-zotero` from Windows PowerShell or configure WSL2 mirrored networking + `zotero_storage_dir` in `research-os.local.yml`.
   *(ChromeOS AVF note)* Because `127.0.0.1` is isolated inside the AVF VM, Zotero Local API is unreachable; offline transfer requires `--from-json <bundle.json>`.
   *(Next handoff)* Newly staged citekeys in `wiki/inbox-queue.md` are ready for `.agents/skills/ingest-zotero/SKILL.md` in Workflow 2.
4. **`[Gap]` Verified ingress limitations in `v0.3.0-phase4`:**
   - `--from-json` requires `research_kit`'s internal JSON bundle schema (`[{"item": ..., "pdf_path": ..., "annotations": [...]}]` or `{"items": [...]}`), **not** native Zotero CSL-JSON or Better BibTeX JSON.
   - `sync-zotero` extracts **raster** images (`>= 150px`) only; vector-only PDF plots are not extracted automatically.
   - `needs_math_ocr` in `metadata.json` is currently a flag-only marker and is not automatically routed to RapidOCR.
   - There is no offline `zotero.sqlite` reader fallback when Zotero Desktop is closed, and `ProjectGoal` cards are not auto-linked during `sync-zotero`.

---

## Workflow 2: Autonomous Digestion, Linking & Feynman Promotion

**Goal:** Turn staged `raw/papers/<citekey>/` captures into bounded, citation-grounded OKF v0.3 cards and promote verified concepts to `human-reviewed`.

1. **`[Auto CLI]` Inspect the inbox queue and retrieve existing knowledge (Four-Route Search):**
   Read `wiki/inbox-queue.md` and run `search` before authoring anything new (Edit-Over-Add):
   ```bash
   research-kit list-goals <vault> --status active
   research-kit search <vault> "<citekey>" --mode exact
   research-kit search <vault> "<concept-stem>" --mode graph
   research-kit search <vault> "<topic keywords>" --mode bm25 --limit 10
   research-kit search <vault> "<topic keywords>" --mode hybrid --limit 10
   ```
   - **`[Gap]`** `--mode hybrid` tries `qmd`, then `fastembed` (`[feature.vision]`, unsupported on `linux-aarch64`), and **silently falls back to BM25** with no user-facing notice when neither is installed.
2. **`[Agent-Assisted]` Run the `ingest-zotero` skill (`.agents/skills/ingest-zotero/SKILL.md`):**
   - Read `raw/papers/<citekey>/{metadata.json,annotations.md,fulltext.md}` (read-only; never edit `raw/`).
   - Compile `wiki/literature/<citekey>.md` (`type: LiteratureNote`, `trust_tier: machine-confirmed`, `sources: [<citekey>]`, `<= 900` prose words, `<= 6` H2 sections, inline `[@<citekey>, p. X]`, literal `## Red Contradictions` / tag `contradiction` when Red highlights exist).
   - Update existing `wiki/concepts/` or `wiki/methods/` cards rather than creating duplicates (editing a `human-reviewed` card must reset `trust_tier: unverified`).
   - Register high-value extracted figures (`register-figure --vault <vault> --origin extracted --fig-id ... --title "..." --claim "..." --citekey <citekey> ...`).
   - Append a concise log entry to the sharded log `wiki/logs/YYYY-MM-<researcher_id>.md`.
3. **`[Auto CLI]` Validate, re-index, and disclose AI assistance:**
   ```bash
   research-kit validate-vault <vault> --write-queue
   research-kit index-vault <vault>
   research-kit rebuild-indexes <vault>
   research-kit log-disclosure --vault <vault> --model <model> --task ingest-zotero \
     --scope wiki/literature/<citekey>.md --human-reviewer <researcher_id>
   ```
   *(Validating with `--write-queue` refreshes `wiki/review-queue.md`; digested citekeys are pruned from `wiki/inbox-queue.md` automatically on the next `research-kit sync-zotero` run once `wiki/literature/<citekey>.md` exists.)*
4. **`[Manual Human]` + `[Agent-Assisted]` Run `.agents/skills/feynman-probe/SKILL.md`:**
   - Write a 3–5 line explanation or derivation in your own words (or in sovereign `human-notes/`).
   - With the agent, challenge edge cases against `raw/papers/` and embed a runnable ```` ```python ```` or ```` ```sympy ```` verification block (or set `probe_script:` in YAML frontmatter) inside the `Concept`/`Method` card.
5. **`[Auto CLI]` + `[Manual Human]` Execute probe and certify `human-reviewed`:**
   ```bash
   research-kit probe <vault>/wiki/concepts/<card>.md --vault <vault>
   research-kit promote-trust <vault>/wiki/concepts/<card>.md --human <researcher_id>
   research-kit validate-vault <vault>
   ```
   `probe` stamps `probe_status: passed|failed` + `probe_ran_at` (downgrading `human-reviewed` on failure) and appends to `wiki/logs/YYYY-MM-<researcher_id>.md`. Only `promote-trust --human <id>` stamps `verified_by: human:<id>` and the canonical `verified_hash`.

---

## Workflow 3: Book Capsule Study (`books/<book-id>/`)

**Goal:** Study a technical textbook or monograph inside one self-contained capsule combining raw chapter splits, OKF explanations, companion GitHub code, Marimo/pytest labs, and local context databases.

1. **`[Auto CLI]` Initialize and split the Book Capsule:**
   ```bash
   research-kit init-book <vault> \
     --book-id bishop2006pattern \
     --title "Pattern Recognition and Machine Learning" \
     --citekey bishop2006pattern \
     --source ~/Downloads/bishop2006.pdf \
     --github https://github.com/example/prml-code \
     --clone --with-sqlite
   ```
   *(Alternative with Copier update tracking: run `research-kit scaffold book-lab <vault>/books/bishop2006pattern`, copy `source/book.pdf` or `.epub`, then run `research-kit split-book <vault>/books/bishop2006pattern [--ocr-backend pymupdf4llm|native-vlm]` and `research-kit sync-book-repo <vault>/books/bishop2006pattern --github <url>`.)*
2. **`[Agent-Assisted]` Study one chapter at a time via `.agents/skills/study-book/SKILL.md`:**
   - Read `book.yml` and `source/book-map.md` first, then load only the active `source/chapters_raw/chXX_*.md` file (`source/` is read-only to LLM agents).
   - Write `chapters/chXX-explanation.md` (`type: BookChapter`, `okf_version: "0.3"`, `trust_tier: machine-confirmed`, `sources: [<citekey>]`, `<= 1200` prose words) with inline `[@<citekey>]` citations.
   - Extend `code/` (Marimo `.py` labs, `pytest` checks against `companion-repo/`) and `data/` (SQLite/DuckDB/Parquet) freely.
3. **`[Auto CLI]` Validate and index the capsule:**
   ```bash
   research-kit validate-book <vault>/books/bishop2006pattern --vault <vault>
   research-kit rebuild-indexes <vault>
   research-kit index-vault <vault>
   ```
4. **`[Manual Human]` + `[Auto CLI]` Review and certify `BookChapter` cards:**
   ```bash
   research-kit promote-trust <vault>/books/bishop2006pattern/chapters/ch01-explanation.md --human <researcher_id>
   ```
5. **`[Gap]` Book Capsule limitations in `v0.3.0-phase4`:**
   - No automated Google Play Books `rclone` pull or annotation parser exists yet.
   - `search --mode graph` and `build-xref` currently scan `wiki/` only and do **not** scan `<books_dir>/*/chapters/`.

---

## Workflow 4: Lifelong Figure Creation, Linting & Cross-Plane Reuse

**Goal:** Produce colorblind-safe, publication-ready figures once from single-source design tokens and reuse them across papers, slide decks, and Obsidian.

1. **`[Agent-Assisted]` or `[Manual Human]` Author a reproducible figure script (`build-figure` skill):**
   - Load the compiled stylesheet via `from research_kit.design_tokens import get_mplstyle_path` (`"dfg-a4"` or `"chair-slide-16x9"`).
   - Use Crameri (`batlow`, `vik`, `roma`) or `viridis`/`cividis`/Okabe-Ito palettes—never `jet`/`rainbow` and never `text.usetex=True` for editable SVGs.
   - Export both vector (`.svg`/`.pdf`) and raster preview (`.png`, `>= 300` DPI for `dfg-a4`).
2. **`[Auto CLI]` Lint script and outputs deterministically:**
   ```bash
   research-kit lint-figure source.py --venue dfg-a4
   research-kit lint-figure figure.svg --venue dfg-a4
   research-kit lint-figure preview.png --venue dfg-a4
   ```
3. **`[Auto CLI]` Register into the Lifelong Figure Vault:**
   ```bash
   research-kit register-figure \
     --vault <vault> \
     --fig-id my-scaling-curve \
     --title "Scaling Curve Under Domain Decomposition" \
     --claim "Residual error decreases monotonically across refinement levels." \
     --origin authored \
     --venue dfg-a4 \
     --palette okabe-ito \
     --source source.py \
     --svg figure.svg \
     --png preview.png
   ```
   Creates `assets/figures/my-scaling-curve/{manifest.yml,source.py,figure.svg,preview.png}`, `wiki/figures/my-scaling-curve.md` (with `(fig-my-scaling-curve)=` MyST anchor), and refreshes `wiki/figures/index.md`.
4. **`[Auto CLI]` + `[Manual Human]` Discover, inspect, and reuse figures across Plane 1 & Plane 2:**
   ```bash
   research-kit search <vault> "my-scaling-curve" --mode exact
   research-kit search <vault> "domain decomposition" --mode bm25
   ```
   - Open `.obsidian/bases/figures.base` in Obsidian to browse all registered `FigureResource` cards visually alongside `zotero-6color-highlights.css` notes.
   - Reuse registered figures in Plane 2 papers (`![Caption](xref:plane1#fig-my-scaling-curve)`) or slide decks (`fig_id: my-scaling-curve` with `--vault <vault>`).

---

## Workflow 5: Plane 2 Paper, Presentation & Project Graduation

**Goal:** Scaffold an ephemeral Plane 2 workspace, run computational experiments, compile a DFG-styled Typst PDF manuscript, generate an Assertion-Evidence PowerPoint deck with PNG visual QA, and graduate durable results back into Plane 1.

1. **`[Auto CLI]` Scaffold a Plane 2 project and compute artifacts:**
   ```bash
   research-kit scaffold project ../2026-pilot-study \
     -d project_slug=2026-pilot-study \
     -d project_title="Pilot Computational Study" \
     -d author_name="Alice Researcher" \
     -d plane1_vault_path=../../my-research-vault/wiki

   cd ../2026-pilot-study
   pixi install
   pixi add --pypi --editable "research-kit @ /path/to/scientific-research-life"
   pixi run build-artifacts
   ```
   `build-artifacts` executes `python notebooks/analysis.py` -> generates `figures/scaling_curve.{svg,png}` and `build/results.json`. *(See [Initial Setup Guide](chair-onboarding.md#3-expose-research-kit-to-standalone-vaults--plane-2-projects-critical-dual-scope-step) if invoking via `--manifest-path` instead of `pixi add --pypi --editable`.)*
2. **`[Auto CLI]` Refresh Plane 1 MyST xref manifest and compile the manuscript PDF:**
   ```bash
   research-kit build-xref <vault>
   pixi run build-paper          # executes: research-kit compile-paper paper
   ```
   Resolves `xref:plane1#...` links/figures in `paper/main.md`, renders Typst via `pandoc` (or Python fallback) + `templates/typst/dfg-a4/template.typ`, and writes `paper/build/paper.pdf` (requires `typst >= 0.15` on `PATH`).
   - **`[Gap]`** `compile-paper` currently ignores `paper/references.bib` and `myst.yml`'s `bibliography:` field (no `--citeproc` or `#bibliography(...)` call is emitted), and running upstream `myst build --typst` directly fails on relative `references.plane1` and local `template:` paths in `paper/myst.yml`.
3. **`[Agent-Assisted]` Author `slides/deck.yml` via `.agents/skills/build-deck/SKILL.md`:**
   - Use allowed layouts (`title`, `section`, `assertion-figure`, `assertion-two-col`, `assertion-table`), keep every `assertion-*` headline to an 8–14 word (`<= 124` char) scientific claim, and keep bullets `<= 4` (`<= 12` words each).
   - Reference either registered Plane 1 `fig_id`s (with `--vault <vault>`) or relative local paths (e.g. `../figures/scaling_curve.png`).
4. **`[Auto CLI]` + `[Manual Human]` Build PPTX and inspect QA PNGs:**
   ```bash
   research-kit build-deck slides/deck.yml --vault <vault>
   # Or skip LibreOffice QA when soffice is absent:
   # pixi run build-slides -- --no-qa
   ```
   Writes `slides/build/deck.pptx` and (when `soffice` is installed) renders `slides/build/qa_slides/slide_*.png` at 150 DPI for visual inspection against text clipping or overlap.
5. **`[Manual Human]` + `[Auto CLI]` + `[Agent-Assisted]` Graduate finished Plane 2 results into Plane 1 (`graduate-project` skill):**
   ```bash
   git init && git add . && git commit -m "Freeze pilot study results"
   git tag v1.0
   research-kit graduate ../2026-pilot-study --vault <vault> --tag v1.0 [--doi 10.xxxx/...]
   research-kit render-disclosure --log <vault>/AI_DISCLOSURE_LOG.tsv --publisher dfg
   ```
   If the Plane 2 directory is its own Git repo (`(plane2_dir / ".git").exists()` and `rev-parse --show-toplevel` resolves to `plane2_dir`), verifies it is clean (unless `--allow-dirty`); if it is not a Git repo (or only sits inside an ancestor Git repo), skips the cleanliness check and graduates as `(untagged)` (or the `--tag` value if passed). It then stages provenance under `raw/papers/grad_<slug>_<sha>/`, registers `figures/*.{svg,png}` and `build/figures/*.{svg,png}`, writes `wiki/syntheses/<slug>.md`, rebuilds indexes/FTS5/xref, appends to `wiki/logs/YYYY-MM-<researcher_id>.md`, and logs to `AI_DISCLOSURE_LOG.tsv`. With `.agents/skills/graduate-project/SKILL.md`, distill extra reusable concepts/methods and run `validate-vault <vault> --write-queue`.
   *(Pass the named project directory path such as `../2026-pilot-study` rather than literal `.`, because `graduate` derives the synthesis slug and figure ID prefix from `plane2_dir.name` and `Path(".").name == ""` falls back to `project`.)*
   - **`[Gap]`** `graduate` does not automatically update `ProjectGoal` cards in `wiki/goals/` to `status: graduated` or populate `linked_concepts`/`linked_papers`.

---

## Workflow 6: Multi-Author Collaboration, Boundaries & Cross-Device Sync

**Goal:** Collaborate on a shared Plane 1 vault across lab members and devices (Windows 11, Linux/WSL2, ChromeOS AVF, Android) without merge conflicts, enforce zone boundaries, and run encrypted off-Git backups.

1. **`[Manual Human]` + `[Auto CLI]` Keep local overrides, human notes, & logs conflict-free:**
   - Store per-person/per-machine settings (`researcher_id`, `zotero_storage_dir`, `backup_remote`, `zotero_api_url`) in gitignored `research-os.local.yml`.
   - Edit `human-notes/` freely (sovereign to humans; agents never touch it).
   - Pipelines write monthly/researcher-sharded logs (`wiki/logs/YYYY-MM-<researcher_id>.md`) instead of a single shared `wiki/log.md`. After pulling teammates' commits, run:
     ```bash
     research-kit rebuild-indexes <vault>
     research-kit index-vault <vault>
     ```
2. **`[Auto CLI]` Verify Three-Zone boundaries & air-gap before cloud handoff:**
   ```bash
   research-kit check-boundaries <paths...> --actor agent --cloud --vault <vault>
   ```
   - **`[Gap]`** `confidential/` is protected by `.gitignore`, `.geminiignore`, and `check-boundaries`, and standalone vaults do not ship `.pre-commit-config.yaml`; additionally, there is no local-LLM CLI in `v0.3.0-phase4` to process `confidential/` documents automatically.
3. **`[Manual Human]` Sync plain-text vaults across Windows, Linux/WSL2, ChromeOS AVF, & Android:**
   - **Windows 11 / Linux / WSL2:** Sync plain-text Plane 1 vaults via Git (`GitHub`/`GitLab` or Obsidian Git). On WSL2, keep vaults on native `ext4` (`~/research/`), not `/mnt/c/`. Never store `.git/` or `zotero.sqlite` inside Google Drive Desktop mirror folders.
   - **ChromeOS AVF (`linux-aarch64`):** Run `bm25`/`exact`/`graph` search and `pymupdf4llm` without `[feature.vision]`; stage Zotero papers via `--from-json` only if converted to `research_kit`'s internal JSON bundle schema (`[Gap]`).
   - **Android:** Use **GitSync** or **Termux** + **Obsidian Mobile** for plain-text notes, and **Zotero Android** with **Stored Files + Zotero Cloud/WebDAV** (never ZotMoov on desktop).
4. **`[Auto CLI]` Run encrypted off-Git backup (`restic` + `rclone`):**
   ```bash
   research-kit backup <vault> \
     --zotero-sqlite ~/Zotero/zotero.sqlite \
     --remote restic:rclone:gdrive:research-os-backups
   ```
   Snapshots `zotero.sqlite` safely and archives `raw/papers/`, `confidential/`, and `<books_dir>/*/source/` encrypted via `restic` over `rclone` to Google Drive. *(Always keep the `restic:` prefix or `RESTIC_REPOSITORY` set so `backup` does not fall back to unencrypted `rclone copy`.)*

---

## Workflow 7: Periodic Zero-LLM Maintenance & Monthly Self-Evolution

**Goal:** Keep the vault healthy deterministically every week without spending LLM tokens, and promote recurring agent mistakes into deterministic code checks every month.

1. **`[Auto CLI]` Weekly zero-LLM maintenance (manual or scheduled via OS Task Scheduler / `systemd --user`):**
   ```bash
   research-kit maintain <vault>
   ```
   Runs `downgrade_if_hash_stale` across `wiki/` and `<books_dir>/`, rebuilds `wiki/index.md` + `wiki/figures/index.md`, updates `.cache/research_fts.sqlite`, regenerates `wiki/myst.xref.json`, writes `wiki/review-queue.md`, and runs `lint_vault_slop`. *(Note: `maintain` does **not** run `sync-zotero` or `backup`.)*
2. **`[Auto CLI]` + `[Agent-Assisted]` Resolve diagnostics and queue items (`wiki-maintain` skill):**
   ```bash
   research-kit validate-vault <vault> --write-queue --downgrade-stale
   ```
   - Inspect **CLI stdout** for `OKF-DEAD-WIKILINK` (broken wikilinks) and `SLOP-DUPLICATE-CONCEPT` (near-duplicate concepts).
   - Inspect **`wiki/review-queue.md`** for trust-downgraded cards, Red-highlight contradictions, pending verification, and expired `stale_after` dates.
   - Merge duplicate concepts into one canonical card and add `superseded_by: <canonical-stem>` on the retired card, then re-run `validate-vault --write-queue` and `index-vault`.
3. **`[Agent-Assisted]` + `[Manual Human]` Monthly guardrail audit (`correct-audit` skill):**
   - Review `git log -n 30 --oneline`, `<vault>/wiki/review-queue.md`, and `AI_DISCLOSURE_LOG.tsv`.
   - Promote any agent mistake occurring `>= 2` times into deterministic validators under `research_kit/validators/` + `tests/`, and prune obsolete prose rules so `AGENTS.md` stays strictly `< 150` lines.
4. **`[Auto CLI]` Weekly encrypted off-Git backup:**
   ```bash
   research-kit backup <vault> \
     --zotero-sqlite ~/Zotero/zotero.sqlite \
     --remote restic:rclone:gdrive:research-os-backups
   ```
