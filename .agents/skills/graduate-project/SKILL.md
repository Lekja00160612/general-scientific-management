---
name: graduate-project
description: Distill completed Plane 2 paper insights, empirical tables, and validated figures upward into Plane 1 OKF v0.3 wiki/ and assets/figures/ citing tagged Git SHA or DOI.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit Grep
---

# Project Graduation Protocol Skill

## Procedure
1. Confirm the Plane 2 project has a clean tagged Git commit (`git tag <tag>`) or DOI (or pass `--allow-dirty` during drafts).
2. Run deterministic graduation: `pixi run research-kit graduate <plane2-dir> --vault <vault> [--tag <tag>] [--doi <doi>] [--allow-dirty]` (stages provenance in `raw/papers/grad_<slug>_<sha>/`, registers `figures/` and `build/figures/`, emits `wiki/syntheses/<slug>.md`, rebuilds indexes/FTS5/xref, logs to `AI_DISCLOSURE_LOG.tsv`, and appends to `wiki/logs/YYYY-MM-<researcher_id>.md`).
3. Distill any additional reusable definitions or methods into `<vault>/wiki/concepts/` or `wiki/methods/` citing the exact Git SHA / DOI, and register extra figures via `research-kit register-figure --vault <vault> --fig-id <id> --title "<title>" --claim "<claim>" --origin authored --git-repo <repo> --git-sha <sha> [--source <script.py>] [--svg <figure.svg>] [--png <preview.png>]`.
4. Run `pixi run research-kit validate-vault <vault> --write-queue` and `pixi run research-kit index-vault <vault>`.
5. Append any manual graduation notes to `<vault>/wiki/logs/YYYY-MM-<researcher_id>.md`.
