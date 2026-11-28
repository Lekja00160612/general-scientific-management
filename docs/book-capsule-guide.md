# Unified Book Capsule Guide (`<vault>/books/<book-id>/`)

Each technical textbook or monograph lives in **one self-contained, extensible folder** inside your vault:

```text
<vault>/books/<book-id>/
├── book.yml                 # Book manifest: title, citekey, GitHub URL + pinned SHA, DBs
├── .gitignore               # Ignores copyrighted PDF/EPUB, cloned repo, binary DBs
├── source/                  # READ-ONLY to LLM agents (enforced by check_boundaries.py)
│   ├── book.pdf / book.epub # Gitignored source file
│   ├── toc.json             # Deterministic chapter/page map
│   ├── book-map.md          # Compact 1–2k token navigation table
│   └── chapters_raw/        # Per-chapter Markdown splits (ch01_..., ch02_...)
├── companion-repo/          # Optional gitignored clone of author's GitHub repo
├── chapters/                # OKF v0.3 BookChapter explanations (auto-indexed by FTS5)
│   ├── index.md
│   └── ch01-explanation.md
├── code/                    # Add-on Marimo .py labs & pytest invariants
└── data/                    # Extensible per-book SQLite, DuckDB, Parquet, CSV files
```

## Quick Commands

```bash
# 1. Initialize a book capsule from PDF or EPUB (+ optional SQLite context DB & GitHub clone)
pixi run research-kit init-book vault-starter --book-id bishop2006pattern \
  --title "Pattern Recognition and Machine Learning" \
  --source ~/Downloads/bishop2006.pdf \
  --github https://github.com/example/prml-code \
  --clone --with-sqlite

# 2. Validate chapters/ OKF frontmatter & manifest
pixi run research-kit validate-book vault-starter/books/bishop2006pattern

# 3. Search across both wiki/ and all book chapter explanations
pixi run research-kit index-vault vault-starter
pixi run research-kit search vault-starter "variational inference"
```

## Extensibility Rules
- `source/` is immutable for AI agents so original textbook extracts are never hallucinated over.
- Everything else (`chapters/`, `code/`, `data/`, or custom subfolders like `simulations/`) is freely extensible per book.
- `validate-book` validates `book.yml` and OKF cards under `chapters/` without restricting custom code, scripts, or databases.
