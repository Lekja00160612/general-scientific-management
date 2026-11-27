"""Tests for Three-Zone boundaries, confidential air-gap, and AI disclosure logging."""

from __future__ import annotations

from pathlib import Path

from research_kit.validators.check_boundaries import check_paths_for_actor
from research_kit.validators.disclosure_log import (
    append_disclosure_entry,
    render_disclosure_statement,
)


def test_boundaries_protect_raw_human_notes_and_confidential() -> None:
    rep_agent = check_paths_for_actor(
        [
            "raw/papers/doe2025/fulltext.md",
            "human-notes/idea.md",
            "confidential/grant-review.pdf",
        ],
        actor="agent",
        cloud_context=True,
    )
    codes = {d.code for d in rep_agent.diagnostics}
    assert "BOUNDARY-RAW-IMMUTABLE" in codes
    assert "BOUNDARY-HUMAN-NOTES-READONLY" in codes
    assert "BOUNDARY-CONFIDENTIAL-AIRGAP" in codes

    # Deterministic pipeline can write raw/, and local inference can read confidential/
    rep_pipe = check_paths_for_actor(
        ["raw/papers/doe2025/fulltext.md", "confidential/grant-review.pdf"],
        actor="pipeline",
        cloud_context=False,
    )
    assert rep_pipe.passed

    # Human can edit human-notes/
    rep_human = check_paths_for_actor(["human-notes/idea.md"], actor="human", cloud_context=False)
    assert rep_human.passed


def test_disclosure_log_and_rendering(tmp_path: Path) -> None:
    log_path = tmp_path / "AI_DISCLOSURE_LOG.tsv"
    append_disclosure_entry(
        log_path,
        harness="antigravity",
        model="Gemini 4",
        task="literature digest validation",
        scope_paths=["wiki/literature/doe2025.md"],
        human_reviewer="bill",
    )
    dfg_text = render_disclosure_statement(log_path, publisher="dfg")
    elsevier_text = render_disclosure_statement(log_path, publisher="elsevier")
    assert "Gemini 4" in dfg_text
    assert "Declaration of Generative AI" in elsevier_text
