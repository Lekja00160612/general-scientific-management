"""Design tokens package and portable stylesheet path resolution."""

from __future__ import annotations

from pathlib import Path


def get_mplstyle_path(venue: str = "dfg-a4") -> Path:
    """Return absolute path to a compiled .mplstyle preset, compiling tokens if needed."""
    from research_kit.design_tokens.compile_tokens import (
        DEFAULT_COMPILED_DIR,
        DEFAULT_TOKENS_PATH,
        compile_tokens,
        load_tokens,
    )

    tokens = load_tokens(DEFAULT_TOKENS_PATH)
    venues = tokens.get("venues", {})
    if venue not in venues:
        raise ValueError(f"Unknown venue '{venue}'. Available: {sorted(venues)}")
    style_path = DEFAULT_COMPILED_DIR / f"paper-{venue}.mplstyle"
    if not style_path.exists():
        compile_tokens(DEFAULT_TOKENS_PATH, DEFAULT_COMPILED_DIR)
    return style_path
