"""Phase 4 tests: Unified Book Capsules, boundaries, EPUB/PDF split, SQLite DB, doctor, backup."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from ebooklib import epub
from typer.testing import CliRunner

from research_kit.cli import app
from research_kit.config import ResearchOSConfig
from research_kit.frontmatter import dump_frontmatter, write_utf8_lf
from research_kit.pipelines.backup_and_doctor import run_backup, run_maintain
from research_kit.pipelines.search_index import build_fts_index, exact_lookup
from research_kit.validators.check_boundaries import check_paths_for_actor
from research_kit.validators.lint_slop import lint_vault_slop
from research_kit.validators.validate_okf import promote_to_human_reviewed

runner = CliRunner()


def _create_toc_pdf(pdf_path: Path) -> None:
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Chapter 1: Variational Principles\nWeak form derivation.")
    p2 = doc.new_page()
    p2.insert_text((72, 72), "Chapter 2: Galerkin Approximation\nError bounds and stability.")
    doc.set_toc([[1, "Variational Principles", 1], [1, "Galerkin Approximation", 2]])
    doc.save(str(pdf_path))
    doc.close()


def _create_epub(epub_path: Path) -> None:
    book = epub.EpubBook()
    book.set_identifier("test-book-01")
    book.set_title("Synthetic Numerical Methods")
    book.set_language("en")

    c1 = epub.EpubHtml(title="Foundations", file_name="ch01.xhtml", lang="en")
    c1.content = "<h1>Foundations</h1><p>Stability implies convergence for consistent schemes.</p>"
    c2 = epub.EpubHtml(title="Solvers", file_name="ch02.xhtml", lang="en")
    c2.content = "<h1>Solvers</h1><p>Conjugate gradients converge in N steps.</p>"

    book.add_item(c1)
    book.add_item(c2)
    book.spine = ["nav", c1, c2]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    epub.write_epub(str(epub_path), book)


def test_book_capsule_pdf_split_sqlite_boundaries_validation_and_search(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault)]).exit_code == 0

    pdf_src = tmp_path / "fem.pdf"
    _create_toc_pdf(pdf_src)

    res_init = runner.invoke(
        app,
        [
            "init-book",
            str(vault),
            "--book-id",
            "fem2026",
            "--title",
            "Finite Elements Monograph",
            "--source",
            str(pdf_src),
            "--github",
            "https://github.com/example/fem2026",
            "--with-sqlite",
        ],
    )
    assert res_init.exit_code == 0, res_init.stdout

    book_dir = vault / "books" / "fem2026"
    assert (book_dir / "book.yml").exists()
    assert (book_dir / "source" / "book.pdf").exists()
    assert (book_dir / "source" / "book-map.md").exists()
    toc = json.loads((book_dir / "source" / "toc.json").read_text(encoding="utf-8"))
    assert len(toc) == 2
    assert (book_dir / "data" / "schema.sql").exists()

    # Use book-specific SQLite database & add a chapter explanation card
    db_path = book_dir / "data" / "book_context.sqlite"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO book_entries(key, chapter, summary) VALUES (?, ?, ?)",
        ("lax_milgram", "ch01", "Coercivity ensures unique weak solution."),
    )
    conn.commit()
    conn.close()

    ch_card = book_dir / "chapters" / "ch01-explanation.md"
    write_utf8_lf(
        ch_card,
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Chapter 1: Variational Principles",
                "trust_tier": "machine-confirmed",
                "sources": ["fem2026"],
            },
            "# Chapter 1\n\nLax-Milgram coercivity ensures unique weak solutions [@fem2026].\n",
        ),
    )

    # Boundaries: source/ is immutable for agents, chapters/ and data/ are editable
    rep_src = check_paths_for_actor(["books/fem2026/source/book-map.md"], actor="agent")
    assert any(d.code == "BOUNDARY-BOOK-SOURCE-IMMUTABLE" for d in rep_src.diagnostics)
    rep_ok = check_paths_for_actor(
        ["books/fem2026/chapters/ch01-explanation.md", "books/fem2026/data/book_context.sqlite"],
        actor="agent",
    )
    assert rep_ok.passed

    assert (
        runner.invoke(app, ["validate-book", str(book_dir), "--vault", str(vault)]).exit_code == 0
    )
    assert runner.invoke(app, ["validate-vault", str(vault)]).exit_code == 0

    # Book chapter explanations are indexed & searchable across the vault
    assert runner.invoke(app, ["index-vault", str(vault)]).exit_code == 0
    assert runner.invoke(app, ["search", str(vault), "Lax-Milgram"]).exit_code == 0
    res_search = runner.invoke(app, ["search", str(vault), "Lax-Milgram", "--json"])
    assert res_search.exit_code == 0
    hits = json.loads(res_search.stdout)
    assert any(h["path"] == "books/fem2026/chapters/ch01-explanation.md" for h in hits)


def test_book_capsule_epub_split_and_companion_repo_pinning(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault)]).exit_code == 0

    epub_src = tmp_path / "methods.epub"
    _create_epub(epub_src)

    # Create a local upstream Git repo to test companion cloning & commit pinning offline
    upstream = tmp_path / "upstream-repo"
    upstream.mkdir()
    subprocess.run(["git", "-C", str(upstream), "init", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(upstream), "config", "user.name", "Test"], check=True)
    subprocess.run(
        ["git", "-C", str(upstream), "config", "user.email", "t@example.com"], check=True
    )
    write_utf8_lf(upstream / "README.md", "# Companion Code\n")
    subprocess.run(["git", "-C", str(upstream), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(upstream), "commit", "-m", "init"], check=True)
    expected_sha = subprocess.run(
        ["git", "-C", str(upstream), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    res_init = runner.invoke(
        app,
        [
            "init-book",
            str(vault),
            "--book-id",
            "methods2026",
            "--title",
            "Synthetic Numerical Methods",
            "--source",
            str(epub_src),
        ],
    )
    assert res_init.exit_code == 0, res_init.stdout

    book_dir = vault / "books" / "methods2026"
    raw_chapters = list((book_dir / "source" / "chapters_raw").glob("ch*.md"))
    assert len(raw_chapters) >= 2

    res_sync = runner.invoke(app, ["sync-book-repo", str(book_dir), "--github", str(upstream)])
    assert res_sync.exit_code == 0, res_sync.stdout
    assert expected_sha in (book_dir / "book.yml").read_text(encoding="utf-8")
    assert (book_dir / "companion-repo" / "README.md").exists()

    # Advance upstream by two commits and verify second sync advances HEAD & working tree
    write_utf8_lf(upstream / "extra.py", "print('v2')\n")
    subprocess.run(["git", "-C", str(upstream), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(upstream), "commit", "-m", "v2"], check=True)
    write_utf8_lf(upstream / "extra.py", "print('v3')\n")
    subprocess.run(["git", "-C", str(upstream), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(upstream), "commit", "-m", "v3"], check=True)
    new_sha = subprocess.run(
        ["git", "-C", str(upstream), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    res_sync2 = runner.invoke(app, ["sync-book-repo", str(book_dir)])
    assert res_sync2.exit_code == 0, res_sync2.stdout
    assert new_sha in (book_dir / "book.yml").read_text(encoding="utf-8")
    assert (book_dir / "companion-repo" / "extra.py").read_text(encoding="utf-8") == "print('v3')\n"


def test_doctor_maintain_sqlite_snapshot_and_backup_dry_run(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault)]).exit_code == 0

    zot_db = tmp_path / "zotero.sqlite"
    conn = sqlite3.connect(str(zot_db))
    conn.execute("CREATE TABLE items (itemID INTEGER PRIMARY KEY, key TEXT)")
    conn.execute("INSERT INTO items VALUES (1, 'TEST1234')")
    conn.commit()
    conn.close()

    res_doc = runner.invoke(app, ["doctor", str(vault)])
    assert res_doc.exit_code == 0, res_doc.stdout

    res_maint = runner.invoke(app, ["maintain", str(vault)])
    assert res_maint.exit_code == 0, res_maint.stdout

    res_bak = runner.invoke(
        app,
        [
            "backup",
            str(vault),
            "--zotero-sqlite",
            str(zot_db),
            "--dry-run",
        ],
    )
    assert res_bak.exit_code == 0, res_bak.stdout
    snap = vault / ".cache" / "zotero-backup.sqlite"
    assert snap.exists()
    s_conn = sqlite3.connect(str(snap))
    rows = s_conn.execute("SELECT key FROM items").fetchall()
    s_conn.close()
    assert rows == [("TEST1234",)]


def test_pruned_config_is_daemon_free(tmp_path: Path) -> None:
    legacy_yml = tmp_path / "research-os.yml"
    write_utf8_lf(
        legacy_yml,
        "\n".join(
            [
                'researcher_id: "bill"',
                'hardware_profile: "laptop-4gb"',
                'local_llm_endpoint: "http://127.0.0.1:11434/v1"',
                'local_llm_model: "qwen3:4b"',
                'default_venue: "dfg-a4"',
            ]
        )
        + "\n",
    )
    cfg = ResearchOSConfig.from_yaml(legacy_yml)
    assert cfg.researcher_id == "bill"
    assert cfg.ocr_backend == "pymupdf4llm"
    assert cfg.books_dir == "books"

    out_yml = tmp_path / "clean.yml"
    cfg.to_yaml(out_yml)
    out_text = out_yml.read_text(encoding="utf-8")
    assert "local_llm" not in out_text
    assert "ollama" not in out_text
    assert "hardware_profile" not in out_text


def test_backup_rclone_preserves_vault_relative_paths_and_books_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    vault = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault)]).exit_code == 0
    write_utf8_lf(
        vault / "research-os.yml",
        (vault / "research-os.yml")
        .read_text(encoding="utf-8")
        .replace('books_dir: "books"', 'books_dir: "library/books"'),
    )

    (vault / "raw" / "papers" / "p1").mkdir(parents=True, exist_ok=True)
    write_utf8_lf(vault / "raw" / "papers" / "p1" / "source.pdf", "pdf")
    (vault / "confidential").mkdir(parents=True, exist_ok=True)
    write_utf8_lf(vault / "confidential" / "secret.txt", "secret")
    for b_id in ("book-a", "book-b"):
        assert (
            runner.invoke(
                app, ["init-book", str(vault), "--book-id", b_id, "--title", f"Book {b_id}"]
            ).exit_code
            == 0
        )
        write_utf8_lf(vault / "library" / "books" / b_id / "source" / "book.pdf", "pdf")

    zot_db = tmp_path / "zotero.sqlite"
    conn = sqlite3.connect(str(zot_db))
    conn.execute("CREATE TABLE items (itemID INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()

    rclone_calls: list[list[str]] = []
    real_which = shutil.which

    def _fake_which(cmd: str) -> str | None:
        return "rclone" if cmd == "rclone" else real_which(cmd)

    def _fake_run(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        rclone_calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(shutil, "which", _fake_which)
    monkeypatch.setattr(subprocess, "run", _fake_run)

    res = run_backup(vault, remote="gdrive:vault-bak/", zotero_sqlite=zot_db, dry_run=False)
    assert res["executed"] is True
    dests = {Path(cmd[2]).name: cmd[3] for cmd in rclone_calls}
    assert len(rclone_calls) == 5
    all_dests = [cmd[3] for cmd in rclone_calls]
    assert "gdrive:vault-bak/raw/papers" in all_dests
    assert "gdrive:vault-bak/confidential" in all_dests
    assert "gdrive:vault-bak/library/books/book-a/source" in all_dests
    assert "gdrive:vault-bak/library/books/book-b/source" in all_dests
    assert dests["zotero-backup.sqlite"] == "gdrive:vault-bak/.cache"


def test_custom_books_dir_validated_linted_and_indexed(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault)]).exit_code == 0
    write_utf8_lf(
        vault / "research-os.yml",
        (vault / "research-os.yml")
        .read_text(encoding="utf-8")
        .replace('books_dir: "books"', 'books_dir: "library/books"'),
    )
    assert (
        runner.invoke(
            app, ["init-book", str(vault), "--book-id", "evans", "--title", "Partial Diff Eqs"]
        ).exit_code
        == 0
    )
    ch_path = vault / "library" / "books" / "evans" / "chapters" / "ch01-laplace.md"
    write_utf8_lf(
        ch_path,
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Laplace Equation",
                "trust_tier": "machine-confirmed",
                "sources": ["evans"],
            },
            "# Laplace\n\nHarmonic functions satisfy the mean-value property [@evans].\n",
        ),
    )

    # Boundary check honors custom books_dir
    rep_bnd = check_paths_for_actor(
        ["library/books/evans/source/book.pdf"], actor="agent", vault_root=vault
    )
    assert any(d.code == "BOUNDARY-BOOK-SOURCE-IMMUTABLE" for d in rep_bnd.diagnostics)

    # Slop lint and search index honor custom books_dir
    assert lint_vault_slop(vault).passed
    assert build_fts_index(vault) >= 1
    exact_hits = exact_lookup(vault, "mean-value")
    assert any(h.path == "library/books/evans/chapters/ch01-laplace.md" for h in exact_hits)

    # Tamper human-reviewed chapter and verify --downgrade-stale & run_maintain honor custom dir
    promote_to_human_reviewed(vault / "wiki" / "index.md", "alice")  # ensure helper works
    write_utf8_lf(
        ch_path,
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Laplace Equation",
                "trust_tier": "human-reviewed",
                "verified_by": "human:alice",
                "verified_hash": "0" * 64,
                "sources": ["evans"],
            },
            "# Laplace\n\nTampered harmonic property.\n",
        ),
    )
    res_val = runner.invoke(app, ["validate-vault", str(vault), "--downgrade-stale"])
    assert res_val.exit_code == 0, res_val.stdout
    assert "trust_tier: unverified" in ch_path.read_text(encoding="utf-8")

    # Reset stale hash and verify run_maintain also downgrades custom books_dir
    write_utf8_lf(
        ch_path,
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Laplace Equation",
                "trust_tier": "human-reviewed",
                "verified_by": "human:alice",
                "verified_hash": "1" * 64,
                "sources": ["evans"],
            },
            "# Laplace\n\nTampered again.\n",
        ),
    )
    maint = run_maintain(vault)
    assert maint["downgraded"] >= 1
    assert "trust_tier: unverified" in ch_path.read_text(encoding="utf-8")
