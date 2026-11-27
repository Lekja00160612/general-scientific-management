"""Tests for OKF v0.3 schema, trust-tier downgrade, links, and review queue."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from research_kit.frontmatter import dump_frontmatter
from research_kit.validators.validate_okf import (
    downgrade_if_hash_stale,
    promote_to_human_reviewed,
    validate_vault_okf,
)


def _seed_vault(root: Path) -> Path:
    wiki = root / "wiki"
    (wiki / "concepts").mkdir(parents=True)
    (wiki / "index.md").write_text(
        dump_frontmatter(
            {
                "type": "BundleIndex",
                "okf_version": "0.3",
                "title": "Test Vault",
                "description": "Test",
                "license": "Apache-2.0",
                "trust_tier": "machine-confirmed",
            },
            "# Index\n\nSee [[alpha]].\n",
        ),
        encoding="utf-8",
    )
    concept = wiki / "concepts" / "alpha.md"
    concept.write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Alpha Concept",
                "trust_tier": "machine-confirmed",
                "stale_after": "2026-01-01",
            },
            "# Alpha\n\nCore definition [@doe2025].\n",
        ),
        encoding="utf-8",
    )
    return concept


def test_promote_and_detect_stale_trust(tmp_path: Path) -> None:
    concept = _seed_vault(tmp_path)
    promote_to_human_reviewed(concept, "bill")

    rep_ok = validate_vault_okf(tmp_path, today=dt.date(2025, 6, 1))
    assert rep_ok.passed

    # Simulate an unverified agent edit mutating one word in the body
    text = concept.read_text(encoding="utf-8").replace("Core definition", "Mutated definition")
    concept.write_text(text, encoding="utf-8")

    rep_bad = validate_vault_okf(tmp_path, today=dt.date(2025, 6, 1), write_review_queue=True)
    assert not rep_bad.passed
    assert any(d.code == "OKF-TRUST-STALE" for d in rep_bad.diagnostics)
    assert (tmp_path / "wiki" / "review-queue.md").exists()

    assert downgrade_if_hash_stale(concept) is True
    rep_after = validate_vault_okf(tmp_path, today=dt.date(2025, 6, 1))
    assert rep_after.passed


def test_dead_wikilink_and_stale_date_warning(tmp_path: Path) -> None:
    concept = _seed_vault(tmp_path)
    concept.write_text(
        concept.read_text(encoding="utf-8") + "\nSee [[nonexistent-target]].\n",
        encoding="utf-8",
    )
    rep = validate_vault_okf(tmp_path, today=dt.date(2026, 11, 27), write_review_queue=True)
    codes = {d.code for d in rep.diagnostics}
    assert "OKF-DEAD-WIKILINK" in codes
    assert "OKF-STALE-DATE" in codes
    queue = (tmp_path / "wiki" / "review-queue.md").read_text(encoding="utf-8")
    assert "alpha.md" in queue


def test_superseded_by_redirect_warning(tmp_path: Path) -> None:
    _seed_vault(tmp_path)
    old = tmp_path / "wiki" / "concepts" / "old-alpha.md"
    old.write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Old Alpha",
                "trust_tier": "machine-confirmed",
                "superseded_by": "alpha",
            },
            "# Old Alpha\n",
        ),
        encoding="utf-8",
    )
    (tmp_path / "wiki" / "concepts" / "caller.md").write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Caller",
                "trust_tier": "machine-confirmed",
            },
            "# Caller\n\nReferences [[old-alpha]].\n",
        ),
        encoding="utf-8",
    )
    rep = validate_vault_okf(tmp_path)
    assert any(d.code == "OKF-LINK-TO-SUPERSEDED" for d in rep.diagnostics)
