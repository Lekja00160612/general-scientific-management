"""Tests for static script, SVG, and PNG figure linting."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from research_kit.design_tokens.compile_tokens import compile_tokens
from research_kit.validators.lint_figures import lint_plot_script, lint_png_file, lint_svg_file


def test_dfg_styled_plot_passes_script_svg_and_png_checks(tmp_path: Path) -> None:
    compile_tokens(output_dir=tmp_path / "compiled")
    style_path = tmp_path / "compiled" / "paper-dfg-a4.mplstyle"
    svg_path = tmp_path / "good.svg"
    png_path = tmp_path / "good.png"

    script_path = tmp_path / "make_plot.py"
    script_path.write_text(
        "\n".join(
            [
                "import matplotlib.pyplot as plt",
                f"plt.style.use({str(style_path)!r})",
                "fig, ax = plt.subplots()",
                "ax.plot([0, 1, 2], [0, 1, 4], label='Model')",
                "ax.set_xlabel('Time (s)')",
                "ax.set_ylabel('Error')",
                f"fig.savefig({str(svg_path)!r})",
                f"fig.savefig({str(png_path)!r}, dpi=300)",
            ]
        ),
        encoding="utf-8",
    )

    assert lint_plot_script(script_path, venue="dfg-a4").passed

    with plt.style.context(str(style_path)):
        fig, ax = plt.subplots()
        ax.plot([0, 1, 2], [0, 1, 4], label="Model")
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Error")
        fig.savefig(svg_path)
        fig.savefig(png_path, dpi=300)
        plt.close(fig)

    assert lint_svg_file(svg_path, venue="dfg-a4").passed
    assert lint_png_file(png_path, venue="dfg-a4").passed


def test_lint_figures_rejects_jet_usetex_and_oversized_svg(tmp_path: Path) -> None:
    bad_script = tmp_path / "bad_plot.py"
    bad_script.write_text(
        "\n".join(
            [
                "import matplotlib.pyplot as plt",
                "plt.rcParams['text.usetex'] = True",
                "plt.imshow([[1, 2], [3, 4]], cmap='jet')",
                "plt.savefig('out.svg')",
            ]
        ),
        encoding="utf-8",
    )
    rep = lint_plot_script(bad_script, venue="dfg-a4")
    codes = {d.code for d in rep.diagnostics}
    assert "FIG-FORBIDDEN-CMAP" in codes
    assert "FIG-USETEX-SVG" in codes
    assert "FIG-UNSTYLED-PLOT" in codes

    bad_svg = tmp_path / "bad.svg"
    bad_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="100mm">'
        '<text style="font-size:4pt">Tiny</text></svg>',
        encoding="utf-8",
    )
    svg_rep = lint_svg_file(bad_svg, venue="dfg-a4")
    svg_codes = {d.code for d in svg_rep.diagnostics}
    assert "FIG-WIDTH-EXCEEDED" in svg_codes
    assert "FIG-FONT-TOO-SMALL" in svg_codes
