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
1. Confirm the Plane 2 project has a clean tagged Git commit SHA or DOI.
2. Extract only durable definitions, validated empirical summaries, and reusable methods into `<vault>/wiki/concepts/` or `wiki/syntheses/` citing the exact Git SHA / DOI.
3. Register finalized paper figures into `<vault>/assets/figures/` via `research-kit register-figure --vault <vault> --origin authored --git-repo <repo> --git-sha <sha> ...`.
4. Run `pixi run research-kit validate-vault <vault> --write-queue` and `pixi run research-kit index-vault <vault>`.
5. Append a graduation milestone entry to `<vault>/wiki/log.md`.
