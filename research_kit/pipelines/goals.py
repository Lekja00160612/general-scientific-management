"""Research Goal & Hypothesis Ingress (`ProjectGoal` OKF v0.3 cards)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from research_kit.frontmatter import dump_frontmatter, read_markdown_with_frontmatter, write_utf8_lf
from research_kit.pipelines.vault_indexes import append_sharded_log


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "research-goal"


def add_project_goal(
    vault_root: Path,
    *,
    title: str,
    slug: str = "",
    target_venue: str = "dfg-a4",
    key_questions: list[str] | None = None,
    plane2_repo: str = "",
    researcher_id: str = "researcher",
) -> Path:
    """Create a `ProjectGoal` OKF card under `wiki/goals/` and log it."""
    clean_slug = _slugify(slug or title)
    goals_dir = vault_root / "wiki" / "goals"
    goals_dir.mkdir(parents=True, exist_ok=True)
    card_path = goals_dir / f"{clean_slug}.md"

    questions = [q.strip() for q in (key_questions or []) if q.strip()]
    if not questions:
        questions = [f"Define core empirical baseline and falsifiable criterion for {title}."]

    meta: dict[str, Any] = {
        "type": "ProjectGoal",
        "okf_version": "0.3",
        "title": title,
        "goal_id": clean_slug,
        "status": "active",
        "trust_tier": "machine-confirmed",
        "plane2_repo": plane2_repo,
        "target_venue": target_venue,
        "key_questions": questions,
        "linked_concepts": [],
        "linked_papers": [],
        "tags": ["goal", f"venue/{target_venue}"],
    }

    q_lines = "\n".join(f"- {q}" for q in questions)
    body = "\n".join(
        [
            f"# Goal: {title}",
            "",
            "## Key Research Questions",
            "",
            q_lines,
            "",
            "## Linked Plane 2 Execution & Evidence",
            "",
            f"- Target venue: `{target_venue}`",
            f"- Plane 2 workspace: `{plane2_repo or 'unassigned'}`",
            "",
        ]
    )
    write_utf8_lf(card_path, dump_frontmatter(meta, body))
    append_sharded_log(vault_root, researcher_id, f"Added ProjectGoal `{clean_slug}` ({title}).")
    return card_path


def list_project_goals(
    vault_root: Path,
    *,
    status_filter: str = "active",
) -> list[dict[str, Any]]:
    """List `ProjectGoal` cards in `wiki/goals/` matching status_filter (or 'all')."""
    goals_dir = vault_root / "wiki" / "goals"
    if not goals_dir.exists():
        return []

    results: list[dict[str, Any]] = []
    for path in sorted(goals_dir.glob("*.md")):
        if not path.is_file() or path.name == "index.md":
            continue
        meta, _body, err = read_markdown_with_frontmatter(path)
        if err or meta is None or meta.get("type") != "ProjectGoal":
            continue
        status = str(meta.get("status") or "active")
        if status_filter != "all" and status != status_filter:
            continue
        results.append(
            {
                "goal_id": str(meta.get("goal_id") or path.stem),
                "title": str(meta.get("title") or path.stem),
                "status": status,
                "target_venue": str(meta.get("target_venue") or "dfg-a4"),
                "key_questions": [str(q) for q in (meta.get("key_questions") or [])],
                "path": path.relative_to(vault_root).as_posix(),
            }
        )
    return results
