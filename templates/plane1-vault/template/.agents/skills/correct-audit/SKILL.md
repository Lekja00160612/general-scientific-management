---
name: correct-audit
description: Perform monthly pstack-style audit over git reverts, review-queue notes, and disclosure logs to promote recurring agent mistakes into deterministic linters or tests.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit Grep
---

# Monthly Self-Evolving Guardrail Audit Skill

## Procedure
1. Review `git log -n 30 --oneline`, `<vault>/wiki/review-queue.md`, and `AI_DISCLOSURE_LOG.tsv`.
2. Identify any agent mistake class that occurred two or more times.
3. Promote the mistake class to the highest deterministic tier possible (architecture boundary -> strict mypy type -> `ruff` / custom validator in `research_kit/validators/` -> `pytest` regression test).
4. Verify the new check fails on a minimal reproduction of the historical mistake.
5. Delete any obsolete prose rule from `AGENTS.md` so `AGENTS.md` stays strictly under 150 lines.
