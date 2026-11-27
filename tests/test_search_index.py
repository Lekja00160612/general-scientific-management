"""Tests for Four-Route Retrieval (Exact, Graph, SQLite FTS5 BM25)."""

from __future__ import annotations

from pathlib import Path

from research_kit.frontmatter import dump_frontmatter
from research_kit.pipelines.search_index import (
    build_fts_index,
    exact_lookup,
    fts_search,
    graph_neighbors,
)


def test_fts_exact_and_graph_routes(tmp_path: Path) -> None:
    wiki = tmp_path / "wiki"
    (wiki / "concepts").mkdir(parents=True)
    (wiki / "index.md").write_text(
        dump_frontmatter(
            {
                "type": "BundleIndex",
                "okf_version": "0.3",
                "title": "Root",
                "description": "Root",
                "license": "Apache-2.0",
                "trust_tier": "machine-confirmed",
            },
            "# Root\n\nLinks to [[pinns]].\n",
        ),
        encoding="utf-8",
    )
    (wiki / "concepts" / "pinns.md").write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Physics-Informed Neural Networks",
                "trust_tier": "machine-confirmed",
                "sources": ["raissi2019"],
                "tags": ["pde", "ml"],
            },
            "# PINNs\n\nResidual loss embeds PDE constraints [@raissi2019].\nSee [[index]].\n",
        ),
        encoding="utf-8",
    )

    indexed = build_fts_index(tmp_path)
    assert indexed == 2
    assert build_fts_index(tmp_path) == 0  # Hash-unchanged skip

    hits = fts_search(tmp_path, "residual PDE")
    assert hits and hits[0].path == "wiki/concepts/pinns.md"

    exact = exact_lookup(tmp_path, "raissi2019")
    assert len(exact) == 1

    neighbors = graph_neighbors(tmp_path, "pinns")
    assert "index" in neighbors["outbound"]
    assert "wiki/index.md" in neighbors["inbound"]
