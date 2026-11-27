"""Tests for single-source design tokens compilation."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from research_kit.design_tokens.compile_tokens import compile_tokens


def test_compile_tokens_outputs_all_presets(tmp_path: Path) -> None:
    written = compile_tokens(output_dir=tmp_path)
    names = {p.name for p in written}
    assert {
        "paper-dfg-a4.mplstyle",
        "paper-chair-slide-16x9.mplstyle",
        "paper-nature.mplstyle",
        "paper-ieee.mplstyle",
        "myst-theme-tokens.yml",
        "deck-theme.json",
        "veusz-default.vst",
    }.issubset(names)

    for venue in ("dfg-a4", "chair-slide-16x9", "nature", "ieee"):
        style_text = (tmp_path / f"paper-{venue}.mplstyle").read_text(encoding="utf-8")
        assert "svg.fonttype: none" in style_text
        assert "pdf.fonttype: 42" in style_text
        assert "text.usetex: False" in style_text
        assert "0072B2" in style_text

    myst_data = yaml.safe_load((tmp_path / "myst-theme-tokens.yml").read_text(encoding="utf-8"))
    assert myst_data["default_venue"] == "dfg-a4"
    assert myst_data["palette"]["categorical"][0] == "#0072B2"

    deck_data = json.loads((tmp_path / "deck-theme.json").read_text(encoding="utf-8"))
    assert deck_data["aspect_ratio"] == "16x9"
    assert deck_data["headline_max_words"] == 14
