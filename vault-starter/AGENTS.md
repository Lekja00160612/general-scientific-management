# AGENTS.md — Scientific Research OS Charter

This vault follows the **No AI Slop Manifesto**, **OKF v0.3**, and a strict **Two-Plane Architecture**.

## 1. Three-Zone & Book Capsule Ownership Boundaries (Hard Enforced)

1. **`raw/` & `books/*/source/` (Immutable Source Captures)**: Read-only to LLM agents. Deterministic pipelines (`sync-zotero`, `init-book`) write here and manage `wiki/inbox-queue.md`, `wiki/review-queue.md`, and `wiki/figures/`.
2. **`human-notes/` (Sovereign Human Thinking)**: Strictly read-only to LLM agents. Never modify, overwrite, or auto-merge human notes.
3. **`wiki/` & `books/*/chapters/` (Agent-Compiled OKF v0.3)**: Agents author OKF v0.3 cards (`literature/`, `concepts/`, `methods/`, `syntheses/`, `computations/`, `goals/`) and extensible book capsules (`books/<id>/{chapters,code,data}`). See `.agents/skills/ingest-zotero/references/okf-schemas.md`.
4. **`confidential/` (Air-Gapped Human-Only Folder)**: Never pass contents or paths to cloud LLM APIs or commit to Git (no local LLM server required).

## 2. OKF v0.3 Trust Tiers

- Allowed `trust_tier` values: `unverified`, `machine-confirmed`, `human-reviewed`.
- **Never forge `human-reviewed`.** Only `research-kit promote-trust <file> --human <id>` (in `wiki/` or `books/*/chapters/`) stamps `verified_by: human:<id>` and `verified_hash`.
- Any agent edit to a `human-reviewed` page MUST downgrade `trust_tier` to `unverified` and surface the change in `wiki/review-queue.md`.

## 3. No AI Slop Rules

- **Edit-Over-Add**: Search `wiki/` and `books/*/chapters/` first (`research-kit search . "<query>"`). Update existing pages instead of spawning duplicates; use `superseded_by:` when merging.
- **Effort Symmetry**: Respect conciseness budgets (`LiteratureNote <= 900` (`<= 6` H2), `Concept <= 1200`, `Method <= 1200`, `Synthesis <= 1500`, `BookChapter <= 1200`, `Computation <= 800`, `FigureResource <= 400` (`<= 5` H2), `ProjectGoal <= 1000` prose words).
- **Citation Grounding**: Every `LiteratureNote` and `Synthesis` must declare `sources: [...]` and cite Zotero keys inline (`[@citekey]`).

## 4. Verification Commands

- Resolve plot styles via `research_kit.design_tokens.get_mplstyle_path("dfg-a4")`.
- Run after edits: `research-kit validate-vault .`, `research-kit index-vault .`, `research-kit build-xref .`.
