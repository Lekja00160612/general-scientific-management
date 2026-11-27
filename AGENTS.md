# AGENTS.md — Scientific Research OS Charter

This repository and its scaffolded vaults follow the **No AI Slop Manifesto**, **OKF v0.3**, and a strict **Two-Plane Architecture**.

## 1. Three-Zone Ownership Boundary (Hard Enforced)

1. **`raw/` (Immutable Source Captures)**: Read-only to LLM agents. Deterministic pipelines (`research-kit sync-zotero`) write here and manage `wiki/inbox-queue.md`, `wiki/review-queue.md`, and `wiki/figures/{index.md,<fig-id>.md}`.
2. **`human-notes/` (Sovereign Human Thinking)**: Strictly read-only to LLM agents. Never modify, overwrite, or auto-merge human notes.
3. **`wiki/` (Agent-Compiled OKF v0.3)**: Agents author/update OKF v0.3 cards (`literature/`, `concepts/`, `methods/`, `syntheses/`, `computations/`, `books/`), `index.md`, and append-only `log.md`. See `.agents/skills/ingest-zotero/references/okf-schemas.md`.
4. **`confidential/` (Air-Gapped Folder)**: Never pass contents or paths to cloud LLM APIs. Route strictly to local inference (`laptop-4gb` / `workstation-16gb` / `remote-chair-gpu`).

## 2. OKF v0.3 Trust Tiers

- Allowed `trust_tier` values: `unverified`, `machine-confirmed`, `human-reviewed`.
- **Never forge `human-reviewed`.** Only `research-kit promote-trust <file> --human <id>` stamps `verified_by: human:<id>` and `verified_hash`.
- Any agent edit to a `human-reviewed` page MUST downgrade `trust_tier` to `unverified` and surface the change in `wiki/review-queue.md`.

## 3. No AI Slop Rules (Checked by `lint-slop`)

- **Edit-Over-Add**: Search `wiki/` first. Update existing concept/method pages instead of spawning near-duplicate pages; use `superseded_by:` when merging.
- **Effort Symmetry**: Respect conciseness budgets (`LiteratureNote <= 900`, `Concept/Method <= 1200`, `FigureResource <= 400` prose words). No bullet-only walls or AI filler clichés.
- **Citation Grounding**: Every `LiteratureNote` and `Synthesis` must declare `sources: [...]` and cite Zotero keys inline (`[@citekey]`).

## 4. Four-Route Retrieval Discipline

1. Known citekeys / `fig_id`s: `research-kit search <vault> "<query>" --mode exact` or `wiki/index.md`.
2. Structural dependencies: `research-kit search <vault> "<stem>" --mode graph`.
3. Conceptual recall: `research-kit search <vault> "<query>" --mode bm25` first, escalating to `--mode hybrid` (`qmd` when available).
4. Always fall back once to pure BM25 if hybrid results look weak.

## 5. Visualization & Verification Commands

- Resolve styles via `research_kit.design_tokens.get_mplstyle_path("dfg-a4")` (or `"chair-slide-16x9"`); never use `jet`/`rainbow` or `text.usetex=True` for editable SVGs.
- Run before finishing any edit: `pixi run compile-tokens`, `pixi run format-check`, `pixi run lint`, `pixi run test`, `pixi run validate-vault`.
