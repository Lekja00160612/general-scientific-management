---
name: feynman-probe
description: Run an interactive Socratic and Python/SymPy verification loop with the human researcher before promoting an OKF v0.3 concept or method to human-reviewed.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit
---

# Feynman Probe & Human Promotion Skill

## Procedure
1. Ask the human researcher to write a 3–5 line explanation, derivation sketch, or experimental boundary in their own words (or inside `human-notes/`).
2. Probe hidden assumptions, edge cases, and preconditions against the cited Zotero sources.
3. Verify any mathematical identity or numerical scaling deterministically by embedding a runnable `python` or `sympy` fenced block in the OKF card (or setting `probe_script: <rel-path>` in YAML frontmatter) and running:
   `pixi run research-kit probe <path-to-card.md> [--vault <vault>]`
   (stamps `probe_status: passed|failed` and `probe_ran_at`, auto-downgrades `human-reviewed` to `unverified` on failure, and logs to `wiki/logs/YYYY-MM-<researcher_id>.md`).
4. Once the probe passes and the human approves the updated OKF card, run:
   `pixi run research-kit promote-trust <path-to-card.md> --human <researcher_id>`
5. Confirm `pixi run research-kit validate-vault <vault>` passes with 0 errors.
