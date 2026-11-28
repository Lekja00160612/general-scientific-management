---
name: study-book
description: Digest and extend a self-contained Book Capsule under books/<book-id>/ with chapter explanations, companion GitHub code add-ons, and optional context databases.
license: Apache-2.0
compatibility: Cross-platform Python 3.12+ via Pixi (Windows, WSL2, Linux, macOS).
metadata:
  author: scientific-research-life
  version: "0.1.0"
allowed-tools: Bash Read Write Edit Grep
---

# Study Book Capsule Skill

## Purpose
Work inside one extensible book folder `<vault>/books/<book-id>/` containing the source PDF/EPUB, chapter splits, companion GitHub code, generated OKF explanations, and optional databases.

## Procedure
1. **Stage & Split (Zero LLM Tokens):**
   Run `pixi run research-kit init-book <vault> --book-id <id> --title "<title>" [--citekey <ck>] --source <book.pdf|epub> --github <url> [--clone] [--with-sqlite]` (`--clone` clones `companion-repo/` immediately; `--with-sqlite` initializes `data/book_context.sqlite`; use `split-book <book-dir> [--ocr-backend pymupdf4llm]` and `sync-book-repo <book-dir> [--github <url>]` for incremental updates; `books_dir` is configurable in `research-os.yml`).
2. **Read `source/book-map.md` First (Never Load the Whole Book):**
   Inspect `book.yml` and `source/book-map.md`, then read only the active chapter `source/chapters_raw/chXX_*.md` (`source/` is read-only to agents).
3. **Author Bounded Chapter Explanation:**
   Write `chapters/chXX-explanation.md` (`type: BookChapter`, `okf_version: "0.3"`, `trust_tier: machine-confirmed`, `sources: [<citekey>]`, `<= 1200` prose words) citing sections/pages inline.
4. **Extend Code & Context Databases Freely:**
   Add runnable derivations in `code/` (Marimo `.py` + `pytest` checks) referencing `companion-repo/` if cloned, and populate book-specific SQLite/DuckDB/Parquet resources in `data/`.
5. **Verify & Index:**
   Run `pixi run research-kit validate-book <vault>/books/<book-id> [--vault <vault>]`, `pixi run research-kit rebuild-indexes <vault>`, and `pixi run research-kit index-vault <vault>`.
