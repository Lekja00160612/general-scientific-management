"""Deterministic Zotero 10 Local API / BBT JSON sync into immutable raw/papers/."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import httpx
import pymupdf
import pymupdf4llm

from research_kit.frontmatter import write_utf8_lf

# Unified 6-color highlight grammar (Zotero 10 <-> ZotLit v2 <-> Obsidian 1.14)
HIGHLIGHT_GRAMMAR: dict[str, tuple[str, str]] = {
    "yellow": ("Yellow", "Core Claims & Findings"),
    "green": ("Green", "Methods, Equations & Datasets"),
    "blue": ("Blue", "Key Definitions & Notation"),
    "orange": ("Orange", "Confusion, Skepticism & Check-Later"),
    "red": ("Red", "Contradictions & Methodological Flaws"),
    "purple": ("Purple", "Personal Ideas & Verbatim Quotes"),
    "magenta": ("Purple", "Personal Ideas & Verbatim Quotes"),
}

_HEX_COLOR_MAP: dict[str, str] = {
    "#ffd400": "yellow",
    "#ff6666": "red",
    "#5fb236": "green",
    "#2ea8e5": "blue",
    "#a28ae5": "purple",
    "#e56eee": "magenta",
    "#f19837": "orange",
    "#aaaaaa": "yellow",
}

_CITEKEY_EXTRA_RE = re.compile(r"Citation Key:\s*([A-Za-z0-9_.:-]+)", re.IGNORECASE)
_MATH_LINE_RE = re.compile(r"(\$\$|\\\[|\\begin\{equation\}|\\frac|\\sum|\\int|∑|∫|∂|∇)")
_INBOX_LINE_RE = re.compile(r"^- `([^`]+)` .*$")


@dataclass(slots=True)
class SyncSummary:
    """Result summary for a deterministic Zotero sync pass."""

    staged_citekeys: list[str]
    skipped_unchanged: list[str]
    extracted_figures: int
    offline_missing_pdfs: list[str] = field(default_factory=list)


def map_highlight_color(raw_color: str | None) -> tuple[str, str]:
    """Map Zotero hex or named color to canonical 6-color grammar bucket."""
    if not raw_color:
        return HIGHLIGHT_GRAMMAR["yellow"]
    norm = raw_color.strip().lower()
    if norm in HIGHLIGHT_GRAMMAR:
        return HIGHLIGHT_GRAMMAR[norm]
    if norm in _HEX_COLOR_MAP:
        return HIGHLIGHT_GRAMMAR[_HEX_COLOR_MAP[norm]]
    if norm.startswith("#") and len(norm) == 7:
        r = int(norm[1:3], 16)
        g = int(norm[3:5], 16)
        b = int(norm[5:7], 16)
        if r > 200 and g > 180 and b < 100:
            return HIGHLIGHT_GRAMMAR["yellow"]
        if r > 200 and g < 130 and b < 130:
            return HIGHLIGHT_GRAMMAR["red"]
        if g > 150 and r < 140:
            return HIGHLIGHT_GRAMMAR["green"]
        if b > 180 and r < 120:
            return HIGHLIGHT_GRAMMAR["blue"]
        if r > 200 and 110 <= g <= 180:
            return HIGHLIGHT_GRAMMAR["orange"]
        if r > 140 and b > 180:
            return HIGHLIGHT_GRAMMAR["purple"]
    return HIGHLIGHT_GRAMMAR["yellow"]


def resolve_citekey(item: dict[str, Any]) -> str:
    """Resolve Zotero 10 native citationKey, BBT extra field, or deterministic fallback."""
    data = item.get("data", item)
    if data.get("citationKey"):
        return re.sub(r"[^A-Za-z0-9_.-]+", "", str(data["citationKey"]))
    extra = str(data.get("extra", ""))
    m = _CITEKEY_EXTRA_RE.search(extra)
    if m:
        return m.group(1)

    creators = data.get("creators") or []
    first_author = "anon"
    if creators and isinstance(creators, list):
        c0 = creators[0]
        last = str(c0.get("lastName") or c0.get("name") or "anon")
        first_author = re.sub(r"[^a-z0-9]+", "", last.lower()) or "anon"

    title = str(data.get("title", "untitled"))
    stop_words = {"the", "a", "an", "of"}
    words = [w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in stop_words]
    short_title = "".join(words[:2]) or "work"
    date_str = str(data.get("date", ""))
    year_m = re.search(r"(19|20)\d{2}", date_str)
    year = year_m.group(0) if year_m else "nd"
    return f"{first_author}{short_title}{year}"


def _parse_file_uri_to_path(raw_path: str) -> Path:
    parsed = urlparse(raw_path)
    decoded = unquote(parsed.path)
    if parsed.netloc and parsed.netloc.lower() != "localhost":
        return Path(f"//{parsed.netloc}{decoded}")
    if len(decoded) > 2 and decoded[0] == "/" and decoded[2] == ":":
        decoded = decoded[1:]
    return Path(decoded)


def _resolve_local_pdf_path(
    raw_path: str | None,
    *,
    zotero_storage_dir: Path | None = None,
    attachment_key: str = "",
) -> Path | None:
    if not raw_path:
        return None
    if raw_path.startswith(("http://", "https://")):
        return None
    if raw_path.startswith("storage:"):
        filename = raw_path.split(":", 1)[1].strip()
        if not filename or not attachment_key:
            return None
        storage_root = zotero_storage_dir or (Path.home() / "Zotero" / "storage")
        candidate = storage_root / attachment_key / filename
        try:
            return candidate if candidate.exists() else None
        except OSError:
            return None
    candidate = (
        _parse_file_uri_to_path(raw_path) if raw_path.startswith("file://") else Path(raw_path)
    )
    try:
        return candidate if candidate.exists() else None
    except OSError:
        return None


def _render_bibtex(citekey: str, data: dict[str, Any]) -> str:
    item_type = str(data.get("itemType", "article"))
    bib_type = {
        "journalArticle": "article",
        "conferencePaper": "inproceedings",
        "book": "book",
        "bookSection": "incollection",
        "preprint": "misc",
        "report": "techreport",
    }.get(item_type, "misc")

    creators = data.get("creators") or []
    authors = " and ".join(
        f"{c.get('lastName', '')}, {c.get('firstName', '')}".strip(", ")
        if c.get("lastName")
        else str(c.get("name", ""))
        for c in creators
    )
    year_m = re.search(r"(19|20)\d{2}", str(data.get("date", "")))
    year = year_m.group(0) if year_m else ""
    fields = [
        ("title", str(data.get("title", ""))),
        ("author", authors),
        ("year", year),
        ("journaltitle", str(data.get("publicationTitle", ""))),
        ("doi", str(data.get("DOI", ""))),
        ("url", str(data.get("url", ""))),
    ]
    lines = [f"@{bib_type}{{{citekey},"]
    for k, v in fields:
        if v:
            safe_v = v.replace("{", "").replace("}", "")
            lines.append(f"  {k} = {{{safe_v}}},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _render_annotations_md(citekey: str, annotations: list[dict[str, Any]]) -> str:
    buckets: dict[str, list[str]] = {}
    for ann in annotations:
        adata = ann.get("data", ann)
        if adata.get("itemType") not in {None, "annotation"}:
            continue
        color_label, meaning = map_highlight_color(str(adata.get("annotationColor", "yellow")))
        heading = f"{color_label} — {meaning}"
        text = str(adata.get("annotationText", "")).strip()
        comment = str(adata.get("annotationComment", "")).strip()
        page = str(adata.get("annotationPageLabel", "")).strip()
        loc = f" (p. {page})" if page else ""
        entry = f'> "{text}"{loc}' if text else f"> _[Region/Ink annotation{loc}]_"
        if comment:
            entry += f"\n> **Note:** {comment}"
        buckets.setdefault(heading, []).append(entry)

    lines = [f"# Zotero Annotations: `{citekey}`", ""]
    if not buckets:
        lines.append("_No annotations recorded._")
        return "\n".join(lines) + "\n"

    for heading, entries in buckets.items():
        lines.append(f"## {heading}")
        lines.append("")
        for e in entries:
            lines.append(e)
            lines.append("")
    return "\n".join(lines)


def _extract_pdf_fulltext_and_figures(
    pdf_path: Path,
    out_dir: Path,
    *,
    extract_figures: bool = True,
    min_img_px: int = 150,
) -> tuple[str, bool, list[dict[str, Any]]]:
    """Run zero-token PyMuPDF4LLM extraction and optional figure image extraction."""
    md_text = str(pymupdf4llm.to_markdown(str(pdf_path)))
    math_hits = len(_MATH_LINE_RE.findall(md_text))
    needs_math_ocr = math_hits >= 8

    extracted: list[dict[str, Any]] = []
    if extract_figures:
        fig_dir = out_dir / "extracted_figures"
        fig_dir.mkdir(parents=True, exist_ok=True)
        doc: Any = pymupdf.open(str(pdf_path))  # type: ignore[no-untyped-call]
        try:
            seen_xrefs: set[int] = set()
            for page_idx in range(len(doc)):
                page: Any = doc[page_idx]
                for img_idx, info in enumerate(page.get_images(full=True), start=1):
                    xref = int(info[0])
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    base_img = doc.extract_image(xref)
                    w = int(base_img.get("width", 0))
                    h = int(base_img.get("height", 0))
                    if w < min_img_px or h < min_img_px:
                        continue
                    ext = str(base_img.get("ext", "png"))
                    fname = f"p{page_idx + 1:03d}_img{img_idx:02d}.{ext}"
                    (fig_dir / fname).write_bytes(base_img["image"])
                    extracted.append(
                        {
                            "file": f"extracted_figures/{fname}",
                            "page": page_idx + 1,
                            "width": w,
                            "height": h,
                            "ext": ext,
                        }
                    )
        finally:
            doc.close()

    return md_text, needs_math_ocr, extracted


def _get_paginated_json(
    client: httpx.Client,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    page_size: int = 100,
) -> list[dict[str, Any]]:
    """Fetch all pages from a Zotero Local API list endpoint using start/limit."""
    results: list[dict[str, Any]] = []
    start = 0
    while True:
        req_params: dict[str, Any] = {**(params or {}), "limit": page_size, "start": start}
        resp = client.get(url, params=req_params)
        resp.raise_for_status()
        batch = resp.json()
        if not isinstance(batch, list) or not batch:
            break
        results.extend(batch)
        total_raw = resp.headers.get("Total-Results")
        start += len(batch)
        if len(batch) < page_size:
            break
        if total_raw is not None and start >= int(total_raw):
            break
    return results


def _collection_matches(
    col_key: str,
    col_name_by_key: dict[str, str],
    col_parent_by_key: dict[str, str],
    watch_collections: list[str],
) -> bool:
    """Match collection strictly by exact name, exact path, or child subpath."""
    parts: list[str] = []
    seen: set[str] = set()
    cur = col_key
    while cur and cur not in seen and cur in col_name_by_key:
        seen.add(cur)
        parts.append(col_name_by_key[cur])
        cur = col_parent_by_key.get(cur, "")
    parts.reverse()
    full_path = "/".join(parts)
    leaf_name = parts[-1] if parts else ""
    for watch in watch_collections:
        w = watch.strip().strip("/")
        if not w:
            continue
        if leaf_name == w or full_path == w or full_path.startswith(f"{w}/"):
            return True
    return False


def _fetch_zotero_local_bundle(
    api_url: str,
    watch_collections: list[str],
    watch_tags: list[str],
    *,
    transport: httpx.BaseTransport | None = None,
) -> list[dict[str, Any]]:
    """Query Zotero 10 Local API for curated items matching collections or tags."""
    base = api_url.rstrip("/")
    with httpx.Client(timeout=10.0, transport=transport) as client:
        collections = _get_paginated_json(client, f"{base}/api/users/0/collections")
        col_name_by_key = {
            str(c["key"]): str(c.get("data", {}).get("name", "")) for c in collections
        }
        col_parent_by_key = {
            str(c["key"]): str(c.get("data", {}).get("parentCollection") or "") for c in collections
        }
        matched_col_keys = {
            k
            for k in col_name_by_key
            if _collection_matches(k, col_name_by_key, col_parent_by_key, watch_collections)
        }

        top_items = _get_paginated_json(client, f"{base}/api/users/0/items/top")
        bundle: list[dict[str, Any]] = []
        watch_tag_set = set(watch_tags)
        for item in top_items:
            data = item.get("data", {})
            item_cols = {str(c) for c in (data.get("collections") or [])}
            item_tags = {str(t.get("tag", "")) for t in (data.get("tags") or [])}
            if (
                matched_col_keys
                and not (item_cols & matched_col_keys)
                and not (item_tags & watch_tag_set)
            ):
                continue
            key = str(item["key"])
            children = _get_paginated_json(client, f"{base}/api/users/0/items/{key}/children")
            annotations: list[dict[str, Any]] = []
            pdf_path: str | None = None
            enclosure_url: str | None = None
            attachment_key = ""
            for child in children:
                cdata = child.get("data", {})
                if cdata.get("itemType") == "attachment" and (
                    str(cdata.get("contentType", "")) == "application/pdf"
                    or str(cdata.get("path", "")).lower().endswith(".pdf")
                    or str(cdata.get("filename", "")).lower().endswith(".pdf")
                ):
                    attachment_key = str(child.get("key") or "")
                    raw_p = str(cdata.get("path") or "")
                    if not raw_p and cdata.get("filename"):
                        raw_p = f"storage:{cdata['filename']}"
                    pdf_path = raw_p or None
                    enc = str(child.get("links", {}).get("enclosure", {}).get("href") or "")
                    if enc:
                        enclosure_url = enc
                    annotations.extend(
                        _get_paginated_json(
                            client, f"{base}/api/users/0/items/{attachment_key}/children"
                        )
                    )
                elif cdata.get("itemType") == "annotation":
                    annotations.append(child)

            bundle.append(
                {
                    "item": item,
                    "collections": [col_name_by_key.get(ck, ck) for ck in sorted(item_cols)],
                    "pdf_path": pdf_path,
                    "enclosure_url": enclosure_url,
                    "attachment_key": attachment_key,
                    "annotations": annotations,
                }
            )
    return bundle


def _download_pdf_enclosure(
    url: str,
    dest_pdf: Path,
    *,
    transport: httpx.BaseTransport | None = None,
) -> bool:
    """Download PDF attachment from Zotero Local API enclosure URL; return False on 404/offline."""
    try:
        with httpx.Client(timeout=15.0, transport=transport) as client:
            resp = client.get(url)
            if resp.status_code != 200 or not resp.content:
                return False
            dest_pdf.parent.mkdir(parents=True, exist_ok=True)
            dest_pdf.write_bytes(resp.content)
            return True
    except httpx.HTTPError:
        return False


def sync_zotero_items(
    vault_root: Path,
    *,
    items_bundle: list[dict[str, Any]] | None = None,
    api_url: str = "http://127.0.0.1:23119",
    watch_collections: list[str] | None = None,
    watch_tags: list[str] | None = None,
    zotero_storage_dir: Path | None = None,
    extract_figures: bool = True,
    transport: httpx.BaseTransport | None = None,
) -> SyncSummary:
    """Stage curated Zotero items into immutable `raw/papers/<citekey>/` with SHA-256 skip."""
    raw_papers = vault_root / "raw" / "papers"
    raw_papers.mkdir(parents=True, exist_ok=True)
    wiki_dir = vault_root / "wiki"
    wiki_dir.mkdir(parents=True, exist_ok=True)

    if items_bundle is None:
        items_bundle = _fetch_zotero_local_bundle(
            api_url,
            watch_collections or ["99_Test-Sandbox", "10_Active-Projects", "20_Reading-Books"],
            watch_tags or ["status/to-digest", "status/reading"],
            transport=transport,
        )

    staged: list[str] = []
    skipped: list[str] = []
    offline_missing: list[str] = []
    total_figs = 0

    for entry in items_bundle:
        item = entry["item"]
        data = item.get("data", item)
        citekey = resolve_citekey(item)
        paper_dir = raw_papers / citekey
        paper_dir.mkdir(parents=True, exist_ok=True)

        annotations: list[dict[str, Any]] = entry.get("annotations") or []
        raw_pdf_path = entry.get("pdf_path")
        attachment_key = str(entry.get("attachment_key") or "")
        enclosure_url = str(entry.get("enclosure_url") or "")
        if (
            not enclosure_url
            and isinstance(raw_pdf_path, str)
            and raw_pdf_path.startswith(("http://", "https://"))
        ):
            enclosure_url = raw_pdf_path

        pdf_candidate = _resolve_local_pdf_path(
            raw_pdf_path,
            zotero_storage_dir=zotero_storage_dir,
            attachment_key=attachment_key,
        )
        pdf_missing_offline = False
        if pdf_candidate is None and enclosure_url:
            downloaded_pdf = paper_dir / "source.pdf"
            if _download_pdf_enclosure(enclosure_url, downloaded_pdf, transport=transport):
                pdf_candidate = downloaded_pdf
            else:
                pdf_missing_offline = True
                offline_missing.append(citekey)

        fingerprint_payload = {
            "data": data,
            "annotations": annotations,
            "pdf_mtime": pdf_candidate.stat().st_mtime if pdf_candidate else None,
            "pdf_size": pdf_candidate.stat().st_size if pdf_candidate else None,
            "pdf_missing_offline": pdf_missing_offline,
        }
        content_hash = hashlib.sha256(
            json.dumps(fingerprint_payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()

        meta_path = paper_dir / "metadata.json"
        if meta_path.exists():
            try:
                old_meta = json.loads(meta_path.read_text(encoding="utf-8"))
                if old_meta.get("content_sha256") == content_hash:
                    skipped.append(citekey)
                    continue
            except json.JSONDecodeError:
                pass

        write_utf8_lf(paper_dir / "citation.bib", _render_bibtex(citekey, data))
        write_utf8_lf(paper_dir / "annotations.md", _render_annotations_md(citekey, annotations))

        needs_math_ocr = False
        extracted_figs: list[dict[str, Any]] = []
        if pdf_candidate:
            fulltext, needs_math_ocr, extracted_figs = _extract_pdf_fulltext_and_figures(
                pdf_candidate, paper_dir, extract_figures=extract_figures
            )
            write_utf8_lf(paper_dir / "fulltext.md", fulltext)
            total_figs += len(extracted_figs)
            write_utf8_lf(
                paper_dir / "figures_manifest.json",
                json.dumps(extracted_figs, indent=2) + "\n",
            )

        raw_tags = data.get("tags") or []
        tags = [str(t.get("tag", t)) if isinstance(t, dict) else str(t) for t in raw_tags]
        meta_out = {
            "citekey": citekey,
            "zotero_key": item.get("key", ""),
            "title": str(data.get("title", "")),
            "item_type": str(data.get("itemType", "")),
            "date": str(data.get("date", "")),
            "doi": str(data.get("DOI", "")),
            "collections": entry.get("collections") or [],
            "tags": tags,
            "pdf_path": pdf_candidate.as_posix() if pdf_candidate else None,
            "pdf_missing_offline": pdf_missing_offline,
            "needs_math_ocr": needs_math_ocr,
            "extracted_figures_count": len(extracted_figs),
            "annotation_count": len(annotations),
            "synced_at_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "content_sha256": content_hash,
        }
        write_utf8_lf(meta_path, json.dumps(meta_out, indent=2) + "\n")
        staged.append(citekey)

    inbox_path = wiki_dir / "inbox-queue.md"
    if staged or inbox_path.exists():
        _sync_inbox_queue(vault_root, staged)

    return SyncSummary(
        staged_citekeys=staged,
        skipped_unchanged=skipped,
        extracted_figures=total_figs,
        offline_missing_pdfs=offline_missing,
    )


def sync_from_json_file(
    vault_root: Path,
    json_path: Path,
    *,
    zotero_storage_dir: Path | None = None,
    extract_figures: bool = True,
) -> SyncSummary:
    """Sync papers from an offline Zotero/BBT JSON bundle file."""
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "items" in payload:
        bundle = [
            {
                "item": it,
                "collections": it.get("collections", []),
                "pdf_path": it.get("pdf_path"),
                "enclosure_url": it.get("enclosure_url"),
                "attachment_key": it.get("attachment_key", ""),
                "annotations": it.get("annotations", []),
            }
            for it in payload["items"]
        ]
    elif isinstance(payload, list):
        bundle = payload
    else:
        raise ValueError(f"Unsupported Zotero JSON format in {json_path}")
    return sync_zotero_items(
        vault_root,
        items_bundle=bundle,
        zotero_storage_dir=zotero_storage_dir,
        extract_figures=extract_figures,
    )


def _sync_inbox_queue(vault_root: Path, staged_citekeys: list[str]) -> None:
    """Append newly staged citekeys and prune any already digested in wiki/literature/."""
    queue_path = vault_root / "wiki" / "inbox-queue.md"
    lit_dir = vault_root / "wiki" / "literature"
    stamp = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC")

    existing_lines: dict[str, str] = {}
    if queue_path.exists():
        for line in queue_path.read_text(encoding="utf-8").splitlines():
            m = _INBOX_LINE_RE.match(line.strip())
            if m:
                existing_lines[m.group(1)] = line.strip()

    for ck in staged_citekeys:
        existing_lines[ck] = f"- `{ck}` (staged {stamp}) -> `raw/papers/{ck}/`"

    pending = [line for ck, line in existing_lines.items() if not (lit_dir / f"{ck}.md").exists()]

    header_lines = [
        "# Zotero Ingestion Inbox Queue",
        "",
        "Papers staged into `raw/papers/` awaiting bounded OKF digest.",
        "",
    ]
    if pending:
        header_lines.extend(pending)
    else:
        header_lines.append("- _Queue empty_")
    header_lines.append("")
    write_utf8_lf(queue_path, "\n".join(header_lines))
