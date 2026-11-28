"""Unified, extensible Book Capsule (`<vault>/books/<book-id>/`) pipeline."""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import pymupdf
import pymupdf4llm
import yaml
from bs4 import BeautifulSoup
from ebooklib import ITEM_DOCUMENT, epub

from research_kit.frontmatter import dump_frontmatter, write_utf8_lf

_CHAPTER_HEADING_RE = re.compile(r"^(?:Chapter|CHAPTER|Part)\s+\d+[:.\s-]*.*$")
_MATH_SYM_RE = re.compile(r"(\$\$|\\\[|\\frac|\\sum|\\int|∑|∫|∂|∇)")


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:48] or "chapter"


def _maybe_native_vlm_ocr(doc: Any, page_indices: list[int]) -> str:
    """Optional in-process OCR enrichment using RapidOCR when ocr_backend='native-vlm'."""
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        return ""

    engine = RapidOCR()
    chunks: list[str] = []
    for pidx in page_indices:
        pix = doc[pidx].get_pixmap(dpi=200)
        res, _ = engine(pix.tobytes("png"))
        if res:
            lines = [str(item[1]) for item in res if len(item) >= 2]
            if lines:
                chunks.append(f"### OCR Page {pidx + 1}\n\n" + "\n".join(lines))
    return "\n\n".join(chunks)


def _split_pdf_book(
    pdf_path: Path,
    chapters_raw_dir: Path,
    *,
    ocr_backend: str = "pymupdf4llm",
) -> list[dict[str, Any]]:
    doc: Any = pymupdf.open(str(pdf_path))  # type: ignore[no-untyped-call]
    try:
        total_pages = len(doc)
        raw_toc: list[list[Any]] = doc.get_toc() or []
        spans: list[tuple[str, int, int]] = []

        if raw_toc:
            min_level = min(int(entry[0]) for entry in raw_toc)
            top_entries = [entry for entry in raw_toc if int(entry[0]) == min_level]
            for idx, entry in enumerate(top_entries):
                title = str(entry[1]).strip() or f"Chapter {idx + 1}"
                start_p = max(1, int(entry[2]))
                if idx + 1 < len(top_entries):
                    next_p = max(start_p, int(top_entries[idx + 1][2]) - 1)
                else:
                    next_p = total_pages
                spans.append((title, start_p, min(total_pages, next_p)))
        else:
            # Scan page headings for Chapter markers if PDF has no outline bookmarks
            starts: list[tuple[str, int]] = []
            for pidx in range(total_pages):
                text = str(doc[pidx].get_text("text"))
                for line in text.splitlines():
                    stripped = line.strip()
                    if _CHAPTER_HEADING_RE.match(stripped):
                        starts.append((stripped, pidx + 1))
                        break
            if starts:
                for idx, (title, start_p) in enumerate(starts):
                    end_p = starts[idx + 1][1] - 1 if idx + 1 < len(starts) else total_pages
                    spans.append((title, start_p, max(start_p, end_p)))
            else:
                spans.append(("Full Text", 1, total_pages))

        toc_records: list[dict[str, Any]] = []
        for idx, (ch_title, start_p, end_p) in enumerate(spans, start=1):
            page_indices = list(range(start_p - 1, end_p))
            md_text = str(pymupdf4llm.to_markdown(str(pdf_path), pages=page_indices)).strip()
            if ocr_backend == "native-vlm" and len(md_text) < 40:
                ocr_extra = _maybe_native_vlm_ocr(doc, page_indices)
                if ocr_extra:
                    md_text = (md_text + "\n\n" + ocr_extra).strip()

            fname = f"ch{idx:02d}_{_slugify(ch_title)}.md"
            header = f"# {ch_title} (pp. {start_p}–{end_p})\n\n"
            write_utf8_lf(chapters_raw_dir / fname, header + md_text + "\n")

            words = len(re.findall(r"\S+", md_text))
            eq_hits = len(_MATH_SYM_RE.findall(md_text))
            toc_records.append(
                {
                    "index": idx,
                    "title": ch_title,
                    "file": f"chapters_raw/{fname}",
                    "pages": f"{start_p}-{end_p}",
                    "words": words,
                    "math_markers": eq_hits,
                }
            )
        return toc_records
    finally:
        doc.close()


def _split_epub_book(epub_path: Path, chapters_raw_dir: Path) -> list[dict[str, Any]]:
    book = epub.read_epub(str(epub_path))
    toc_records: list[dict[str, Any]] = []
    idx = 0

    for item in book.get_items_of_type(ITEM_DOCUMENT):
        soup = BeautifulSoup(item.get_content(), "html.parser")
        heading_tag = soup.find(["h1", "h2", "title"])
        ch_title = heading_tag.get_text(" ", strip=True) if heading_tag else item.get_name()
        text_parts: list[str] = []
        for el in soup.find_all(["h1", "h2", "h3", "p", "li", "pre"]):
            txt = el.get_text(" ", strip=True)
            if not txt:
                continue
            if el.name == "h1":
                text_parts.append(f"# {txt}")
            elif el.name == "h2":
                text_parts.append(f"## {txt}")
            elif el.name == "h3":
                text_parts.append(f"### {txt}")
            elif el.name == "li":
                text_parts.append(f"- {txt}")
            else:
                text_parts.append(txt)
        body = "\n\n".join(text_parts).strip()
        if not body:
            continue

        idx += 1
        fname = f"ch{idx:02d}_{_slugify(ch_title)}.md"
        write_utf8_lf(chapters_raw_dir / fname, body + "\n")
        toc_records.append(
            {
                "index": idx,
                "title": ch_title,
                "file": f"chapters_raw/{fname}",
                "pages": f"spine-{idx}",
                "words": len(re.findall(r"\S+", body)),
                "math_markers": len(_MATH_SYM_RE.findall(body)),
            }
        )
    return toc_records


def split_book_source(book_dir: Path, *, ocr_backend: str = "pymupdf4llm") -> dict[str, Any]:
    """Deterministically split `source/book.pdf` or `.epub` into `chapters_raw/` + `book-map.md`."""
    source_dir = book_dir / "source"
    chapters_raw_dir = source_dir / "chapters_raw"
    chapters_raw_dir.mkdir(parents=True, exist_ok=True)

    pdf_path = source_dir / "book.pdf"
    epub_path = source_dir / "book.epub"
    if pdf_path.exists():
        records = _split_pdf_book(pdf_path, chapters_raw_dir, ocr_backend=ocr_backend)
        source_kind = "pdf"
    elif epub_path.exists():
        records = _split_epub_book(epub_path, chapters_raw_dir)
        source_kind = "epub"
    else:
        raise FileNotFoundError(f"No source/book.pdf or source/book.epub found in {book_dir}")

    toc_path = source_dir / "toc.json"
    write_utf8_lf(toc_path, json.dumps(records, indent=2) + "\n")

    map_lines = [
        f"# Book Map (`{book_dir.name}`, source: `{source_kind}`)",
        "",
        "| # | Title | Span | Words | Math Markers | Raw File |",
        "| :--- | :--- | :--- | ---: | ---: | :--- |",
    ]
    for r in records:
        safe_title = str(r["title"]).replace("|", "/")
        map_lines.append(
            f"| {r['index']} | {safe_title} | `{r['pages']}` | {r['words']} | "
            f"{r['math_markers']} | `{r['file']}` |"
        )
    map_lines.append("")
    map_path = source_dir / "book-map.md"
    write_utf8_lf(map_path, "\n".join(map_lines))

    return {"chapters": len(records), "toc": toc_path, "book_map": map_path}


def sync_book_companion_repo(book_dir: Path, *, github_url: str = "") -> str:
    """Clone or fetch the book's companion GitHub repo into `companion-repo/` and pin SHA."""
    manifest_path = book_dir / "book.yml"
    meta: dict[str, Any] = {}
    if manifest_path.exists():
        loaded = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
        if isinstance(loaded, dict):
            meta = {str(k): v for k, v in loaded.items()}

    url = github_url.strip() or str(meta.get("github_url") or "").strip()
    if not url:
        raise ValueError("github_url is required either via --github or book.yml.")

    repo_dir = book_dir / "companion-repo"
    if not repo_dir.exists():
        proc = subprocess.run(
            ["git", "clone", "--depth", "1", url, str(repo_dir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git clone failed: {proc.stderr or proc.stdout}")
    else:
        if github_url.strip():
            remote_proc = subprocess.run(
                ["git", "-C", str(repo_dir), "remote", "set-url", "origin", url],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            if remote_proc.returncode != 0:
                raise RuntimeError(
                    f"git remote set-url failed: {remote_proc.stderr or remote_proc.stdout}"
                )
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "fetch", "--depth", "1", "origin"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git fetch failed: {proc.stderr or proc.stdout}")
        reset_proc = subprocess.run(
            ["git", "-C", str(repo_dir), "reset", "--hard", "FETCH_HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if reset_proc.returncode != 0:
            raise RuntimeError(f"git reset failed: {reset_proc.stderr or reset_proc.stdout}")

    sha_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    sha = sha_proc.stdout.strip()
    meta["github_url"] = url
    meta["pinned_commit"] = sha
    write_utf8_lf(manifest_path, yaml.safe_dump(meta, sort_keys=False))
    return sha


def init_book_capsule(
    vault_root: Path,
    *,
    book_id: str,
    title: str,
    citekey: str = "",
    source_file: Path | None = None,
    github_url: str = "",
    clone_repo: bool = False,
    with_sqlite: bool = False,
    ocr_backend: str = "pymupdf4llm",
    books_subdir: str = "books",
) -> Path:
    """Create a self-contained, extensible Book Capsule under `<vault_root>/books/<book-id>/`."""
    clean_id = re.sub(r"[^a-z0-9_-]+", "-", book_id.strip().lower()).strip("-")
    if not clean_id:
        raise ValueError("book_id must contain alphanumeric characters.")

    book_dir = vault_root / books_subdir / clean_id
    source_dir = book_dir / "source"
    chapters_dir = book_dir / "chapters"
    code_dir = book_dir / "code"
    data_dir = book_dir / "data"
    for d in (source_dir / "chapters_raw", chapters_dir, code_dir, data_dir):
        d.mkdir(parents=True, exist_ok=True)

    write_utf8_lf(
        book_dir / ".gitignore",
        "\n".join(
            [
                "source/*.pdf",
                "source/*.epub",
                "companion-repo/",
                "data/*.sqlite*",
                "data/*.duckdb*",
                ".pixi/",
                "__pycache__/",
                "",
            ]
        ),
    )

    rel_source = ""
    if source_file is not None:
        if not source_file.exists():
            raise FileNotFoundError(f"Source file not found: {source_file}")
        ext = source_file.suffix.lower()
        if ext not in {".pdf", ".epub"}:
            raise ValueError(f"Book source must be .pdf or .epub, got: {ext}")
        dest_src = source_dir / f"book{ext}"
        if source_file.resolve() != dest_src.resolve():
            shutil.copy2(source_file, dest_src)
        rel_source = f"source/book{ext}"

    databases: list[str] = []
    if with_sqlite:
        schema_sql = (
            "CREATE TABLE IF NOT EXISTS book_entries (\n"
            "    key TEXT PRIMARY KEY,\n"
            "    chapter TEXT NOT NULL,\n"
            "    summary TEXT NOT NULL\n"
            ");\n"
        )
        write_utf8_lf(data_dir / "schema.sql", schema_sql)
        db_path = data_dir / "book_context.sqlite"
        conn = sqlite3.connect(str(db_path))
        try:
            conn.executescript(schema_sql)
            conn.commit()
        finally:
            conn.close()
        databases.append("data/book_context.sqlite")

    write_utf8_lf(
        data_dir / "README.md",
        f"# Data & Context Databases for `{clean_id}`\n\n"
        "Place book-specific SQLite, DuckDB, Parquet, or CSV resources here.\n",
    )

    write_utf8_lf(
        code_dir / "addon_lab.py",
        "\n".join(
            [
                f'"""Reactive Marimo add-on lab for {title}."""',
                "",
                "from __future__ import annotations",
                "",
                "import marimo",
                "",
                'app = marimo.App(width="medium")',
                "",
                "",
                "@app.cell",
                "def _() -> int:",
                "    return 1",
                "",
                "",
                'if __name__ == "__main__":',
                "    app.run()",
                "",
            ]
        ),
    )
    write_utf8_lf(
        code_dir / "test_book.py",
        "\n".join(
            [
                f'"""Invariant tests for book capsule {clean_id}."""',
                "",
                "from pathlib import Path",
                "",
                "",
                "def test_book_manifest_present() -> None:",
                "    book_root = Path(__file__).resolve().parent.parent",
                "    assert (book_root / 'book.yml').exists()",
                "",
            ]
        ),
    )

    idx_meta = {
        "type": "BundleIndex",
        "okf_version": "0.3",
        "title": f"Book: {title}",
        "description": f"Chapter explanations and extensible code/data capsule for {title}.",
        "license": "Apache-2.0",
        "trust_tier": "machine-confirmed",
    }
    write_utf8_lf(
        chapters_dir / "index.md",
        dump_frontmatter(
            idx_meta,
            f"# {title}\n\n"
            f"- Manifest: `../book.yml`\n"
            f"- Chapter map: `../source/book-map.md`\n"
            f"- Add-on lab: `../code/addon_lab.py`\n",
        ),
    )

    manifest: dict[str, Any] = {
        "book_id": clean_id,
        "title": title,
        "citekey": citekey.strip() or clean_id,
        "source_file": rel_source,
        "github_url": github_url.strip(),
        "pinned_commit": "",
        "ocr_backend": ocr_backend,
        "extensions": {
            "databases": databases,
            "custom_dirs": ["code", "data"],
        },
    }
    write_utf8_lf(book_dir / "book.yml", yaml.safe_dump(manifest, sort_keys=False))

    if rel_source:
        split_book_source(book_dir, ocr_backend=ocr_backend)
    if github_url.strip() and clone_repo:
        sync_book_companion_repo(book_dir, github_url=github_url)

    return book_dir
