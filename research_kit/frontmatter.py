"""YAML 1.2 frontmatter parsing, canonical body hashing, and OKF LF-deterministic I/O."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import yaml

_FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", re.DOTALL)


def write_utf8_lf(path: Path, content: str) -> None:
    """Write UTF-8 text forcing LF ('\\n') newlines across all operating systems."""
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)


def normalize_body(body: str) -> str:
    """Normalize line endings and trailing whitespace for cross-OS hash stability."""
    lines = [line.rstrip() for line in body.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(lines).strip() + "\n"


def compute_body_hash(body: str) -> str:
    """Return SHA-256 hex digest of normalized Markdown body."""
    return hashlib.sha256(normalize_body(body).encode("utf-8")).hexdigest()


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    """Parse leading YAML frontmatter, returning (meta, body, error_message)."""
    normalized = text.replace("\r\n", "\n")
    match = _FRONTMATTER_RE.match(normalized)
    if not match:
        return None, normalized, None
    raw_yaml, body = match.group(1), match.group(2)
    try:
        loaded = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        return None, body, f"Invalid YAML frontmatter: {exc}"
    if loaded is None:
        return {}, body, None
    if not isinstance(loaded, dict):
        return None, body, "YAML frontmatter must be a mapping."
    return {str(k): v for k, v in loaded.items()}, body, None


def dump_frontmatter(meta: dict[str, Any], body: str) -> str:
    """Serialize frontmatter + Markdown body deterministically with UTF-8 LF newlines."""
    dumped = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True, width=100).strip()
    clean_body = body.replace("\r\n", "\n").lstrip("\n")
    if clean_body and not clean_body.endswith("\n"):
        clean_body += "\n"
    return f"---\n{dumped}\n---\n\n{clean_body}"


def read_markdown_with_frontmatter(path: Path) -> tuple[dict[str, Any] | None, str, str | None]:
    """Read a UTF-8 Markdown file and parse its YAML frontmatter."""
    return parse_frontmatter(path.read_text(encoding="utf-8"))
