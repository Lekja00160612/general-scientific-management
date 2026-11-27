"""Numerical invariant checks for companion book exercises."""

from __future__ import annotations

import sympy as sp


def test_symbolic_identity() -> None:
    x = sp.Symbol("x")
    assert sp.simplify(sp.sin(x) ** 2 + sp.cos(x) ** 2 - 1) == 0
