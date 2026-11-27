"""Multi-author vault index regeneration and sharded monthly/researcher logs."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from research_kit.frontmatter import dump_frontmatter, read_markdown_with_frontmatter, write_utf8_lf
from research_kit.pipelines.figure_catalog import rebuild_figure_indexes
from research_kit.validators.validate_okf import validate_vault_okf

_CATEGORY_SPECS: tuple[tuple[str, str], ...] = (
    ("goals", "Active Research Goals"),
    ("concepts", "Core Concepts"),
    ("methods", "Methods"),
    ("literature", "Literature Digests"),
    ("syntheses", "Syntheses"),
    ("computations", "Attested Computations"),
    ("books", "Book Chapters"),
)


def _safe_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw.strip()).strip("-")
    return cleaned or "researcher"


def append_sharded_log(
    vault_root: Path,
    researcher_id: str,
    message: str,
    *,
    date: dt.date | None = None,
) -> Path:
    """Append an entry to `wiki/logs/YYYY-MM-<researcher_id>.md` to avoid merge conflicts."""
    today = date or dt.date.today()
    rid = _safe_id(researcher_id)
    logs_dir = vault_root / "wiki" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / f"{today.strftime('%Y-%m')}-{rid}.md"

    if log_path.exists():
        existing = log_path.read_text(encoding="utf-8").rstrip("\n")
    else:
        existing = f"# Activity Log ({today.strftime('%Y-%m')} — {rid})\n"

    clean_msg = " ".join(message.strip().splitlines())
    updated = f"{existing}\n- **{today.isoformat()}**: {clean_msg}\n"
    write_utf8_lf(log_path, updated)
    return log_path


def rebuild_vault_indexes(
    vault_root: Path,
    *,
    today: dt.date | None = None,
) -> list[Path]:
    """Deterministically rebuild figure indexes, `wiki/index.md`, and `wiki/review-queue.md`."""
    wiki_dir = vault_root / "wiki"
    wiki_dir.mkdir(parents=True, exist_ok=True)

    rebuild_figure_indexes(vault_root)

    index_path = wiki_dir / "index.md"
    title = "Chair Scientific Knowledge Wiki"
    description = (
        "OKF v0.3 lifelong scientific commons pairing Zotero 10 provenance "
        "with No-AI-Slop verification."
    )
    license_id = "Apache-2.0"
    trust_tier = "machine-confirmed"

    if index_path.exists():
        old_meta, _body, err = read_markdown_with_frontmatter(index_path)
        if not err and old_meta is not None:
            title = str(old_meta.get("title") or title)
            description = str(old_meta.get("description") or description)
            license_id = str(old_meta.get("license") or license_id)
            trust_tier = str(old_meta.get("trust_tier") or trust_tier)

    index_meta = {
        "type": "BundleIndex",
        "okf_version": "0.3",
        "title": title,
        "description": description,
        "license": license_id,
        "trust_tier": trust_tier,
    }

    lines = [
        f"# {title}",
        "",
        "## Core Navigation",
        "",
        "- [[review-queue|Human Review Queue]]",
        "- [[figures/index|Lifelong Figure & Visualization Vault]]",
        "- `raw/papers/` — Immutable Zotero captures (agent read-only)",
        "- `human-notes/` — Sovereign researcher thinking (agent read-only)",
    ]

    for folder, heading in _CATEGORY_SPECS:
        cat_dir = wiki_dir / folder
        if not cat_dir.exists():
            continue
        cards = sorted(p for p in cat_dir.glob("*.md") if p.is_file() and p.name != "index.md")
        if not cards:
            continue
        lines.extend(["", f"## {heading}", ""])
        for card in cards:
            meta, _body, err = read_markdown_with_frontmatter(card)
            card_title = str(meta.get("title") or card.stem) if not err and meta else card.stem
            tier = str(meta.get("trust_tier") or "unverified") if not err and meta else "unverified"
            lines.append(f"- [[{folder}/{card.stem}|{card_title}]] (`{tier}`)")

    lines.append("")
    write_utf8_lf(index_path, dump_frontmatter(index_meta, "\n".join(lines)))

    validate_vault_okf(vault_root, today=today, write_review_queue=True)
    return [index_path, wiki_dir / "figures" / "index.md", wiki_dir / "review-queue.md"]
