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
    assert len(skill_dirs) == 6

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
    lines = (repo_root / "AGENTS.md").read_text(encoding="utf-8").splitlines()
    assert len(lines) < 150
