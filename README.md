# Scientific Research Life — Chair-Cloneable Wiki-LLM & Research OS

A cross-platform (Windows, WSL2, Linux, macOS) two-plane computational research operating system built on plain-text, ISO-standardized formats, Zotero 10, Open Knowledge Format (OKF v0.3), Pixi, Marimo, and MyST.

## Core Architecture

- **Bounded, Trust-Tiered Autonomy (No AI Slop)**: Deterministic pipelines stage Zotero metadata, 6-color highlights, and PDF full text into read-only `raw/`. Agents compile strictly budgeted OKF v0.3 cards in `wiki/`, while `human-notes/` remains sovereign. Only `human:<id>` can grant `human-reviewed`; any agent edit downgrades trust until re-verified.
- **Lifelong Figure & Visualization Vault**: Editable scripts/vectors (`.py`, `.vsz`, `.svg`, `.pdf`) and previews (`.png`) live in `assets/figures/` with OKF cards in `wiki/figures/` and MyST `(fig-<id>)=` cross-reference anchors.
- **Single-Source Styling (`tokens.yml`)**: Compiles DFG A4 (`dfg-a4`), Chair 16:9 Assertion-Evidence (`chair-slide-16x9`), Nature, and IEEE presets using Okabe-Ito colorblind-safe palettes and Crameri scientific colormaps.

## Quick Commands

```bash
pixi install
pixi run compile-tokens
pixi run lint
pixi run test
pixi run validate-vault
pixi run index-vault
```
