"""Four-Route Retrieval Discipline: Exact, Graph, SQLite FTS5 BM25, and optional qmd."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
from dataclasses import dataclass
from pathlib import Path

from research_kit.config import ResearchOSConfig
from research_kit.frontmatter import read_markdown_with_frontmatter
from research_kit.validators.validate_okf import EXEMPT_FILENAMES

_WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")


@dataclass(frozen=True, slots=True)
class SearchHit:
    """Single search result returned across retrieval routes."""

    path: str
    title: str
    doc_type: str
    trust_tier: str
    score: float
    snippet: str


def build_fts_index(vault_root: Path) -> int:
    """Build or incrementally update `.cache/research_fts.sqlite` over `wiki/**/*.md`."""
    wiki_dir = vault_root / "wiki"
    cache_dir = vault_root / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    db_path = cache_dir / "research_fts.sqlite"

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS docs_meta (
                path TEXT PRIMARY KEY,
                sha256 TEXT NOT NULL,
                title TEXT NOT NULL,
                doc_type TEXT NOT NULL,
                trust_tier TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
                path UNINDEXED,
                title,
                tags,
                sources,
                body,
                tokenize='porter unicode61'
            )
            """
        )

        existing = {
            row[0]: row[1] for row in conn.execute("SELECT path, sha256 FROM docs_meta").fetchall()
        }
        seen: set[str] = set()
        indexed_count = 0

        candidate_files: list[Path] = []
        if wiki_dir.exists():
            candidate_files.extend(sorted(wiki_dir.rglob("*.md")))
        books_sub = (
            ResearchOSConfig.load_for_vault(vault_root)
            .books_dir.replace("\\", "/")
            .strip()
            .strip("/")
            or "books"
        )
        books_dir = vault_root / books_sub
        if books_dir.exists():
            candidate_files.extend(sorted(books_dir.glob("*/chapters/*.md")))

        for md_path in candidate_files:
            if (
                not md_path.is_file()
                or md_path.name in EXEMPT_FILENAMES
                or md_path.parent.name == "logs"
            ):
                continue
            rel = md_path.relative_to(vault_root).as_posix()
            seen.add(rel)
            raw_bytes = md_path.read_bytes()
            sha = hashlib.sha256(raw_bytes).hexdigest()
            if existing.get(rel) == sha:
                continue

            meta, body, err = read_markdown_with_frontmatter(md_path)
            if err or meta is None:
                title = md_path.stem
                doc_type = "Unknown"
                trust = "unverified"
                tags = ""
                sources = ""
            else:
                title = str(meta.get("title") or md_path.stem)
                doc_type = str(meta.get("type") or "Unknown")
                trust = str(meta.get("trust_tier") or "unverified")
                tags = " ".join(str(t) for t in (meta.get("tags") or []))
                sources = " ".join(str(s) for s in (meta.get("sources") or []))

            conn.execute("DELETE FROM docs_fts WHERE path = ?", (rel,))
            conn.execute("DELETE FROM docs_meta WHERE path = ?", (rel,))
            conn.execute(
                "INSERT INTO docs_meta(path, sha256, title, doc_type, trust_tier) "
                "VALUES (?, ?, ?, ?, ?)",
                (rel, sha, title, doc_type, trust),
            )
            conn.execute(
                "INSERT INTO docs_fts(path, title, tags, sources, body) VALUES (?, ?, ?, ?, ?)",
                (rel, title, tags, sources, body),
            )
            indexed_count += 1

        for stale_rel in set(existing) - seen:
            conn.execute("DELETE FROM docs_fts WHERE path = ?", (stale_rel,))
            conn.execute("DELETE FROM docs_meta WHERE path = ?", (stale_rel,))

        conn.commit()
        return indexed_count
    finally:
        conn.close()


def _run_fts_query(conn: sqlite3.Connection, fts_expr: str, limit: int) -> list[SearchHit]:
    rows = conn.execute(
        """
        SELECT
            f.path,
            m.title,
            m.doc_type,
            m.trust_tier,
            bm25(docs_fts) AS rank,
            snippet(docs_fts, 4, '[', ']', '...', 18) AS snip
        FROM docs_fts f
        JOIN docs_meta m ON m.path = f.path
        WHERE docs_fts MATCH ?
        ORDER BY rank
        LIMIT ?
        """,
        (fts_expr, limit),
    ).fetchall()
    return [
        SearchHit(
            path=str(r[0]),
            title=str(r[1]),
            doc_type=str(r[2]),
            trust_tier=str(r[3]),
            score=float(-r[4]),
            snippet=str(r[5]).replace("\n", " "),
        )
        for r in rows
    ]


def fts_search(vault_root: Path, query: str, *, limit: int = 10) -> list[SearchHit]:
    """Run local SQLite FTS5 BM25 search (AND precision first, OR fallback if empty)."""
    db_path = vault_root / ".cache" / "research_fts.sqlite"
    if not db_path.exists():
        build_fts_index(vault_root)

    tokens = re.findall(r"[A-Za-z0-9_-]+", query)
    if not tokens:
        return []

    conn = sqlite3.connect(str(db_path))
    try:
        and_expr = " AND ".join(f'"{t}"' for t in tokens)
        hits = _run_fts_query(conn, and_expr, limit)
        if not hits and len(tokens) > 1:
            or_expr = " OR ".join(f'"{t}"' for t in tokens)
            hits = _run_fts_query(conn, or_expr, limit)
        return hits
    finally:
        conn.close()


def exact_lookup(vault_root: Path, token: str) -> list[SearchHit]:
    """Route 1: Exact filename, citekey, or symbol substring lookup across wiki/ and books/."""
    wiki_dir = vault_root / "wiki"
    books_sub = (
        ResearchOSConfig.load_for_vault(vault_root).books_dir.replace("\\", "/").strip().strip("/")
        or "books"
    )
    books_dir = vault_root / books_sub
    hits: list[SearchHit] = []
    needle = token.lower()
    candidates: list[Path] = []
    if wiki_dir.exists():
        candidates.extend(sorted(wiki_dir.rglob("*.md")))
    if books_dir.exists():
        candidates.extend(sorted(books_dir.glob("*/chapters/*.md")))
    for md_path in candidates:
        if (
            not md_path.is_file()
            or md_path.name in EXEMPT_FILENAMES
            or md_path.parent.name == "logs"
        ):
            continue
        rel = md_path.relative_to(vault_root).as_posix()
        text = md_path.read_text(encoding="utf-8")
        if needle in rel.lower() or needle in text.lower():
            meta, _body, _err = read_markdown_with_frontmatter(md_path)
            title = str((meta or {}).get("title") or md_path.stem)
            doc_type = str((meta or {}).get("type") or "Markdown")
            trust = str((meta or {}).get("trust_tier") or "unverified")
            hits.append(
                SearchHit(
                    path=rel,
                    title=title,
                    doc_type=doc_type,
                    trust_tier=trust,
                    score=1.0,
                    snippet=f"Exact match for '{token}'",
                )
            )
    return hits


def graph_neighbors(vault_root: Path, target_stem_or_rel: str) -> dict[str, list[str]]:
    """Route 2: Return outbound wikilinks and inbound backlinks for a wiki page."""
    wiki_dir = vault_root / "wiki"
    target_stem = Path(target_stem_or_rel).stem
    outbound: list[str] = []
    inbound: list[str] = []

    for md_path in sorted(wiki_dir.rglob("*.md")):
        if (
            not md_path.is_file()
            or md_path.name in EXEMPT_FILENAMES
            or md_path.parent.name == "logs"
        ):
            continue
        rel = md_path.relative_to(vault_root).as_posix()
        text = md_path.read_text(encoding="utf-8")
        links = [m.group(1).strip() for m in _WIKILINK_RE.finditer(text)]
        if md_path.stem == target_stem or rel == target_stem_or_rel:
            outbound.extend(links)
        elif any(Path(lk).stem == target_stem for lk in links):
            inbound.append(rel)

    return {"outbound": sorted(set(outbound)), "inbound": sorted(set(inbound))}


def qmd_search_or_fallback(
    vault_root: Path,
    query: str,
    *,
    collection: str = "wiki",
    mode: str = "bm25",
    limit: int = 10,
) -> list[SearchHit]:
    """Route 3/4: Use `qmd` CLI if installed, falling back seamlessly to SQLite FTS5."""
    qmd_bin = shutil.which("qmd")
    if qmd_bin:
        subcmd = "query" if mode == "hybrid" else "search"
        proc = subprocess.run(
            [qmd_bin, subcmd, query, "-c", collection, "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            try:
                raw_items = json.loads(proc.stdout)
                if isinstance(raw_items, list) and raw_items:
                    parsed: list[SearchHit] = []
                    for item in raw_items[:limit]:
                        if not isinstance(item, dict):
                            continue
                        path_str = str(item.get("file") or item.get("path") or "")
                        parsed.append(
                            SearchHit(
                                path=path_str,
                                title=str(item.get("title") or Path(path_str).stem),
                                doc_type=str(item.get("type") or "qmd"),
                                trust_tier=str(item.get("trust_tier") or "unknown"),
                                score=float(item.get("score") or 0.0),
                                snippet=str(item.get("snippet") or "")[:160].replace("\n", " "),
                            )
                        )
                    if parsed:
                        return parsed
            except (json.JSONDecodeError, TypeError, ValueError):
                pass

    if mode == "hybrid":
        try:
            from fastembed import TextEmbedding

            candidates = fts_search(vault_root, query, limit=max(limit * 3, 15))
            if not candidates:
                return []
            embedder = TextEmbedding(providers=["CPUExecutionProvider"])
            texts = [query] + [f"{c.title}\n{c.snippet}" for c in candidates]
            vecs = list(embedder.embed(texts))
            q_vec = vecs[0]
            scored: list[tuple[float, SearchHit]] = []
            for hit, d_vec in zip(candidates, vecs[1:], strict=True):
                dot = float(sum(float(a) * float(b) for a, b in zip(q_vec, d_vec, strict=True)))
                scored.append((dot, hit))
            scored.sort(key=lambda pair: pair[0], reverse=True)
            return [
                SearchHit(
                    path=h.path,
                    title=h.title,
                    doc_type=h.doc_type,
                    trust_tier=h.trust_tier,
                    score=s,
                    snippet=h.snippet,
                )
                for s, h in scored[:limit]
            ]
        except Exception:
            pass

    return fts_search(vault_root, query, limit=limit)
