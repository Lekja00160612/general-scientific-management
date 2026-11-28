---
name: wiki-maintain
description: Run periodic OKF v0.3 health checks, detect trust-downgraded or stale pages, surface Red-highlight contradictions, and merge duplicate concepts using superseded_by.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit Grep
---

# Wiki Maintenance Skill

## Procedure
1. Run `pixi run research-kit maintain <vault>` for deterministic zero-LLM maintenance (downgrades stale hashes, runs `rebuild-indexes`, `index-vault`, `build-xref`, and `validate-vault`), or run `pixi run research-kit validate-vault <vault> --write-queue --downgrade-stale`.
2. Inspect `validate-vault` CLI output for broken wikilinks (`OKF-DEAD-WIKILINK`) and duplicate concept warnings (`SLOP-DUPLICATE-CONCEPT`), and inspect `<vault>/wiki/review-queue.md` sections:
   - `Trust-Downgraded / Integrity Errors`
   - `Red-Highlight Contradictions & Skepticism`
   - `Pending Verification`
   - `Expired stale_after Knowledge`
   - `Auto-Confirmed Figure Resources`
3. Merge duplicate concepts by consolidating content into the canonical concept card and adding `superseded_by: <canonical-stem>` on the retired card.
4. Re-run `pixi run research-kit rebuild-indexes <vault>`, `pixi run research-kit validate-vault <vault> --write-queue`, and `pixi run research-kit index-vault <vault>` until 0 errors remain.
