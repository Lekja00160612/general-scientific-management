"""Deterministic No-AI-Slop validator enforcing effort symmetry, citations, and edit-over-add."""

from __future__ import annotations

import re
from pathlib import Path

from research_kit.config import ResearchOSConfig
from research_kit.frontmatter import read_markdown_with_frontmatter
from research_kit.models import Diagnostic, ValidationReport
from research_kit.validators.validate_okf import EXEMPT_FILENAMES

WORD_BUDGETS: dict[str, int] = {
    "LiteratureNote": 900,
    "Concept": 1200,
    "Method": 1200,
    "Synthesis": 1500,
    "BookChapter": 1200,
    "Computation": 800,
    "FigureResource": 400,
    "ProjectGoal": 1000,
}

MAX_H2_SECTIONS: dict[str, int] = {
    "LiteratureNote": 6,
    "FigureResource": 5,
}

SLOP_CLICHES: tuple[str, ...] = (
    "delve into",
    "rich tapestry",
    "in conclusion, it is important to note",
    "game-changing",
    "revolutionary paradigm shift",
    "testament to",
    "in today's fast-paced",
    "a comprehensive overview of",
    "serves as a beacon",
)

_SPARKLE_HEADING_RE = re.compile(r"^#{1,6}\s+.*[✨🚀💡🔥🎉]", re.MULTILINE)
_CITEKEY_RE = re.compile(r"\[@[A-Za-z0-9_.:-]+[^\]]*\]")
_H2_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)
_FENCED_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
_DISPLAY_MATH_RE = re.compile(r"\$\$.*?\$\$|\\\[.*?\\\]", re.DOTALL)
_URL_RE = re.compile(r"https?://\S+")


def _count_prose_words(body: str) -> int:
    cleaned = _FENCED_RE.sub(" ", body)
    cleaned = _DISPLAY_MATH_RE.sub(" ", cleaned)
    cleaned = _URL_RE.sub(" ", cleaned)
    return len(re.findall(r"\S+", cleaned))


def _tokenize_title(text: str) -> set[str]:
    stop = {"the", "a", "an", "of", "and", "in", "for", "on", "to", "with"}
    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    return {t for t in tokens if t not in stop and len(t) > 1}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def lint_vault_slop(vault_root: Path) -> ValidationReport:
    """Run No-AI-Slop checks across `vault_root/wiki` and `<books_dir>/*/chapters`."""
    report = ValidationReport()
    wiki_dir = vault_root / "wiki"
    books_sub = (
        ResearchOSConfig.load_for_vault(vault_root).books_dir.replace("\\", "/").strip().strip("/")
        or "books"
    )
    books_dir = vault_root / books_sub
    if not wiki_dir.exists() and not books_dir.exists():
        return report

    concept_entries: list[tuple[str, str, set[str]]] = []
    candidate_paths: list[Path] = []
    if wiki_dir.exists():
        candidate_paths.extend(sorted(wiki_dir.rglob("*.md")))
    if books_dir.exists():
        candidate_paths.extend(sorted(books_dir.glob("*/chapters/*.md")))

    for path in candidate_paths:
        if not path.is_file() or path.name in EXEMPT_FILENAMES or path.parent.name == "logs":
            continue
        rel = path.relative_to(vault_root).as_posix()
        meta, body, err = read_markdown_with_frontmatter(path)
        if err or meta is None:
            continue

        doc_type = str(meta.get("type", ""))
        word_count = _count_prose_words(body)

        # 1. Effort-symmetry word budget
        budget = WORD_BUDGETS.get(doc_type)
        if budget is not None and word_count > budget:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="SLOP-WORD-BUDGET",
                    severity="error",
                    message=(
                        f"{doc_type} has {word_count} prose words (max {budget}), "
                        "creating asymmetric review burden."
                    ),
                    hint="Distill prose to crisp claims/equations or split reusable concepts.",
                )
            )

        # 2. H2 section budget
        h2_titles = _H2_RE.findall(body)
        max_h2 = MAX_H2_SECTIONS.get(doc_type)
        if max_h2 is not None and len(h2_titles) > max_h2:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="SLOP-SECTION-BLOAT",
                    severity="error",
                    message=f"{doc_type} has {len(h2_titles)} H2 sections (max {max_h2}).",
                    hint="Consolidate headings to concise structured sections.",
                )
            )

        # 3. Bullet-only wall check (>12 consecutive bullets without synthesis prose)
        consecutive_bullets = 0
        max_bullets = 0
        for line in body.splitlines():
            stripped = line.lstrip()
            if stripped.startswith(("- ", "* ")) or re.match(r"^\d+\.\s+", stripped):
                consecutive_bullets += 1
                max_bullets = max(max_bullets, consecutive_bullets)
            elif stripped:
                consecutive_bullets = 0
        if max_bullets > 12:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="SLOP-BULLET-WALL",
                    severity="error",
                    message=f"Found {max_bullets} consecutive bullets without synthesis.",
                    hint="Break up bullet walls with prose synthesis, equations, or a table.",
                )
            )

        # 4. Citation coverage for literature & synthesis notes
        if doc_type in {"LiteratureNote", "Synthesis"}:
            sources = meta.get("sources")
            if not isinstance(sources, list) or not sources:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="SLOP-NO-SOURCES",
                        severity="error",
                        message=f"{doc_type} is missing non-empty 'sources' in YAML.",
                        hint="Declare 'sources: [citekey]' linking to Zotero.",
                    )
                )
            if not _CITEKEY_RE.search(body):
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="SLOP-UNCITED-CLAIMS",
                        severity="error",
                        message=f"{doc_type} contains no inline [@citekey] citations.",
                        hint="Ground claims with inline [@citekey] or [@citekey, p. X] citations.",
                    )
                )

        # 5. AI cliché & sparkle-emoji tells
        lowered = body.lower()
        for phrase in SLOP_CLICHES:
            if phrase in lowered:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="SLOP-CLICHE",
                        severity="error",
                        message=f"Detected AI filler phrase '{phrase}'.",
                        hint="Replace vague filler with a concrete scientific claim or delete it.",
                    )
                )
        if _SPARKLE_HEADING_RE.search(body):
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="SLOP-EMOJI-HEADING",
                    severity="error",
                    message="Detected decorative AI emoji in Markdown heading.",
                    hint="Remove decorative emojis from headings.",
                )
            )

        # 6. Collect concepts/methods for edit-over-add duplicate detection
        if doc_type in {"Concept", "Method"} and not meta.get("superseded_by"):
            title = str(meta.get("title") or path.stem)
            tokens = _tokenize_title(f"{path.stem} {title}")
            concept_entries.append((rel, title, tokens))

    # Pairwise duplicate check across active Concept/Method notes
    for idx, (rel_a, title_a, tok_a) in enumerate(concept_entries):
        for rel_b, title_b, tok_b in concept_entries[idx + 1 :]:
            sim = _jaccard(tok_a, tok_b)
            if sim >= 0.70:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel_b,
                        code="SLOP-DUPLICATE-CONCEPT",
                        severity="error",
                        message=(
                            f"Concept/Method '{title_b}' overlaps heavily with '{rel_a}' "
                            f"('{title_a}', similarity={sim:.2f})."
                        ),
                        hint=(
                            f"Edit '{rel_a}' directly instead of adding a new page, or merge "
                            f"and set 'superseded_by: {Path(rel_a).stem}'."
                        ),
                    )
                )

    return report
