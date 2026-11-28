"""Tests validating AAIF portability constraints on .agents/skills/ and AGENTS.md."""

from __future__ import annotations

from pathlib import Path

from research_kit.frontmatter import read_markdown_with_frontmatter

ALLOWED_AAIF_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}


def test_skills_are_materialized_and_aaif_compliant() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    skills_dir = repo_root / ".agents" / "skills"
    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    assert len(skill_dirs) >= 7

    for skill_dir in skill_dirs:
        assert not skill_dir.is_symlink(), f"{skill_dir} must not be a symlink"
        skill_md = skill_dir / "SKILL.md"
        assert skill_md.exists()
        assert not skill_md.is_symlink()
        meta, _body, err = read_markdown_with_frontmatter(skill_md)
        assert err is None and meta is not None
        assert meta.get("name") == skill_dir.name
        assert meta.get("description")
        extra_keys = set(meta.keys()) - ALLOWED_AAIF_KEYS
        assert not extra_keys, f"{skill_md} contains non-AAIF keys: {extra_keys}"


def test_agents_md_under_line_budget() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    expected_types = (
        "LiteratureNote",
        "Concept",
        "Method",
        "Synthesis",
        "BookChapter",
        "Computation",
        "FigureResource",
        "ProjectGoal",
    )
    for target in (
        repo_root / "AGENTS.md",
        repo_root / "templates" / "plane1-vault" / "template" / "AGENTS.md.jinja",
        repo_root / "vault-starter" / "AGENTS.md",
    ):
        raw = target.read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {target}"
        text = raw.decode("utf-8")
        assert len(text.splitlines()) < 150, f"{target} exceeds 150-line budget"
        assert "wiki/log.md" not in text, f"Stale wiki/log.md reference in {target}"
        for card_type in expected_types:
            assert card_type in text, f"{target} missing OKF card type budget for {card_type}"


def test_skills_mirror_parity_with_plane1_template() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    src_root = repo_root / ".agents" / "skills"
    dst_root = repo_root / "templates" / "plane1-vault" / "template" / ".agents" / "skills"
    assert src_root.is_dir()
    assert dst_root.is_dir()

    src_files = sorted(p.relative_to(src_root) for p in src_root.rglob("*") if p.is_file())
    dst_files = sorted(p.relative_to(dst_root) for p in dst_root.rglob("*") if p.is_file())
    assert src_files == dst_files, (
        f"Mirror file set mismatch: only_in_src={set(src_files) - set(dst_files)}, "
        f"only_in_dst={set(dst_files) - set(src_files)}"
    )

    for rel in src_files:
        src_bytes = (src_root / rel).read_bytes()
        dst_bytes = (dst_root / rel).read_bytes()
        assert b"\r\n" not in src_bytes, f"CRLF detected in {src_root / rel}"
        assert b"\r\n" not in dst_bytes, f"CRLF detected in {dst_root / rel}"
        assert src_bytes == dst_bytes, f"Byte parity mismatch for {rel}"
        assert "wiki/log.md" not in src_bytes.decode("utf-8"), (
            f"Stale wiki/log.md reference in {src_root / rel}"
        )
