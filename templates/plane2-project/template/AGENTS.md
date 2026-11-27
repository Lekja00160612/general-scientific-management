# AGENTS.md — Plane 2 Project Workspace

- Edit computation in `notebooks/analysis.py` (Marimo reactive `.py`) and `src/`.
- Run `pixi run build-artifacts` to generate `figures/*.svg` + `build/results.json`.
- Never place confidential files outside `confidential/` or pass them to cloud LLMs.
- Keep project-specific packages in `project-deps.toml` so `copier update` remains conflict-free.
