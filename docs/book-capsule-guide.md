# Unified Book Capsule Guide (`<vault>/books/<book-id>/`)

Each technical textbook or monograph lives in **one self-contained, extensible folder** inside your vault (`books_dir` in `research-os.yml`, defaulting to `books`):

```text
<vault>/books/<book-id>/
├── book.yml                 # Book manifest: book_id, title, citekey, GitHub URL + pinned SHA
├── .gitignore               # Ignores copyrighted PDF/EPUB, cloned repo, DuckDB binaries
├── source/                  # READ-ONLY to LLM agents (enforced by check_boundaries.py)
│   ├── book.pdf / book.epub # Gitignored source file
│   ├── toc.json             # Deterministic chapter/page map
│   ├── book-map.md          # Compact navigation table for bounded agent reads
│   └── chapters_raw/        # Per-chapter Markdown splits (ch01_..., ch02_...)
├── companion-repo/          # Optional gitignored clone of author's GitHub repo
├── chapters/                # OKF v0.3 BookChapter explanations (auto-indexed by FTS5 & validate-vault)
│   ├── index.md             # BundleIndex manifest
│   └── ch01-explanation.md
├── code/                    # Add-on Marimo .py labs & pytest invariants
└── data/                    # Extensible per-book SQLite, DuckDB, Parquet, CSV files
```

## Two Ways to Create a Book Capsule (`init-book` vs. `scaffold book-lab`)

1. **`research-kit init-book` (Recommended Default):**
   Creates `<vault>/<books_dir>/<book-id>/` directly, copies and splits `--source` (PDF or EPUB) into `source/chapters_raw/`, generates `source/toc.json` and `source/book-map.md`, optionally clones `--github` with `--clone`, and optionally creates `data/book_context.sqlite` with `--with-sqlite`.
2. **`research-kit scaffold book-lab <vault>/books/<book-id>`:**
   Uses the Copier template (`templates/book-lab/`) to create `book.yml`, `.gitignore`, `chapters/index.md`, `code/addon_lab.py`, `code/test_book.py`, `data/README.md`, and `.copier-answers.yml` for future Copier template updates. Because `scaffold book-lab` does not take a source file, place `source/book.pdf` (or `source/book.epub`) manually and then run `research-kit split-book` (and `research-kit sync-book-repo` if using a GitHub companion repository).

## Book Capsule CLI Commands

Inside a standalone vault, run `research-kit` directly (or `pixi run research-kit ...` from the `scientific-research-life` repo root):

```bash
# 1. Initialize a book capsule from PDF or EPUB (+ optional GitHub clone & SQLite context DB)
research-kit init-book <vault> --book-id bishop2006pattern \
  --title "Pattern Recognition and Machine Learning" \
  --citekey bishop2006pattern \
  --source ~/Downloads/bishop2006.pdf \
  --github https://github.com/example/prml-code \
  --clone --with-sqlite

# 2. Split (or re-split) source/book.pdf or source/book.epub into source/chapters_raw/
#    Use --ocr-backend native-vlm when the optional [feature.vision] env is installed and pages are scanned
research-kit split-book <vault>/books/bishop2006pattern --ocr-backend pymupdf4llm

# 3. Clone or advance companion-repo/ to latest origin HEAD and pin pinned_commit in book.yml
research-kit sync-book-repo <vault>/books/bishop2006pattern [--github https://github.com/example/prml-code]

# 4. Validate book.yml, chapters/*.md OKF frontmatter, wikilinks, and relative links
research-kit validate-book <vault>/books/bishop2006pattern --vault <vault>

# 5. Certify a reviewed BookChapter card as human-reviewed
research-kit promote-trust <vault>/books/bishop2006pattern/chapters/ch01-explanation.md --human <researcher_id>

# 6. Rebuild vault indexes and FTS5 search index across wiki/ and books/*/chapters/
research-kit rebuild-indexes <vault>
research-kit index-vault <vault>
research-kit search <vault> "variational inference"
```

## Extensibility Rules & Known Gaps

- **Immutable `source/`:** `check_boundaries.py` blocks LLM agents from writing inside `books/*/source/` so original textbook extracts are never overwritten.
- **Unrestricted `code/` and `data/`:** `chapters/` cards must obey OKF v0.3 `BookChapter` rules (`<= 1200` prose words, `sources: [<citekey>]`, inline `[@citekey]`), while `code/`, `data/`, and custom subfolders remain freely extensible.
- **Known Gaps (`v0.3.0-phase4`):**
  - **Google Play Books:** No automated `rclone` pull or annotation parser exists yet; export books/notes manually and place the PDF/EPUB in `source/`.
  - **Graph & XRef Coverage:** `research-kit search <vault> <stem> --mode graph` and `research-kit build-xref <vault>` currently scan `wiki/` only and do **not** yet scan `<books_dir>/*/chapters/` (whereas `index-vault`, `search --mode bm25|exact`, `rebuild-indexes`, and `validate-vault` do include Book Capsules).
  - **CLI Help String & Queue Note:** `research-kit promote-trust --help` still prints `"Markdown file inside wiki/ to certify."`, although `promote-trust` accepts `BookChapter` cards inside `<books_dir>/<book-id>/chapters/`. Because `promote-trust` only auto-refreshes `wiki/review-queue.md` when promoting cards inside `wiki/`, run `research-kit validate-book <vault>/books/<book-id> --vault <vault>` or `research-kit validate-vault <vault> --write-queue` after certifying a `BookChapter`.
