---
name: ingest-zotero
description: Stage curated Zotero 10 papers, 6-color highlights, and PDF full text into raw/ and compile bounded, citation-grounded OKF v0.3 wiki cards with edit-over-add discipline.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit Grep
---

# Ingest Zotero Pipeline Skill

## Purpose
Autonomously ingest human-curated Zotero papers into the OKF v0.3 knowledge wiki without creating AI slop or duplicating concepts. Follow `references/okf-schemas.md` for frontmatter schemas.

## Procedure
1. **Deterministic Staging (Zero LLM Tokens):**
   Run `pixi run research-kit sync-zotero --vault <vault>` (or `--from-json <bundle.json>` for offline Zotero/BBT JSON bundles; supports `--config <research-os.yml>` and `--no-extract-figures`; in standalone vaults invoke `research-kit` directly or pass `--manifest-path <repo>/pixi.toml`). Inspect `<vault>/wiki/inbox-queue.md` for newly staged `raw/papers/<citekey>/` folders.
2. **Search Existing Wiki & Active Goals First (Edit-Over-Add):**
   For each staged `<citekey>`, read `metadata.json`, `annotations.md`, and relevant excerpts of `fulltext.md`. Run `pixi run research-kit list-goals <vault>` and `pixi run research-kit search <vault> "<topic>" --mode bm25` to map the paper to active research questions and locate existing `wiki/concepts/` and `wiki/methods/` pages.
3. **Compile Budgeted Literature Card:**
   Write `<vault>/wiki/literature/<citekey>.md` (`type: LiteratureNote`, `trust_tier: machine-confirmed`, `sources: [<citekey>]`).
   - Respect effort symmetry (`<= 900` prose words, `<= 6` H2 sections).
   - Cite every claim inline with `[@<citekey>, p. X]`.
   - Surface **Red** contradictions under literal `## Red Contradictions` (or add tag `contradiction`) and **Orange** open questions explicitly.
4. **Update Existing Concepts / Figure Vault:**
   Update existing `wiki/concepts/` or `wiki/methods/` cards rather than adding duplicate pages. If editing a `human-reviewed` page, downgrade `trust_tier: unverified` and explain the delta. Register high-value extracted figures via `research-kit register-figure --vault <vault> --fig-id <id> --title "<title>" --claim "<claim>" --origin extracted [--citekey <ck>] [--png <preview.png>]`.
5. **Log, Validate, Disclose:**
   Append a concise entry to the sharded log `<vault>/wiki/logs/YYYY-MM-<researcher_id>.md`, then run:
   - `pixi run research-kit rebuild-indexes <vault>`
   - `pixi run research-kit validate-vault <vault> --write-queue`
   - `pixi run research-kit index-vault <vault>`
   - `pixi run research-kit log-disclosure --vault <vault> --model <model> --task ingest-zotero --scope wiki/literature/<citekey>.md`
