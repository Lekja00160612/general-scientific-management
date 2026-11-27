"""Reactive Marimo exercise stub for companion book computations."""

from __future__ import annotations

import marimo

app = marimo.App(width="medium")


@app.cell
def _() -> int:
    def check_conservation(x: float) -> float:
        return x * x + (1.0 - x * x)

    assert abs(check_conservation(0.42) - 1.0) < 1e-12
    return 1


if __name__ == "__main__":
    app.run()
