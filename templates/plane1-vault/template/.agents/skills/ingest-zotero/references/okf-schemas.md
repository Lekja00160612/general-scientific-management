# OKF v0.3 Canonical Frontmatter Schemas

Every card under `wiki/` MUST start with valid YAML 1.2 frontmatter (`---`) declaring `type`, `okf_version: "0.3"`, `title`, and `trust_tier` (`unverified` | `machine-confirmed` | `human-reviewed`).

## `BundleIndex` (`wiki/index.md`, `wiki/figures/index.md`)
```yaml
---
type: BundleIndex
okf_version: "0.3"
title: "Vault Title"
description: "Short bundle description."
license: "Apache-2.0"
trust_tier: machine-confirmed
---
```

## `LiteratureNote` (`wiki/literature/<citekey>.md`, max 900 prose words, max 6 H2)
```yaml
---
type: LiteratureNote
okf_version: "0.3"
title: "Paper Title"
trust_tier: machine-confirmed
sources: ["<citekey>"]
tags: ["topic"]
stale_after: "2027-11-27"
---
```
- Cite inline (`[@<citekey>, p. X]`).
- Surface Zotero Red highlights under `## Red Contradictions` (write `- _None_` when absent).

## `Concept` / `Method` (`wiki/concepts/<slug>.md`, `wiki/methods/<slug>.md`, max 1200 prose words)
```yaml
---
type: Concept
okf_version: "0.3"
title: "Canonical Concept Name"
trust_tier: machine-confirmed
sources: ["<citekey>"]
tags: ["concept"]
stale_after: "2027-11-27"
superseded_by: ""   # optional: target slug when merged/retired
---
```

## `ProjectGoal` (`wiki/goals/<slug>.md`, max 1000 prose words)
```yaml
---
type: ProjectGoal
okf_version: "0.3"
title: "Research Goal Title"
goal_id: "<slug>"
status: active      # active | paused | graduated
trust_tier: machine-confirmed
plane2_repo: ""
target_venue: dfg-a4
key_questions:
  - "Falsifiable research question"
linked_concepts: []
linked_papers: []
---
```

## `Synthesis` (`wiki/syntheses/<slug>.md`, max 1500 prose words)
Requires non-empty `sources: [...]` and inline `[@citekey]` citations.

## `BookChapter` (`wiki/books/<citekey>-chXX.md`, max 1200 prose words)
Requires `sources: ["<citekey>"]` pointing to `raw/books/<citekey>/`.

## `Computation` (`wiki/computations/<slug>.md`, max 800 prose words)
Links to deterministic Python/Marimo script and verified invariants.

## `FigureResource` (`wiki/figures/<fig-id>.md`, max 400 prose words)
Managed automatically by `research-kit register-figure`; includes `(fig-<fig-id>)=` MyST target.
