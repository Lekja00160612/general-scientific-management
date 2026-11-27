"""Tests for Lifelong Figure & Visualization Vault registration and indexing."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from research_kit.design_tokens.compile_tokens import compile_tokens
from research_kit.pipelines.figure_catalog import register_figure
from research_kit.validators.lint_slop import lint_vault_slop
from research_kit.validators.validate_okf import validate_vault_okf


def test_register_authored_and_extracted_figures(tmp_path: Path) -> None:
    compile_tokens(output_dir=tmp_path / "compiled")
    style = tmp_path / "compiled" / "paper-dfg-a4.mplstyle"
    vault = tmp_path / "vault"
    (vault / "wiki").mkdir(parents=True)
    (vault / "wiki" / "index.md").write_text(
        "---\ntype: BundleIndex\nokf_version: '0.3'\ntitle: V\ndescription: D\n"
        "license: Apache-2.0\ntrust_tier: machine-confirmed\n---\n\n# Root\n",
        encoding="utf-8",
    )

    script = tmp_path / "plot_convergence.py"
    script.write_text(
        f"import matplotlib.pyplot as plt\nplt.style.use({str(style)!r})\n",
        encoding="utf-8",
    )
    svg = tmp_path / "conv.svg"
    png = tmp_path / "conv.png"
    with plt.style.context(str(style)):
        fig, ax = plt.subplots()
        ax.plot([1, 2, 3], [1.0, 0.5, 0.25])
        ax.set_xlabel("Iteration")
        ax.set_ylabel("Residual")
        fig.savefig(svg)
        fig.savefig(png, dpi=300)
        plt.close(fig)

    card1 = register_figure(
        vault,
        fig_id="dfg-convergence-2026",
        title="Solver Convergence Curve",
        claim="Second-order convergence holds across refined meshes.",
        origin="authored",
        venue_preset="dfg-a4",
        source_file=script,
        svg_file=svg,
        png_file=png,
        variables=["iteration", "residual"],
    )
    assert card1.exists()
    card_text = card1.read_text(encoding="utf-8")
    assert "(fig-dfg-convergence-2026)=" in card_text
    assert (vault / "assets" / "figures" / "dfg-convergence-2026" / "manifest.yml").exists()

    # Extracted figure from paper
    card2 = register_figure(
        vault,
        fig_id="smith2026-fig2",
        title="Smith 2026 Architecture",
        claim="Two-plane isolation reduces context bloat.",
        origin="extracted",
        venue_preset="dfg-a4",
        png_file=png,
        source_citekey="smith2026",
    )
    assert card2.exists()
    assert (vault / ".obsidian" / "bases" / "figures.base").exists()
    index_text = (vault / "wiki" / "figures" / "index.md").read_text(encoding="utf-8")
    assert "[[dfg-convergence-2026]]" in index_text
    assert "[[smith2026-fig2]]" in index_text

    assert validate_vault_okf(vault).passed
    assert lint_vault_slop(vault).passed
