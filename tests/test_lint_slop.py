"""Tests for No-AI-Slop deterministic lint_slop checks."""

from __future__ import annotations

from pathlib import Path

from research_kit.frontmatter import dump_frontmatter
from research_kit.validators.lint_slop import lint_vault_slop


def test_slop_catches_bloat_missing_citations_cliches_and_duplicates(tmp_path: Path) -> None:
    lit_dir = tmp_path / "wiki" / "literature"
    concepts_dir = tmp_path / "wiki" / "concepts"
    lit_dir.mkdir(parents=True)
    concepts_dir.mkdir(parents=True)

    # Bloated, uncited literature note with AI clichés and emoji heading
    bloated_words = " ".join(["word"] * 950)
    (lit_dir / "bad2026.md").write_text(
        dump_frontmatter(
            {
                "type": "LiteratureNote",
                "okf_version": "0.3",
                "title": "Bad Paper",
                "trust_tier": "unverified",
            },
            f"# ✨ Bad Paper\n\nLet us delve into a rich tapestry.\n\n{bloated_words}\n",
        ),
        encoding="utf-8",
    )

    # Duplicate concept pair
    (concepts_dir / "kalman-filter.md").write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Kalman Filter Estimation",
                "trust_tier": "machine-confirmed",
            },
            "# Kalman Filter\n\nLinear quadratic state estimation [@kalman1960].\n",
        ),
        encoding="utf-8",
    )
    (concepts_dir / "kalman-filter-state-estimation.md").write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Kalman Filter Estimation",
                "trust_tier": "unverified",
            },
            "# Kalman Filter State Estimation\n\nDuplicate concept [@kalman1960].\n",
        ),
        encoding="utf-8",
    )

    rep = lint_vault_slop(tmp_path)
    codes = {d.code for d in rep.diagnostics}
    assert "SLOP-WORD-BUDGET" in codes
    assert "SLOP-NO-SOURCES" in codes
    assert "SLOP-UNCITED-CLAIMS" in codes
    assert "SLOP-CLICHE" in codes
    assert "SLOP-EMOJI-HEADING" in codes
    assert "SLOP-DUPLICATE-CONCEPT" in codes


def test_clean_okf_card_passes_slop_gate(tmp_path: Path) -> None:
    lit_dir = tmp_path / "wiki" / "literature"
    lit_dir.mkdir(parents=True)
    (lit_dir / "smith2026.md").write_text(
        dump_frontmatter(
            {
                "type": "LiteratureNote",
                "okf_version": "0.3",
                "title": "Clean Paper Digest",
                "trust_tier": "machine-confirmed",
                "sources": ["smith2026"],
            },
            "# Clean Paper Digest\n\n## Key Claim\n\n"
            "Accuracy improves by 12% [@smith2026, p. 4].\n",
        ),
        encoding="utf-8",
    )
    rep = lint_vault_slop(tmp_path)
    assert rep.passed
