"""Deterministic compiler from tokens.yml into Matplotlib, MyST, Slide, and Veusz outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from research_kit.frontmatter import write_utf8_lf

MM_PER_INCH = 25.4
DEFAULT_TOKENS_PATH = Path(__file__).resolve().parent / "tokens.yml"
DEFAULT_COMPILED_DIR = Path(__file__).resolve().parent / "compiled"


def load_tokens(tokens_path: Path = DEFAULT_TOKENS_PATH) -> dict[str, Any]:
    """Load canonical tokens.yml."""
    loaded = yaml.safe_load(tokens_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected mapping in {tokens_path}")
    return {str(k): v for k, v in loaded.items()}


def _render_mplstyle(
    venue_name: str,
    venue: dict[str, Any],
    palette_hex: list[str],
    fonts: dict[str, list[str]],
) -> str:
    width_in = float(venue["full_width_mm"]) / MM_PER_INCH
    height_in = min(width_in * 0.62, float(venue["max_height_mm"]) / MM_PER_INCH)
    body_pt = float(venue["body_pt"])
    min_pt = float(venue["min_pt"])
    label_pt = float(venue["label_pt"])
    line_pt = float(venue["line_width_pt"])
    dpi = int(venue["min_dpi"])
    font_key = str(venue.get("font_family", "sans"))
    font_list = ", ".join(fonts.get(font_key, ["Arial", "Helvetica", "DejaVu Sans"]))
    cycle_expr = ", ".join(f"'{c.lstrip('#')}'" for c in palette_hex)

    return "\n".join(
        [
            f"# Auto-compiled from tokens.yml for venue: {venue_name}",
            f"# {venue.get('description', '')}",
            "",
            f"figure.figsize: {width_in:.3f}, {height_in:.3f}",
            f"figure.dpi: {dpi}",
            f"savefig.dpi: {dpi}",
            "savefig.bbox: tight",
            "savefig.pad_inches: 0.03",
            "",
            "# Co-editable vector text guarantees (never outline text to paths)",
            "svg.fonttype: none",
            "svg.hashsalt: 42",
            "pdf.fonttype: 42",
            "ps.fonttype: 42",
            "text.usetex: False",
            "",
            "# Typography (Office-safe stack)",
            "font.family: sans-serif",
            f"font.sans-serif: {font_list}",
            f"font.size: {body_pt}",
            f"axes.titlesize: {label_pt}",
            f"axes.labelsize: {body_pt}",
            f"xtick.labelsize: {min_pt}",
            f"ytick.labelsize: {min_pt}",
            f"legend.fontsize: {min_pt}",
            "",
            "# Colorblind-safe Okabe-Ito priority cycle",
            f"axes.prop_cycle: cycler('color', [{cycle_expr}])",
            f"lines.linewidth: {line_pt}",
            "lines.markersize: 5.0",
            "",
            "# Clean scientific axes",
            "axes.spines.top: False",
            "axes.spines.right: False",
            "axes.linewidth: 0.8",
            "axes.grid: True",
            "grid.alpha: 0.25",
            "grid.linestyle: --",
            "legend.frameon: False",
            "",
        ]
    )


def _render_veusz_vst(palette_hex: list[str], fonts: dict[str, list[str]]) -> str:
    primary_font = fonts.get("sans", ["Arial"])[0]
    lines = [
        "# Auto-compiled Veusz stylesheet from tokens.yml",
        f"Set('colorTheme', {palette_hex!r})",
        f"Set('StyleSheet/Font/font', {primary_font!r})",
        "Set('StyleSheet/Font/size', '10pt')",
        "Set('StyleSheet/xy/PlotLine/width', '1.25pt')",
        "Set('StyleSheet/axis/Line/width', '0.8pt')",
        "Set('StyleSheet/axis/MajorTicks/width', '0.8pt')",
    ]
    return "\n".join(lines) + "\n"


def compile_tokens(
    tokens_path: Path = DEFAULT_TOKENS_PATH,
    output_dir: Path = DEFAULT_COMPILED_DIR,
) -> list[Path]:
    """Compile tokens.yml into deterministic stylesheets and theme manifests."""
    data = load_tokens(tokens_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    palettes = data["palettes"]
    palette_hex: list[str] = [str(c) for c in palettes["okabe_ito_priority"]]
    fonts: dict[str, list[str]] = {
        str(k): [str(item) for item in v] for k, v in data["fonts"].items()
    }
    venues: dict[str, dict[str, Any]] = {
        str(k): {str(ik): iv for ik, iv in v.items()} for k, v in data["venues"].items()
    }

    written: list[Path] = []
    for venue_name, venue_spec in venues.items():
        mpl_path = output_dir / f"paper-{venue_name}.mplstyle"
        write_utf8_lf(mpl_path, _render_mplstyle(venue_name, venue_spec, palette_hex, fonts))
        written.append(mpl_path)

    myst_tokens = {
        "name": data["name"],
        "palette": {
            "categorical": palette_hex,
            "semantic": palettes["semantic"],
        },
        "typography": fonts,
        "default_venue": "dfg-a4",
        "venues": venues,
    }
    myst_path = output_dir / "myst-theme-tokens.yml"
    write_utf8_lf(myst_path, yaml.safe_dump(myst_tokens, sort_keys=False))
    written.append(myst_path)

    slide_spec = venues["chair-slide-16x9"]
    deck_theme = {
        "aspect_ratio": "16x9",
        "width_in": 13.333,
        "height_in": 7.5,
        "headline_font": fonts["presentation"][0],
        "headline_pt": 24,
        "headline_max_words": 14,
        "body_font": fonts["presentation"][0],
        "body_pt": int(slide_spec["body_pt"]),
        "colors": palettes["semantic"],
        "categorical": palette_hex,
    }
    deck_path = output_dir / "deck-theme.json"
    write_utf8_lf(deck_path, json.dumps(deck_theme, indent=2) + "\n")
    written.append(deck_path)

    veusz_path = output_dir / "veusz-default.vst"
    write_utf8_lf(veusz_path, _render_veusz_vst(palette_hex, fonts))
    written.append(veusz_path)

    return written


def main() -> None:
    paths = compile_tokens()
    for p in paths:
        print(f"Compiled: {p.as_posix()}")


if __name__ == "__main__":
    main()
