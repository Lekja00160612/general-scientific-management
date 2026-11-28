# OKF v0.3 Canonical Frontmatter Schemas

Every card under `wiki/` or `<books_dir>/*/chapters/` (default `books/<book-id>/chapters/`) MUST start with valid YAML 1.2 frontmatter (`---`) declaring `type`, `okf_version: "0.3"`, `title`, and `trust_tier` (`unverified` | `machine-confirmed` | `human-reviewed`).

Optional trust-verification fields stamped by `research-kit promote-trust` or `downgrade_if_hash_stale`:
- `verified_by: "human:<id>"` (required when `trust_tier: human-reviewed`)
- `verified_date: "YYYY-MM-DD"`
- `verified_hash: "<sha256>"` (canonical normalized body hash)
- `stale_reason: "..."` (set on automatic downgrade when edited or probe fails)

## `BundleIndex` (`wiki/index.md`, `wiki/figures/index.md`, `books/<book-id>/chapters/index.md`)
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
probe_script: ""    # optional: vault-relative script verified by `research-kit probe`
probe_status: ""    # optional: passed | failed (stamped by `research-kit probe`)
probe_ran_at: ""    # optional: UTC ISO timestamp stamped by `research-kit probe`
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
tags: ["goal", "venue/<target_venue>"]
---
```

## `Synthesis` (`wiki/syntheses/<slug>.md`, max 1500 prose words)
```yaml
---
type: Synthesis
okf_version: "0.3"
title: "Graduation Synthesis: <project>"
trust_tier: machine-confirmed
sources: ["<citekey>"]
git_repo: "<remote-or-dir>"   # optional: emitted by `research-kit graduate`
git_sha: "<short-sha>"        # optional: emitted by `research-kit graduate`
doi: ""                       # optional: publication/release DOI
tags: ["graduation", "project/<slug>"]
---
```
- Requires non-empty `sources: [...]` and inline `[@citekey]` citations.

## `BookChapter` (`books/<book-id>/chapters/chXX-explanation.md`, max 1200 prose words)
```yaml
---
type: BookChapter
okf_version: "0.3"
title: "Chapter XX: Title"
trust_tier: machine-confirmed
sources: ["<citekey>"]
tags: ["book", "<book-id>"]
stale_after: "2027-11-27"
---
```
- Book Capsules live under `<books_dir>/<book-id>/` (default `books/<book-id>/`) with `book.yml` (`book_id`, `title`, `citekey`, `github_url`, `pinned_commit`) and `chapters/index.md` (`BundleIndex`).
- Cite chapters/sections inline (`[@<citekey>, ch. X]`). Legacy `wiki/books/` cards are checked against `raw/books/<citekey>/` only when `raw/books/` exists.

## `Computation` (`wiki/computations/<slug>.md`, max 800 prose words)
```yaml
---
type: Computation
okf_version: "0.3"
title: "Computation / Invariant Check Title"
trust_tier: machine-confirmed
sources: ["<citekey>"]
tags: ["computation"]
probe_script: ""    # optional: relative script, or embed a ```python / ```sympy block
probe_status: ""    # optional: passed | failed (stamped by `research-kit probe`)
probe_ran_at: ""    # optional: UTC ISO timestamp
---
```
- Verified deterministically via `research-kit probe <card.md> --vault <vault>`.

## `FigureResource` (`wiki/figures/<fig-id>.md`, max 400 prose words, max 5 H2)
```yaml
---
type: FigureResource
okf_version: "0.3"
title: "Figure Title"
fig_id: "<fig-id>"
origin: authored              # authored | extracted
trust_tier: machine-confirmed
venue_preset: dfg-a4
palette: okabe-ito
sources: ["<citekey>"]        # empty list [] for authored without citekey
variables: []
tags: ["figure", "origin/authored", "venue/dfg-a4"]
reusable_script: "assets/figures/<fig-id>/source.py"
vector_asset: "assets/figures/<fig-id>/figure.svg"
preview_asset: "assets/figures/<fig-id>/preview.png"
used_in: []
---
```
- Managed automatically by `research-kit register-figure`; includes `(fig-<fig-id>)=` MyST target (and optional `stale_reason` when re-registered after verification).
