---
name: build-deck
description: Lint declarative Assertion-Evidence deck.yml specs, generate editable chair-slide-16x9 PowerPoint (.pptx) decks from Figure Vault assets, and run LibreOffice + PyMuPDF PNG visual QA.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit
---

# Build Assertion-Evidence Slide Deck Skill

## Procedure
1. Author `slides/deck.yml` using `layout` in `title | section | assertion-figure | assertion-two-col | assertion-table`.
2. Keep every `assertion-*` `headline` to an 8–14 word sentence-case scientific claim (never noun-only titles or bullet walls).
3. Reference registered Lifelong Figure Vault assets by `fig_id` (`evidence: { fig_id: <id> }`) with `--vault <vault>`, or relative local figure paths (e.g. `../figures/scaling_curve.png`) in standalone Plane 2 decks.
4. Build and run visual QA (pass `--no-qa` if `soffice` is unavailable):
   `pixi run research-kit build-deck slides/deck.yml --vault <vault>`
5. Inspect `slides/build/qa_slides/slide_*.png` (`<deck_yaml_dir>/build/qa_slides/`) for text clipping or overlap before presenting.
