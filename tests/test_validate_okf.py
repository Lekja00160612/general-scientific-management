"""Tests for OKF v0.3 schema, trust-tier downgrade, links, and review queue."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from research_kit.frontmatter import dump_frontmatter, write_utf8_lf
from research_kit.validators.validate_okf import (
    downgrade_if_hash_stale,
    promote_to_human_reviewed,
    validate_book_capsule,
    validate_vault_okf,
)


def _seed_vault(root: Path) -> Path:
    wiki = root / "wiki"
    (wiki / "concepts").mkdir(parents=True)
    (wiki / "index.md").write_text(
        dump_frontmatter(
            {
                "type": "BundleIndex",
                "okf_version": "0.3",
                "title": "Test Vault",
                "description": "Test",
                "license": "Apache-2.0",
                "trust_tier": "machine-confirmed",
            },
            "# Index\n\nSee [[alpha]].\n",
        ),
        encoding="utf-8",
    )
    concept = wiki / "concepts" / "alpha.md"
    concept.write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Alpha Concept",
                "trust_tier": "machine-confirmed",
                "stale_after": "2026-01-01",
            },
            "# Alpha\n\nCore definition [@doe2025].\n",
        ),
        encoding="utf-8",
    )
    return concept


def test_promote_and_detect_stale_trust(tmp_path: Path) -> None:
    concept = _seed_vault(tmp_path)
    promote_to_human_reviewed(concept, "bill")

    rep_ok = validate_vault_okf(tmp_path, today=dt.date(2025, 6, 1))
    assert rep_ok.passed

    # Simulate an unverified agent edit mutating one word in the body
    text = concept.read_text(encoding="utf-8").replace("Core definition", "Mutated definition")
    concept.write_text(text, encoding="utf-8")

    rep_bad = validate_vault_okf(tmp_path, today=dt.date(2025, 6, 1), write_review_queue=True)
    assert not rep_bad.passed
    assert any(d.code == "OKF-TRUST-STALE" for d in rep_bad.diagnostics)
    assert (tmp_path / "wiki" / "review-queue.md").exists()

    assert downgrade_if_hash_stale(concept) is True
    rep_after = validate_vault_okf(tmp_path, today=dt.date(2025, 6, 1))
    assert rep_after.passed


def test_dead_wikilink_and_stale_date_warning(tmp_path: Path) -> None:
    concept = _seed_vault(tmp_path)
    concept.write_text(
        concept.read_text(encoding="utf-8") + "\nSee [[nonexistent-target]].\n",
        encoding="utf-8",
    )
    rep = validate_vault_okf(tmp_path, today=dt.date(2026, 11, 27), write_review_queue=True)
    codes = {d.code for d in rep.diagnostics}
    assert "OKF-DEAD-WIKILINK" in codes
    assert "OKF-STALE-DATE" in codes
    queue = (tmp_path / "wiki" / "review-queue.md").read_text(encoding="utf-8")
    assert "alpha.md" in queue


def test_superseded_by_redirect_warning(tmp_path: Path) -> None:
    _seed_vault(tmp_path)
    old = tmp_path / "wiki" / "concepts" / "old-alpha.md"
    old.write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Old Alpha",
                "trust_tier": "machine-confirmed",
                "superseded_by": "alpha",
            },
            "# Old Alpha\n",
        ),
        encoding="utf-8",
    )
    (tmp_path / "wiki" / "concepts" / "caller.md").write_text(
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Caller",
                "trust_tier": "machine-confirmed",
            },
            "# Caller\n\nReferences [[old-alpha]].\n",
        ),
        encoding="utf-8",
    )
    rep = validate_vault_okf(tmp_path)
    assert any(d.code == "OKF-LINK-TO-SUPERSEDED" for d in rep.diagnostics)


def test_bundle_index_exempt_from_review_queue(tmp_path: Path) -> None:
    _seed_vault(tmp_path)
    fig_dir = tmp_path / "wiki" / "figures"
    fig_dir.mkdir(parents=True)
    write_utf8_lf(
        fig_dir / "index.md",
        dump_frontmatter(
            {
                "type": "BundleIndex",
                "okf_version": "0.3",
                "title": "Figures",
                "description": "Catalog",
                "license": "Apache-2.0",
                "trust_tier": "machine-confirmed",
            },
            "# Figures\n",
        ),
    )
    rep = validate_vault_okf(tmp_path, today=dt.date(2025, 6, 1), write_review_queue=True)
    assert rep.passed
    queue = (tmp_path / "wiki" / "review-queue.md").read_text(encoding="utf-8")
    assert "wiki/figures/index.md" not in queue
    assert "wiki/concepts/alpha.md" in queue


def test_validate_book_capsule_wikilinks(tmp_path: Path) -> None:
    _seed_vault(tmp_path)
    book_dir = tmp_path / "books" / "mybook"
    ch_dir = book_dir / "chapters"
    ch_dir.mkdir(parents=True)
    write_utf8_lf(book_dir / "book.yml", "book_id: mybook\ntitle: My Book\n")
    write_utf8_lf(
        ch_dir / "ch01.md",
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Chapter 1",
                "trust_tier": "machine-confirmed",
            },
            "# Ch 1\n\nSee [[alpha]], [[ch02]], `[[ignored-code]]`, and [[missing-card]].\n",
        ),
    )
    write_utf8_lf(
        ch_dir / "ch02.md",
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Chapter 2",
                "trust_tier": "machine-confirmed",
            },
            "# Ch 2\n\nValid.\n",
        ),
    )
    rep = validate_book_capsule(book_dir, vault_root=tmp_path)
    dead = [d for d in rep.diagnostics if d.code == "OKF-DEAD-WIKILINK"]
    assert len(dead) == 1
    assert "missing-card" in dead[0].message


def test_promote_book_chapter_and_reject_non_wiki_paths(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    _seed_vault(vault)
    write_utf8_lf(vault / "research-os.yml", 'books_dir: "library/books"\n')
    book_dir = vault / "library" / "books" / "strang"
    ch_dir = book_dir / "chapters"
    ch_dir.mkdir(parents=True)
    write_utf8_lf(book_dir / "book.yml", "book_id: strang\ntitle: Linear Algebra\n")
    ch_path = ch_dir / "ch01.md"
    write_utf8_lf(
        ch_path,
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Chapter 1",
                "trust_tier": "machine-confirmed",
            },
            "# Ch 1\n\nBuilds on [[alpha]].\n",
        ),
    )

    promote_to_human_reviewed(ch_path, "alice")
    promoted_text = ch_path.read_text(encoding="utf-8")
    assert "trust_tier: human-reviewed" in promoted_text
    assert "verified_by: human:alice" in promoted_text
    assert validate_book_capsule(book_dir, vault_root=vault).passed

    # Arbitrary paths outside wiki/ and Book Capsule chapters/ must still be rejected
    human_note = vault / "human-notes" / "note.md"
    human_note.parent.mkdir(parents=True)
    write_utf8_lf(human_note, "---\ntype: Concept\ntrust_tier: unverified\n---\n# Note\n")
    with pytest.raises(ValueError, match="promote-trust target must live inside"):
        promote_to_human_reviewed(human_note, "alice")

    raw_chapter = vault / "raw" / "books" / "strang" / "ch01.md"
    raw_chapter.parent.mkdir(parents=True)
    write_utf8_lf(raw_chapter, "---\ntype: BookChapter\ntrust_tier: unverified\n---\n# Raw\n")
    with pytest.raises(ValueError, match="promote-trust target must live inside"):
        promote_to_human_reviewed(raw_chapter, "alice")

    # Protected-zone bypass attempts inside vault must raise ValueError and leave files unchanged
    b1_source_dir = vault / "library" / "books" / "b1" / "source"
    (b1_source_dir / "chapters").mkdir(parents=True)
    write_utf8_lf(b1_source_dir / "book.yml", "book_id: b1\ntitle: Source Mirror\n")
    b1_source_ch = b1_source_dir / "chapters" / "ch01.md"

    protected_targets = [
        (
            b1_source_ch,
            "---\ntype: BookChapter\ntrust_tier: machine-confirmed\n---\n# Src\n",
        ),
        (
            vault / "raw" / "wiki" / "note.md",
            "---\ntype: Concept\ntrust_tier: machine-confirmed\n---\n# Raw Wiki\n",
        ),
        (
            vault / "human-notes" / "wiki" / "note.md",
            "---\ntype: Concept\ntrust_tier: machine-confirmed\n---\n# Human Wiki\n",
        ),
        (
            vault / "confidential" / "wiki" / "secret.md",
            "---\ntype: Concept\ntrust_tier: machine-confirmed\n---\n# Secret Wiki\n",
        ),
        (
            vault / "raw" / "books" / "b1" / "chapters" / "ch01.md",
            "---\ntype: BookChapter\ntrust_tier: machine-confirmed\n---\n# Raw Book\n",
        ),
        (
            vault / "human-notes" / "books" / "b1" / "chapters" / "ch01.md",
            "---\ntype: BookChapter\ntrust_tier: machine-confirmed\n---\n# Human Book\n",
        ),
    ]
    write_utf8_lf(
        vault / "raw" / "books" / "b1" / "book.yml",
        "book_id: b1\ntitle: Raw Book\n",
    )
    write_utf8_lf(
        vault / "human-notes" / "books" / "b1" / "book.yml",
        "book_id: b1\ntitle: Human Book\n",
    )
    for target, content in protected_targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        write_utf8_lf(target, content)
        with pytest.raises(ValueError, match="promote-trust target must live inside"):
            promote_to_human_reviewed(target, "eve")
        assert target.read_text(encoding="utf-8") == content

    # Isolated fixture without vault_root must also reject source/chapters/ with source/book.yml
    iso_root = tmp_path / "isolated"
    iso_src_ch = iso_root / "library" / "books" / "b1" / "source" / "chapters" / "ch01.md"
    iso_src_ch.parent.mkdir(parents=True)
    write_utf8_lf(iso_src_ch.parent.parent / "book.yml", "book_id: b1\ntitle: Iso\n")
    iso_content = "---\ntype: BookChapter\ntrust_tier: machine-confirmed\n---\n# Iso\n"
    write_utf8_lf(iso_src_ch, iso_content)
    with pytest.raises(ValueError, match="promote-trust target must live inside"):
        promote_to_human_reviewed(iso_src_ch, "eve")
    assert iso_src_ch.read_text(encoding="utf-8") == iso_content

    # Vault stored under an ancestor folder named 'source' or 'wiki' must still succeed
    source_parent_vault = tmp_path / "source" / "vault"
    (source_parent_vault / "wiki" / "concepts").mkdir(parents=True)
    ok_note = source_parent_vault / "wiki" / "concepts" / "ok.md"
    write_utf8_lf(
        ok_note,
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "OK Concept",
                "trust_tier": "machine-confirmed",
            },
            "# OK\n",
        ),
    )
    promote_to_human_reviewed(ok_note, "alice")
    assert "trust_tier: human-reviewed" in ok_note.read_text(encoding="utf-8")

    wiki_parent_vault = tmp_path / "wiki_ancestor" / "wiki" / "vault"
    (wiki_parent_vault / "wiki" / "concepts").mkdir(parents=True)
    ok_wiki_note = wiki_parent_vault / "wiki" / "concepts" / "ok.md"
    write_utf8_lf(
        ok_wiki_note,
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "OK Wiki Ancestor",
                "trust_tier": "machine-confirmed",
            },
            "# OK\n",
        ),
    )
    promote_to_human_reviewed(ok_wiki_note, "alice")
    assert "trust_tier: human-reviewed" in ok_wiki_note.read_text(encoding="utf-8")


def test_validate_book_capsule_infers_deep_nested_vault_root(tmp_path: Path) -> None:
    _seed_vault(tmp_path)
    write_utf8_lf(tmp_path / "research-os.yml", 'books_dir: "a/b/c/books"\n')
    book_dir = tmp_path / "a" / "b" / "c" / "books" / "deep-book"
    ch_dir = book_dir / "chapters"
    ch_dir.mkdir(parents=True)
    write_utf8_lf(book_dir / "book.yml", "book_id: deep-book\ntitle: Deep Book\n")
    write_utf8_lf(
        ch_dir / "ch01.md",
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Chapter 1",
                "trust_tier": "machine-confirmed",
            },
            "# Ch 1\n\nLinks to [[alpha]] across 3-level nested books_dir.\n",
        ),
    )

    rep = validate_book_capsule(book_dir, vault_root=None)
    assert rep.passed
    assert not any(d.code == "OKF-DEAD-WIKILINK" for d in rep.diagnostics)


def test_promote_nested_vault_under_unrelated_ancestors_and_unrooted_zones(tmp_path: Path) -> None:
    # 1. Unrelated ancestor wiki/ above projects/myvault/ must not break wiki or book promotion
    anc_wiki = tmp_path / "anc_with_wiki"
    (anc_wiki / "wiki").mkdir(parents=True)
    write_utf8_lf(anc_wiki / "wiki" / "unrelated.md", "# Unrelated\n")
    myvault = anc_wiki / "projects" / "myvault"
    _seed_vault(myvault)
    write_utf8_lf(myvault / "research-os.yml", 'books_dir: "library/books"\n')
    c_card = myvault / "wiki" / "concepts" / "c.md"
    write_utf8_lf(
        c_card,
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Nested Concept",
                "trust_tier": "machine-confirmed",
            },
            "# C\n",
        ),
    )
    book_dir = myvault / "library" / "books" / "b1"
    (book_dir / "chapters").mkdir(parents=True)
    write_utf8_lf(book_dir / "book.yml", "book_id: b1\ntitle: B1\n")
    b_ch = book_dir / "chapters" / "ch01.md"
    write_utf8_lf(
        b_ch,
        dump_frontmatter(
            {
                "type": "BookChapter",
                "okf_version": "0.3",
                "title": "Ch 1",
                "trust_tier": "machine-confirmed",
            },
            "# Ch 1\n",
        ),
    )
    promote_to_human_reviewed(c_card, "alice")
    promote_to_human_reviewed(b_ch, "alice")
    assert "trust_tier: human-reviewed" in c_card.read_text(encoding="utf-8")
    assert "trust_tier: human-reviewed" in b_ch.read_text(encoding="utf-8")

    # Also verify Pass 2 (no research-os.yml in nested vault) resolves innermost wiki/
    anc_wiki_no_yml = tmp_path / "anc_wiki_no_yml"
    (anc_wiki_no_yml / "wiki").mkdir(parents=True)
    nested_no_yml = anc_wiki_no_yml / "projects" / "myvault"
    _seed_vault(nested_no_yml)
    no_yml_card = nested_no_yml / "wiki" / "concepts" / "c.md"
    write_utf8_lf(
        no_yml_card,
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "No YML Concept",
                "trust_tier": "machine-confirmed",
            },
            "# No YML\n",
        ),
    )
    promote_to_human_reviewed(no_yml_card, "alice")
    assert "trust_tier: human-reviewed" in no_yml_card.read_text(encoding="utf-8")

    # 2. Unrelated ancestor research-os.yml above projects/myvault/ must not break promotion
    anc_yml = tmp_path / "anc_with_yml"
    anc_yml.mkdir(parents=True)
    write_utf8_lf(anc_yml / "research-os.yml", 'books_dir: "books"\n')
    yml_vault = anc_yml / "projects" / "myvault"
    _seed_vault(yml_vault)
    write_utf8_lf(yml_vault / "research-os.yml", 'books_dir: "library/books"\n')
    yml_card = yml_vault / "wiki" / "concepts" / "c.md"
    write_utf8_lf(
        yml_card,
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "YML Concept",
                "trust_tier": "machine-confirmed",
            },
            "# C\n",
        ),
    )
    promote_to_human_reviewed(yml_card, "alice")
    assert "trust_tier: human-reviewed" in yml_card.read_text(encoding="utf-8")

    # 3. Unrooted protected zones at >2 levels or sub/wiki/ must reject without file mutation
    iso2 = tmp_path / "isolated2"
    iso3 = tmp_path / "isolated3"
    for zone in ("raw", "human-notes", "confidential"):
        deep_book = iso2 / zone / "library" / "books" / "b1"
        (deep_book / "chapters").mkdir(parents=True)
        write_utf8_lf(deep_book / "book.yml", "book_id: b1\ntitle: B1\n")
        deep_ch = deep_book / "chapters" / "ch01.md"
        ch_content = "---\ntype: BookChapter\ntrust_tier: machine-confirmed\n---\n# Protected\n"
        write_utf8_lf(deep_ch, ch_content)
        with pytest.raises(ValueError, match="promote-trust target must live inside"):
            promote_to_human_reviewed(deep_ch, "eve")
        assert deep_ch.read_text(encoding="utf-8") == ch_content

        sub_wiki_note = iso3 / zone / "sub" / "wiki" / "note.md"
        sub_wiki_note.parent.mkdir(parents=True)
        wiki_content = "---\ntype: Concept\ntrust_tier: machine-confirmed\n---\n# Protected Wiki\n"
        write_utf8_lf(sub_wiki_note, wiki_content)
        with pytest.raises(ValueError, match="promote-trust target must live inside"):
            promote_to_human_reviewed(sub_wiki_note, "eve")
        assert sub_wiki_note.read_text(encoding="utf-8") == wiki_content
