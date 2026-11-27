"""Tests for deterministic Zotero sync, 6-color annotations, PDF extraction, and idempotency."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pymupdf
from PIL import Image

from research_kit.pipelines.zotero_sync import (
    map_highlight_color,
    resolve_citekey,
    sync_from_json_file,
)


def _create_synthetic_pdf(pdf_path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Deterministic Research Operating System\nKey claim: 42% faster.")

    # Embed a 200x200 image so figure extraction captures it
    img = Image.new("RGB", (200, 200), color=(0, 114, 178))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    page.insert_image(pymupdf.Rect(72, 120, 272, 320), stream=buf.getvalue())
    doc.save(str(pdf_path))
    doc.close()


def test_highlight_color_and_citekey_resolution() -> None:
    assert map_highlight_color("#ffd400")[0] == "Yellow"
    assert map_highlight_color("#ff6666")[0] == "Red"
    assert map_highlight_color("#5fb236")[0] == "Green"
    assert map_highlight_color("#2ea8e5")[0] == "Blue"
    assert map_highlight_color("#f19837")[0] == "Orange"
    assert map_highlight_color("#a28ae5")[0] == "Purple"

    ck = resolve_citekey(
        {
            "data": {
                "creators": [{"lastName": "Alley"}],
                "title": "The Assertion Evidence Approach",
                "date": "2013",
            }
        }
    )
    assert ck == "alleyassertionevidence2013"


def test_sync_from_json_stages_raw_and_is_idempotent(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    _create_synthetic_pdf(pdf_path)

    bundle = [
        {
            "item": {
                "key": "ABCD1234",
                "data": {
                    "itemType": "journalArticle",
                    "citationKey": "smith2026dfg",
                    "title": "DFG Computational Workflows",
                    "creators": [{"firstName": "Jane", "lastName": "Smith"}],
                    "date": "2026",
                    "DOI": "10.1000/test",
                    "tags": [{"tag": "status/to-digest"}],
                },
            },
            "collections": ["99_Test-Sandbox"],
            "pdf_path": str(pdf_path),
            "annotations": [
                {
                    "data": {
                        "itemType": "annotation",
                        "annotationColor": "#ffd400",
                        "annotationText": "Zero-token preprocessing cuts tokens by 58%.",
                        "annotationPageLabel": "2",
                    }
                },
                {
                    "data": {
                        "itemType": "annotation",
                        "annotationColor": "#ff6666",
                        "annotationText": "Assumes 24 GB VRAM GPU.",
                        "annotationComment": "Check 4 GB laptop profile.",
                        "annotationPageLabel": "12",
                    }
                },
            ],
        }
    ]
    json_path = tmp_path / "zotero_bundle.json"
    json_path.write_text(json.dumps(bundle), encoding="utf-8")

    vault = tmp_path / "vault"
    summary1 = sync_from_json_file(vault, json_path, extract_figures=True)
    assert summary1.staged_citekeys == ["smith2026dfg"]
    assert summary1.extracted_figures == 1

    paper_dir = vault / "raw" / "papers" / "smith2026dfg"
    assert (paper_dir / "citation.bib").exists()
    ann_md = (paper_dir / "annotations.md").read_text(encoding="utf-8")
    assert "Yellow — Core Claims & Findings" in ann_md
    assert "Red — Contradictions & Methodological Flaws" in ann_md
    assert "42% faster" in (paper_dir / "fulltext.md").read_text(encoding="utf-8")
    assert (vault / "wiki" / "inbox-queue.md").exists()

    # Second run must skip unchanged item
    summary2 = sync_from_json_file(vault, json_path, extract_figures=True)
    assert summary2.staged_citekeys == []
    assert summary2.skipped_unchanged == ["smith2026dfg"]
