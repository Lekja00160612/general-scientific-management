"""Three-Zone and Book Capsule ownership boundary and confidential air-gap enforcement."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Literal

from research_kit.config import ResearchOSConfig
from research_kit.models import Diagnostic, ValidationReport

Actor = Literal["agent", "pipeline", "human"]

_OKF_RAW_SUBDIRS = {"papers", "books", "readme.md", "playbooks"}
_NON_VAULT_DATA_PARENTS = {"data", "src", "fixtures", "experiments"}


def _normalize_parts(path_str: str) -> list[str]:
    return [part for part in path_str.replace("\\", "/").split("/") if part and part != "."]


def _is_protected_raw_path(
    raw_path: str,
    parts: list[str],
    lowered: list[str],
    vault_root: Path | None,
) -> bool:
    """Return True if any `raw` segment refers to an immutable OKF raw/ zone."""
    for idx, seg in enumerate(lowered):
        if seg != "raw":
            continue

        is_okf_subpath = (idx + 1 < len(lowered)) and (lowered[idx + 1] in _OKF_RAW_SUBDIRS)
        is_vault_parent = idx == 0

        if not is_vault_parent and vault_root is not None:
            try:
                if Path(raw_path).resolve().is_relative_to((vault_root / "raw").resolve()):
                    is_vault_parent = True
            except OSError:
                pass

        if not is_vault_parent:
            parent_str = "/".join(parts[:idx])
            if parent_str.endswith(":"):
                parent_str += "/"
            try:
                parent_cand = Path(parent_str)
                if (parent_cand / "wiki").is_dir() or (parent_cand / "research-os.yml").is_file():
                    is_vault_parent = True
            except OSError:
                pass

        is_non_vault_data = (
            (not is_vault_parent)
            and (not is_okf_subpath)
            and (idx >= 1)
            and (lowered[idx - 1] in _NON_VAULT_DATA_PARENTS)
        )
        if not is_non_vault_data:
            return True

    return False


def _is_protected_book_source_path(
    lowered: list[str],
    books_parts: list[str] | None = None,
) -> bool:
    """Return True if path targets immutable `<books_dir>/<book-id>/source/...`."""
    for idx, seg in enumerate(lowered):
        if seg == "books" and idx + 2 < len(lowered) and lowered[idx + 2] == "source":
            return True
        if books_parts:
            n = len(books_parts)
            if (
                lowered[idx : idx + n] == books_parts
                and idx + n + 1 < len(lowered)
                and lowered[idx + n + 1] == "source"
            ):
                return True
    return False


def check_paths_for_actor(
    paths: list[str],
    *,
    actor: Actor = "agent",
    cloud_context: bool = True,
    vault_root: Path | None = None,
) -> ValidationReport:
    """Enforce read-only raw/, books/*/source/, human-notes/ zones, and confidential/ air-gap."""
    report = ValidationReport()
    books_parts: list[str] | None = None
    if vault_root is not None:
        books_sub = (
            ResearchOSConfig.load_for_vault(vault_root)
            .books_dir.replace("\\", "/")
            .strip()
            .strip("/")
            or "books"
        )
        books_parts = [p.lower() for p in books_sub.split("/") if p]
    for raw_path in paths:
        parts = _normalize_parts(raw_path)
        lowered = [p.lower() for p in parts]

        if "confidential" in lowered and cloud_context:
            report.diagnostics.append(
                Diagnostic(
                    file=raw_path,
                    code="BOUNDARY-CONFIDENTIAL-AIRGAP",
                    severity="error",
                    message="Cloud-context access/modification inside confidential/ is forbidden.",
                    hint=(
                        "Keep confidential peer-review or embargoed files human-only and "
                        "excluded from Git and cloud prompts."
                    ),
                )
            )

        if "human-notes" in lowered and actor != "human":
            report.diagnostics.append(
                Diagnostic(
                    file=raw_path,
                    code="BOUNDARY-HUMAN-NOTES-READONLY",
                    severity="error",
                    message=f"Actor '{actor}' cannot modify sovereign human-notes/.",
                    hint="Propose edits in wiki/ or ask the human researcher directly.",
                )
            )

        if actor == "agent" and _is_protected_raw_path(raw_path, parts, lowered, vault_root):
            report.diagnostics.append(
                Diagnostic(
                    file=raw_path,
                    code="BOUNDARY-RAW-IMMUTABLE",
                    severity="error",
                    message="LLM agents cannot modify immutable raw/ captures.",
                    hint="Use deterministic 'research-kit sync-zotero' (--actor pipeline).",
                )
            )

        if actor == "agent" and _is_protected_book_source_path(lowered, books_parts=books_parts):
            report.diagnostics.append(
                Diagnostic(
                    file=raw_path,
                    code="BOUNDARY-BOOK-SOURCE-IMMUTABLE",
                    severity="error",
                    message="LLM agents cannot modify immutable books/<id>/source/ files.",
                    hint=(
                        "Use 'research-kit init-book' or 'split-book'; write explanations "
                        "in chapters/ and extensions in code/ or data/."
                    ),
                )
            )

    return report


def get_staged_paths(repo_root: Path) -> list[str]:
    """Return git-staged file paths relative to repo_root."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "--cached", "--name-only"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
