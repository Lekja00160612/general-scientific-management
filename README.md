# Scientific Research Life — Chair-Cloneable Wiki-LLM & Research OS

A cross-platform (Windows 11, Linux/WSL2, macOS, ChromeOS AVF, and Android companion workflows) two-plane computational research operating system built on plain-text, ISO-standardized formats, Zotero 10, Open Knowledge Format (OKF v0.3), Pixi, Marimo, MyST/Typst, and deterministic Python guardrails (`research-kit`).

## Core Architecture

- **Two-Plane Separation (`templates/`)**:
  - **Plane 1 (`templates/plane1-vault/` & `vault-starter/`):** Lifelong knowledge vault containing immutable Zotero captures (`raw/`), sovereign human thinking (`human-notes/`), agent-compiled OKF v0.3 cards (`wiki/`), self-contained Book Capsules (`books/<book-id>/`), the Lifelong Figure Vault (`assets/figures/`), and air-gapped local data (`confidential/`).
  - **Plane 2 (`templates/plane2-project/`):** Ephemeral paper, code, and presentation workspaces (`notebooks/analysis.py`, `paper/main.md`, `slides/deck.yml`, `src/`, `figures/`) that transclude Plane 1 knowledge and graduate durable insights back upward (`research-kit graduate`).
- **Bounded, Trust-Tiered Autonomy (No AI Slop)**: Deterministic CLI pipelines stage Zotero metadata, 6-color highlights, and PDF full text into read-only `raw/`. Agents compile strictly budgeted OKF v0.3 cards in `wiki/` and `books/*/chapters/`, while `human-notes/` remains read-only to LLMs. Only `research-kit promote-trust <file> --human <id>` grants `human-reviewed`; any subsequent edit downgrades `trust_tier` to `unverified`.
- **Daemon-Free Design (`v0.3.0-phase4`)**: Zero local-LLM background daemon is required. Retrieval uses SQLite FTS5 BM25, exact lookup, wikilink graph traversal, and optional in-process `fastembed` / `qmd` hybrid ranking.
- **Single-Source Styling (`tokens.yml`)**: Compiles DFG A4 (`dfg-a4`), Chair 16:9 Assertion-Evidence (`chair-slide-16x9`), Nature, and IEEE presets using Okabe-Ito colorblind-safe palettes and Crameri scientific colormaps.

## Documentation Hub

| Document | Purpose |
| :--- | :--- |
| [Complete Initial Setup Guide (`docs/chair-onboarding.md`)](docs/chair-onboarding.md) | Reproducible clean-machine setup across Windows, Linux/WSL2, ChromeOS AVF, Android, Zotero 10, Obsidian, Pixi, and coding-agent/MCP harnesses, with verified post-setup commands. |
| [Concrete Daily Usage Workflows (`docs/daily-workflows.md`)](docs/daily-workflows.md) | 7 end-to-end daily PhD & chair workflows distinguishing `[Auto CLI]`, `[Manual Human]`, `[Agent-Assisted]`, and `[Gap]` steps. |
| [Book Capsule Guide (`docs/book-capsule-guide.md`)](docs/book-capsule-guide.md) | Self-contained textbook/monograph capsules (`init-book`, `scaffold book-lab`, `split-book`, `sync-book-repo`, `validate-book`). |
| [Platform, Sync & Safe Backup Guide (`docs/platform-and-sync-guide.md`)](docs/platform-and-sync-guide.md) | OS specifics, Zotero Android mutual-exclusion rules, `--from-json` caveats, and encrypted `restic` + `rclone` backups. |
| [Critical Assessment `v0.3.0-phase4` (`docs/critical-assessment-v0.3.0-phase4.md`)](docs/critical-assessment-v0.3.0-phase4.md) | Evidence-grounded completeness audit, runtime observations, and architectural gaps. |
| [Historical Master Plan (`docs/architecture-assessment-and-master-plan.md`)](docs/architecture-assessment-and-master-plan.md) | Archived pre-Phase-3/4 snapshot (`2026-11-27`, superseded by `v0.3.0-phase4`). |

## Quick Repository Verification Commands

Bootstrap the repo environment once (`.\scripts\bootstrap-windows.ps1` on Windows or `./scripts/bootstrap-linux-or-avf.sh` on Linux/WSL2/macOS/ChromeOS AVF), then verify inside `scientific-research-life`:

```bash
pixi install
pixi run compile-tokens
pixi run format-check
pixi run lint
pixi run test
pixi run validate-vault
pixi run rebuild-indexes
pixi run index-vault
pixi run build-xref
pixi run doctor
pixi run maintain
pixi run research-kit --help
```
