"""Reactive Marimo analysis notebook that also executes deterministically as a script."""

from __future__ import annotations

import marimo

app = marimo.App(width="medium")


@app.cell
def _() -> tuple[list[int], list[float]]:
    import json
    from pathlib import Path

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from research_kit.design_tokens import get_mplstyle_path

    root = Path(__file__).resolve().parent.parent
    fig_dir = root / "figures"
    build_dir = root / "build"
    fig_dir.mkdir(parents=True, exist_ok=True)
    build_dir.mkdir(parents=True, exist_ok=True)

    xs = [1, 2, 4, 8]
    ys = [1.0, 0.54, 0.29, 0.16]

    with plt.style.context(str(get_mplstyle_path("dfg-a4"))):
        fig, ax = plt.subplots()
        ax.plot(xs, ys, marker="o", label="Residual Error")
        ax.set_xlabel("Refinement Level")
        ax.set_ylabel("Normalized L2 Error")
        ax.legend()
        fig.savefig(fig_dir / "scaling_curve.svg")
        fig.savefig(fig_dir / "scaling_curve.png", dpi=300)
        plt.close(fig)

    (build_dir / "results.json").write_text(
        json.dumps({"levels": xs, "l2_error": ys}, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return xs, ys


if __name__ == "__main__":
    app.run()
