"""Automated AI disclosure logger and publisher statement generator."""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

TSV_COLUMNS = [
    "timestamp_utc",
    "harness",
    "model",
    "task",
    "scope_paths",
    "compliance_tier",
    "human_reviewer",
]


def append_disclosure_entry(
    log_path: Path,
    *,
    harness: str,
    model: str,
    task: str,
    scope_paths: list[str],
    compliance_tier: str = "amber-disclosed",
    human_reviewer: str = "pending",
) -> None:
    """Append a structured audit row to AI_DISCLOSURE_LOG.tsv."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    row = {
        "timestamp_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "harness": harness,
        "model": model,
        "task": task,
        "scope_paths": ";".join(p.replace("\\", "/") for p in scope_paths),
        "compliance_tier": compliance_tier,
        "human_reviewer": human_reviewer,
    }
    with log_path.open("a", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=TSV_COLUMNS, delimiter="\t", lineterminator="\n")
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def render_disclosure_statement(log_path: Path, *, publisher: str = "dfg") -> str:
    """Compile a concise manuscript AI-disclosure statement from recorded TSV entries."""
    if not log_path.exists():
        return "No AI-assisted runs recorded in AI_DISCLOSURE_LOG.tsv."

    models: set[str] = set()
    tasks: set[str] = set()
    with log_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            if row.get("model"):
                models.add(row["model"])
            if row.get("task"):
                tasks.add(row["task"])

    model_list = ", ".join(sorted(models)) or "unspecified model"
    task_list = ", ".join(sorted(tasks)) or "drafting and validation"
    pub = publisher.lower()

    if pub in {"elsevier", "springer", "springer-nature"}:
        return (
            f"Declaration of Generative AI and AI-Assisted Technologies: During the preparation of "
            f"this work, the authors used {model_list} for {task_list}. All outputs were verified "
            f"against primary sources and deterministic checks, and the authors take full "
            f"responsibility for the content of the published article."
        )
    if pub in {"nih", "nsf"}:
        return (
            f"AI Tool Usage Note (Non-Confidential Tasks Only): The authors used {model_list} "
            f"exclusively on non-confidential materials for {task_list}. All scientific claims, "
            f"derivations, and text remain author-originated and verified."
        )
    return (
        f"AI Assistance Disclosure ({publisher.upper()}): {model_list} assisted with {task_list}. "
        f"Primary scientific reasoning, data interpretation, and final verification were "
        f"performed and approved by the human authors."
    )
