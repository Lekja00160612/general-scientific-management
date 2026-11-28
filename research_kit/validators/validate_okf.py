"""OKF v0.3 schema, trust-tier integrity, link, asset, and stale-knowledge validator."""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path
from typing import Any

import yaml

from research_kit.config import ResearchOSConfig
from research_kit.frontmatter import (
    compute_body_hash,
    dump_frontmatter,
    read_markdown_with_frontmatter,
    write_utf8_lf,
)
from research_kit.models import Diagnostic, ValidationReport

OKF_ALLOWED_TYPES = {
    "BundleIndex",
    "LiteratureNote",
    "Concept",
    "Method",
    "Synthesis",
    "BookChapter",
    "Computation",
    "FigureResource",
    "ProjectGoal",
}

OKF_ALLOWED_TRUST_TIERS = {"unverified", "machine-confirmed", "human-reviewed"}

EXEMPT_FILENAMES = {
    "AGENTS.md",
    "README.md",
    "SKILL.md",
    "log.md",
    "review-queue.md",
    "inbox-queue.md",
}

_FENCE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")
_MDLINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")


def _rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _strip_code_spans(text: str) -> str:
    """Remove fenced code blocks and inline code spans before scanning links."""
    no_fences = _FENCE_RE.sub("", text)
    return _INLINE_CODE_RE.sub("", no_fences)


_VAULT_ONLY_PROTECTED_ZONES = {"raw", "human-notes", "confidential"}
_PROTECTED_ZONES = _VAULT_ONLY_PROTECTED_ZONES | {"source"}


def _find_vault_root_for_path(resolved: Path) -> Path | None:
    """Locate the innermost enclosing vault root above `resolved`, skipping protected zones."""
    for cand in resolved.parents:
        if cand.name.lower() in _PROTECTED_ZONES:
            continue
        if (cand / "research-os.yml").is_file():
            return cand
    for cand in resolved.parents:
        if cand.name.lower() in _PROTECTED_ZONES:
            continue
        if (cand / "wiki").is_dir():
            return cand
    return None


def promote_to_human_reviewed(path: Path, human_id: str) -> None:
    """Stamp verified_by and canonical body SHA-256 hash for human-reviewed trust tier."""
    clean_id = human_id.strip()
    if not clean_id:
        raise ValueError("human_id must be non-empty.")
    resolved = path.resolve()
    dir_parts_lower = [p.lower() for p in resolved.parent.parts]
    if any(seg in _VAULT_ONLY_PROTECTED_ZONES for seg in dir_parts_lower):
        raise ValueError(
            f"promote-trust target must live inside wiki/ or Book Capsule chapters/: {path}"
        )
    vault_root = _find_vault_root_for_path(resolved)
    in_wiki = False
    in_book_chapters = False
    if vault_root is not None:
        rel_parts = [p.lower() for p in resolved.relative_to(vault_root).parts]
        rel_dir_parts = rel_parts[:-1]
        if not any(seg in _PROTECTED_ZONES for seg in rel_dir_parts):
            in_wiki = bool(rel_dir_parts) and rel_dir_parts[0] == "wiki"
            books_parts = [p.lower() for p in Path(_books_subdir(vault_root)).parts]
            in_book_chapters = (
                resolved.parent.name.lower() == "chapters"
                and (resolved.parent.parent / "book.yml").is_file()
                and len(rel_parts) == len(books_parts) + 3
                and rel_parts[: len(books_parts)] == books_parts
                and rel_parts[len(books_parts) + 1] == "chapters"
            )
    else:
        if "wiki" in dir_parts_lower:
            wiki_idx = len(dir_parts_lower) - 1 - dir_parts_lower[::-1].index("wiki")
            in_wiki = wiki_idx == 0 or dir_parts_lower[wiki_idx - 1] not in _PROTECTED_ZONES
        book_dir = resolved.parent.parent
        in_book_chapters = (
            resolved.parent.name.lower() == "chapters"
            and (book_dir / "book.yml").is_file()
            and book_dir.name.lower() not in _PROTECTED_ZONES
            and book_dir.parent.name.lower() not in _PROTECTED_ZONES
            and book_dir.parent.parent.name.lower() not in _PROTECTED_ZONES
        )
    if not (in_wiki or in_book_chapters):
        raise ValueError(
            f"promote-trust target must live inside wiki/ or Book Capsule chapters/: {path}"
        )
    meta, body, err = read_markdown_with_frontmatter(path)
    if err or meta is None:
        raise ValueError(err or f"Missing YAML frontmatter in {path}")
    meta["trust_tier"] = "human-reviewed"
    meta["verified_by"] = f"human:{clean_id}"
    meta["verified_date"] = dt.date.today().isoformat()
    meta["verified_hash"] = compute_body_hash(body)
    meta.pop("stale_reason", None)
    write_utf8_lf(path, dump_frontmatter(meta, body))


def downgrade_if_hash_stale(path: Path) -> bool:
    """Downgrade trust_tier to unverified if human-reviewed content hash no longer matches."""
    meta, body, err = read_markdown_with_frontmatter(path)
    if err or meta is None:
        return False
    if meta.get("trust_tier") != "human-reviewed":
        return False
    expected = str(meta.get("verified_hash", ""))
    actual = compute_body_hash(body)
    if expected == actual:
        return False
    meta["trust_tier"] = "unverified"
    meta["stale_reason"] = f"Modified after verification by {meta.get('verified_by', 'unknown')}"
    meta.pop("verified_hash", None)
    write_utf8_lf(path, dump_frontmatter(meta, body))
    return True


def _collect_wiki_markdown(wiki_dir: Path) -> list[Path]:
    if not wiki_dir.exists():
        return []
    return sorted(p for p in wiki_dir.rglob("*.md") if p.is_file())


def _books_subdir(vault_root: Path) -> str:
    raw = ResearchOSConfig.load_for_vault(vault_root).books_dir
    return raw.replace("\\", "/").strip().strip("/") or "books"


def _collect_books_rel_paths(vault_root: Path, books_sub: str) -> set[str]:
    books_root = vault_root / books_sub
    if not books_root.exists():
        return set()
    return {
        p.relative_to(vault_root).with_suffix("").as_posix()
        for p in books_root.glob("*/chapters/*.md")
        if p.is_file()
    }


def _infer_vault_root_for_book(book_dir: Path, vault_root: Path | None) -> Path | None:
    if vault_root is not None:
        return vault_root
    parents = book_dir.resolve().parents
    for cand in parents:
        if (cand / "research-os.yml").is_file() and (cand / "wiki").is_dir():
            return cand
    for cand in parents:
        if (cand / "wiki").is_dir():
            return cand
    return None


def _resolve_wikilink(
    target: str,
    stem_to_rels: dict[str, list[str]],
    rel_paths_no_ext: set[str],
) -> tuple[bool, list[str]]:
    """Resolve wikilink target; returns (exists, ambiguous_matches)."""
    cleaned = target.strip().replace("\\", "/")
    if cleaned.endswith(".md"):
        cleaned = cleaned[:-3]
    if "/" in cleaned:
        norm = cleaned.removeprefix("wiki/")
        return (norm in rel_paths_no_ext), []
    matches = stem_to_rels.get(cleaned, [])
    if len(matches) > 1:
        return True, matches
    return bool(matches), []


def _scan_raw_red_annotations(vault_root: Path) -> list[str]:
    """Detect citekeys with unresolved Red-highlight contradiction buckets in raw/papers/."""
    raw_papers = vault_root / "raw" / "papers"
    if not raw_papers.exists():
        return []
    flagged: list[str] = []
    for ann_path in sorted(raw_papers.glob("*/annotations.md")):
        text = ann_path.read_text(encoding="utf-8")
        if "## Red —" in text:
            citekey = ann_path.parent.name
            flagged.append(f"`raw/papers/{citekey}/annotations.md` (Red highlight)")
    return flagged


def validate_vault_okf(
    vault_root: Path,
    *,
    today: dt.date | None = None,
    write_review_queue: bool = False,
) -> ValidationReport:
    """Validate an OKF v0.3 wiki bundle inside `vault_root/wiki`."""
    report = ValidationReport()
    check_date = today or dt.date.today()
    wiki_dir = vault_root / "wiki"

    if not wiki_dir.exists():
        report.diagnostics.append(
            Diagnostic(
                file="wiki",
                code="OKF-NO-WIKI",
                severity="error",
                message="Vault is missing required wiki/ directory.",
                hint="Create wiki/ and initialize wiki/index.md with okf_version: '0.3'.",
            )
        )
        return report

    index_path = wiki_dir / "index.md"
    if not index_path.exists():
        report.diagnostics.append(
            Diagnostic(
                file="wiki/index.md",
                code="OKF-NO-INDEX",
                severity="error",
                message="Bundle root wiki/index.md is missing.",
                hint="Create wiki/index.md with type: BundleIndex and okf_version: '0.3'.",
            )
        )

    files = _collect_wiki_markdown(wiki_dir)
    stem_to_rels: dict[str, list[str]] = {}
    rel_no_ext: set[str] = set()
    for p in files:
        r_no_ext = _rel_posix(p, wiki_dir)[:-3]
        rel_no_ext.add(r_no_ext)
        stem_to_rels.setdefault(p.stem, []).append(r_no_ext)
    books_sub = _books_subdir(vault_root)
    rel_no_ext.update(_collect_books_rel_paths(vault_root, books_sub))

    parsed_pages: dict[str, tuple[Path, dict[str, Any], str]] = {}
    superseded_targets: dict[str, str] = {}

    review_unverified: list[str] = []
    review_figures: list[str] = []
    review_stale: list[str] = []
    review_trust_broken: list[str] = []
    review_red_flags: list[str] = _scan_raw_red_annotations(vault_root)

    has_raw_papers = (vault_root / "raw" / "papers").exists()
    has_raw_books = (vault_root / "raw" / "books").exists()

    for path in files:
        rel = _rel_posix(path, vault_root)
        if path.name in EXEMPT_FILENAMES or path.parent.name == "logs":
            continue

        meta, body, err = read_markdown_with_frontmatter(path)
        if err:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-YAML-ERROR",
                    severity="error",
                    message=err,
                    hint="Fix YAML 1.2 syntax between leading --- delimiters.",
                )
            )
            continue
        if meta is None:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-MISSING-FRONTMATTER",
                    severity="error",
                    message="OKF page is missing YAML frontmatter.",
                    hint="Add leading --- frontmatter with at least 'type' and 'trust_tier'.",
                )
            )
            continue

        parsed_pages[rel] = (path, meta, body)

        doc_type = str(meta.get("type") or "")
        if not doc_type or doc_type not in OKF_ALLOWED_TYPES:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-INVALID-TYPE",
                    severity="error",
                    message=f"Invalid or missing OKF 'type': {meta.get('type')!r}.",
                    hint=f"Set 'type' to one of: {sorted(OKF_ALLOWED_TYPES)}.",
                )
            )

        if path == index_path:
            for req_key in ("okf_version", "title", "description", "license"):
                if not meta.get(req_key):
                    report.diagnostics.append(
                        Diagnostic(
                            file=rel,
                            code="OKF-BUNDLE-META",
                            severity="error",
                            message=f"Bundle index missing required key '{req_key}'.",
                            hint=f"Add '{req_key}' to wiki/index.md frontmatter.",
                        )
                    )

        trust = str(meta.get("trust_tier", ""))
        if trust not in OKF_ALLOWED_TRUST_TIERS:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-INVALID-TRUST",
                    severity="error",
                    message=f"Invalid or missing trust_tier: {trust!r}.",
                    hint=(
                        "Set trust_tier to 'unverified', 'machine-confirmed', or 'human-reviewed'."
                    ),
                )
            )
        elif trust == "human-reviewed":
            verified_by = str(meta.get("verified_by", ""))
            verified_hash = str(meta.get("verified_hash", ""))
            actual_hash = compute_body_hash(body)
            if not verified_by.startswith("human:") or len(verified_by) <= 6:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-FORGED-TRUST",
                        severity="error",
                        message="trust_tier 'human-reviewed' requires verified_by: human:<id>.",
                        hint="Run 'research-kit promote-trust <file> --human <id>' after review.",
                    )
                )
                review_trust_broken.append(rel)
            elif verified_hash != actual_hash:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-TRUST-STALE",
                        severity="error",
                        message=(
                            "Body changed after human verification (verified_hash mismatch). "
                            "Agent edits must downgrade trust_tier to 'unverified'."
                        ),
                        hint=(
                            "Downgrade trust_tier to 'unverified' or re-verify via "
                            "'research-kit promote-trust'."
                        ),
                    )
                )
                review_trust_broken.append(rel)
        elif trust in {"unverified", "machine-confirmed"} and doc_type != "BundleIndex":
            if doc_type == "FigureResource" and trust == "machine-confirmed":
                review_figures.append(f"{rel} (`{trust}`)")
            else:
                review_unverified.append(f"{rel} (`{trust}`)")

        # Cross-check sources against raw/ captures
        sources = meta.get("sources")
        if isinstance(sources, list):
            for raw_src in sources:
                ck = str(raw_src).strip()
                if not ck:
                    continue
                if doc_type == "LiteratureNote" and has_raw_papers:
                    if not (vault_root / "raw" / "papers" / ck).is_dir():
                        report.diagnostics.append(
                            Diagnostic(
                                file=rel,
                                code="OKF-MISSING-RAW-SOURCE",
                                severity="error",
                                message=(
                                    f"LiteratureNote source '{ck}' missing in raw/papers/{ck}/."
                                ),
                                hint="Stage paper with 'research-kit sync-zotero' first.",
                            )
                        )
                elif doc_type == "BookChapter" and has_raw_books:
                    if not (vault_root / "raw" / "books" / ck).is_dir():
                        report.diagnostics.append(
                            Diagnostic(
                                file=rel,
                                code="OKF-MISSING-RAW-SOURCE",
                                severity="error",
                                message=f"BookChapter source '{ck}' missing in raw/books/{ck}/.",
                                hint="Stage book chapters under raw/books/ first.",
                            )
                        )
                elif (
                    doc_type in {"Concept", "Method", "Synthesis", "Computation"}
                    and (has_raw_papers or has_raw_books)
                    and not (vault_root / "raw" / "papers" / ck).is_dir()
                    and not (vault_root / "raw" / "books" / ck).is_dir()
                ):
                    report.diagnostics.append(
                        Diagnostic(
                            file=rel,
                            code="OKF-UNSTAGED-SOURCE",
                            severity="warning",
                            message=f"{doc_type} cites '{ck}' with no local raw/ capture.",
                            hint="Stage Zotero capture if citing a primary library item.",
                        )
                    )

        # Verify FigureResource assets and manifest SHA-256
        if doc_type == "FigureResource":
            for asset_key in ("vector_asset", "preview_asset", "reusable_script"):
                asset_rel = str(meta.get(asset_key) or "").strip()
                if asset_rel and not (vault_root / asset_rel).exists():
                    report.diagnostics.append(
                        Diagnostic(
                            file=rel,
                            code="OKF-MISSING-FIGURE-ASSET",
                            severity="error",
                            message=f"FigureResource {asset_key} missing: '{asset_rel}'.",
                            hint="Re-register figure via 'research-kit register-figure'.",
                        )
                    )
            fig_id = str(meta.get("fig_id") or path.stem)
            manifest_path = vault_root / "assets" / "figures" / fig_id / "manifest.yml"
            if (vault_root / "assets" / "figures").exists() and manifest_path.exists():
                m_data = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
                files_map = m_data.get("files") or {}
                sha_map = m_data.get("sha256") or {}
                for _fkey, fpath_rel in files_map.items():
                    fpath = vault_root / str(fpath_rel)
                    fname = fpath.name
                    expected_sha = sha_map.get(fname)
                    if not fpath.exists():
                        report.diagnostics.append(
                            Diagnostic(
                                file=rel,
                                code="OKF-MISSING-FIGURE-ASSET",
                                severity="error",
                                message=f"Manifest file missing: '{fpath_rel}'.",
                                hint="Re-register figure via 'research-kit register-figure'.",
                            )
                        )
                    elif expected_sha:
                        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
                        if actual_sha != expected_sha:
                            report.diagnostics.append(
                                Diagnostic(
                                    file=rel,
                                    code="OKF-FIGURE-MANIFEST-MISMATCH",
                                    severity="error",
                                    message=f"SHA-256 mismatch on '{fpath_rel}'.",
                                    hint="Re-run 'research-kit register-figure' after edits.",
                                )
                            )

        sup_target = meta.get("superseded_by")
        if sup_target:
            sup_str = str(sup_target).strip()
            superseded_targets[rel] = sup_str
            exists, _amb = _resolve_wikilink(sup_str, stem_to_rels, rel_no_ext)
            if not exists:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-BROKEN-SUPERSEDED",
                        severity="error",
                        message=f"superseded_by target '{sup_str}' does not exist.",
                        hint="Point superseded_by to an existing concept/method note stem or path.",
                    )
                )

        stale_raw = meta.get("stale_after")
        if stale_raw:
            try:
                stale_dt = dt.date.fromisoformat(str(stale_raw))
                if stale_dt <= check_date:
                    review_stale.append(f"{rel} (expired {stale_dt.isoformat()})")
                    report.diagnostics.append(
                        Diagnostic(
                            file=rel,
                            code="OKF-STALE-DATE",
                            severity="warning",
                            message=f"Page passed stale_after date ({stale_dt.isoformat()}).",
                            hint="Review page against current literature and refresh stale_after.",
                        )
                    )
            except ValueError:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-BAD-DATE",
                        severity="error",
                        message=f"Invalid stale_after date '{stale_raw}'.",
                        hint="Use ISO-8601 format YYYY-MM-DD.",
                    )
                )

        if (
            "contradiction" in [str(t).lower() for t in (meta.get("tags") or [])]
            or ("## Red Contradictions" in body and "_None_" not in body)
            or ("## Red —" in body)
        ):
            review_red_flags.append(rel)

    # Second pass: link integrity & superseded-link warnings (skipping code spans)
    for rel, (path, _meta, body) in parsed_pages.items():
        scan_body = _strip_code_spans(body)
        for m in _WIKILINK_RE.finditer(scan_body):
            target = m.group(1).strip()
            exists, ambiguous = _resolve_wikilink(target, stem_to_rels, rel_no_ext)
            if not exists:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-DEAD-WIKILINK",
                        severity="error",
                        message=f"Broken wikilink [[{target}]].",
                        hint="Link to an existing page in wiki/ or create the referenced concept.",
                    )
                )
            elif ambiguous:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-AMBIGUOUS-WIKILINK",
                        severity="warning",
                        message=f"Ambiguous wikilink [[{target}]] matches {ambiguous}.",
                        hint=f"Use a qualified path like [[{ambiguous[0]}]].",
                    )
                )
            else:
                for sup_rel, replacement in superseded_targets.items():
                    if Path(sup_rel).stem == target or sup_rel.removesuffix(".md") == target:
                        report.diagnostics.append(
                            Diagnostic(
                                file=rel,
                                code="OKF-LINK-TO-SUPERSEDED",
                                severity="warning",
                                message=f"Links to superseded page '{target}'.",
                                hint=f"Update link to '{replacement}'.",
                            )
                        )

        for m in _MDLINK_RE.finditer(scan_body):
            href = m.group(1).strip()
            if href.startswith(("http://", "https://", "mailto:", "xref:")):
                continue
            resolved = (path.parent / href).resolve()
            if not resolved.exists():
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-DEAD-LINK",
                        severity="error",
                        message=f"Broken relative markdown link '{href}'.",
                        hint="Verify the relative file path exists on disk.",
                    )
                )

    if write_review_queue:
        _write_review_queue(
            wiki_dir / "review-queue.md",
            check_date=check_date,
            unverified=review_unverified,
            figures=review_figures,
            stale=review_stale,
            trust_broken=review_trust_broken,
            red_flags=review_red_flags,
        )

    books_root = vault_root / books_sub
    if books_root.exists():
        for book_dir in sorted(p for p in books_root.iterdir() if p.is_dir()):
            if (book_dir / "book.yml").exists():
                b_rep = validate_book_capsule(book_dir, vault_root=vault_root)
                report.extend(b_rep.diagnostics)

    return report


def validate_book_capsule(
    book_dir: Path,
    *,
    vault_root: Path | None = None,
) -> ValidationReport:
    """Validate an extensible Book Capsule (`book.yml` + `chapters/*.md`)."""
    report = ValidationReport()
    resolved_vault = _infer_vault_root_for_book(book_dir, vault_root)
    base_root = resolved_vault or book_dir.parent.parent
    manifest_path = book_dir / "book.yml"
    rel_prefix = (
        book_dir.relative_to(base_root).as_posix()
        if book_dir.is_relative_to(base_root)
        else book_dir.name
    )

    if not manifest_path.exists():
        report.diagnostics.append(
            Diagnostic(
                file=f"{rel_prefix}/book.yml",
                code="BOOK-MISSING-MANIFEST",
                severity="error",
                message="Book capsule is missing required book.yml manifest.",
                hint="Initialize via 'research-kit init-book' or add book.yml.",
            )
        )
        return report

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    if not isinstance(manifest, dict) or not manifest.get("book_id") or not manifest.get("title"):
        report.diagnostics.append(
            Diagnostic(
                file=f"{rel_prefix}/book.yml",
                code="BOOK-INVALID-MANIFEST",
                severity="error",
                message="book.yml must define non-empty 'book_id' and 'title'.",
                hint="Add book_id and title keys to book.yml.",
            )
        )

    chapters_dir = book_dir / "chapters"
    if not chapters_dir.exists():
        return report

    stem_to_rels: dict[str, list[str]] = {}
    rel_no_ext: set[str] = set()
    if resolved_vault is not None:
        wiki_dir = resolved_vault / "wiki"
        for wp in _collect_wiki_markdown(wiki_dir):
            w_rel = _rel_posix(wp, wiki_dir)[:-3]
            rel_no_ext.add(w_rel)
            stem_to_rels.setdefault(wp.stem, []).append(w_rel)
        rel_no_ext.update(_collect_books_rel_paths(resolved_vault, _books_subdir(resolved_vault)))

    for cp in sorted(chapters_dir.glob("*.md")):
        if not cp.is_file():
            continue
        c_stem_rel = f"chapters/{cp.stem}"
        rel_no_ext.add(c_stem_rel)
        if cp.is_relative_to(base_root):
            rel_no_ext.add(cp.relative_to(base_root).with_suffix("").as_posix())
        if cp.name != "index.md" or "index" not in stem_to_rels:
            stem_to_rels.setdefault(cp.stem, []).append(c_stem_rel)

    for md_path in sorted(chapters_dir.glob("*.md")):
        if not md_path.is_file() or md_path.name in EXEMPT_FILENAMES:
            continue
        rel = (
            md_path.relative_to(base_root).as_posix()
            if md_path.is_relative_to(base_root)
            else md_path.name
        )
        meta, body, err = read_markdown_with_frontmatter(md_path)
        if err:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-YAML-ERROR",
                    severity="error",
                    message=err,
                    hint="Fix YAML frontmatter syntax.",
                )
            )
            continue
        if meta is None:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-MISSING-FRONTMATTER",
                    severity="error",
                    message="Book chapter card is missing YAML frontmatter.",
                    hint="Add leading --- frontmatter with type: BookChapter and trust_tier.",
                )
            )
            continue

        doc_type = str(meta.get("type") or "")
        if doc_type not in OKF_ALLOWED_TYPES:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-INVALID-TYPE",
                    severity="error",
                    message=f"Invalid or missing OKF 'type': {meta.get('type')!r}.",
                    hint="Set 'type: BookChapter' (or 'BundleIndex' for chapters/index.md).",
                )
            )

        trust = str(meta.get("trust_tier") or "")
        if trust not in OKF_ALLOWED_TRUST_TIERS:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="OKF-INVALID-TRUST",
                    severity="error",
                    message=f"Invalid or missing trust_tier: {trust!r}.",
                    hint=(
                        "Set trust_tier to 'unverified', 'machine-confirmed', or 'human-reviewed'."
                    ),
                )
            )
        elif trust == "human-reviewed":
            verified_by = str(meta.get("verified_by", ""))
            verified_hash = str(meta.get("verified_hash", ""))
            if not verified_by.startswith("human:") or len(verified_by) <= 6:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-FORGED-TRUST",
                        severity="error",
                        message="trust_tier 'human-reviewed' requires verified_by: human:<id>.",
                        hint="Run 'research-kit promote-trust <file> --human <id>'.",
                    )
                )
            elif verified_hash != compute_body_hash(body):
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-TRUST-STALE",
                        severity="error",
                        message="Body changed after human verification (verified_hash mismatch).",
                        hint="Downgrade trust_tier to 'unverified' or re-run promote-trust.",
                    )
                )

        scan_body = _strip_code_spans(body)
        for m in _WIKILINK_RE.finditer(scan_body):
            target = m.group(1).strip()
            exists, ambiguous = _resolve_wikilink(target, stem_to_rels, rel_no_ext)
            if not exists:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-DEAD-WIKILINK",
                        severity="error",
                        message=f"Broken wikilink [[{target}]].",
                        hint="Link to an existing page in wiki/ or this Book Capsule's chapters/.",
                    )
                )
            elif ambiguous:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-AMBIGUOUS-WIKILINK",
                        severity="warning",
                        message=f"Ambiguous wikilink [[{target}]] matches {ambiguous}.",
                        hint=f"Use a qualified path like [[{ambiguous[0]}]].",
                    )
                )

        for m in _MDLINK_RE.finditer(scan_body):
            href = m.group(1).strip()
            if href.startswith(("http://", "https://", "mailto:", "xref:")):
                continue
            resolved = (md_path.parent / href).resolve()
            if not resolved.exists():
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="OKF-DEAD-LINK",
                        severity="error",
                        message=f"Broken relative markdown link '{href}'.",
                        hint="Verify the relative file path exists inside the book capsule.",
                    )
                )

    return report


def _write_review_queue(
    queue_path: Path,
    *,
    check_date: dt.date,
    unverified: list[str],
    figures: list[str],
    stale: list[str],
    trust_broken: list[str],
    red_flags: list[str],
) -> None:
    def _fmt(items: list[str]) -> str:
        return "\n".join(f"- {x}" for x in items) if items else "- _None_"

    content = "\n".join(
        [
            f"# Human Review Queue (Generated {check_date.isoformat()})",
            "",
            "High-signal items requiring researcher judgment (No AI Slop triage).",
            "",
            "## Trust-Downgraded / Integrity Errors",
            _fmt(trust_broken),
            "",
            "## Red-Highlight Contradictions & Skepticism",
            _fmt(red_flags),
            "",
            "## Pending Verification (`unverified` / `machine-confirmed`)",
            _fmt(unverified),
            "",
            "## Expired `stale_after` Knowledge",
            _fmt(stale),
            "",
            "## Auto-Confirmed Figure Resources",
            _fmt(figures),
            "",
        ]
    )
    write_utf8_lf(queue_path, content)
