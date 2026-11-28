"""Project Graduation Protocol: distill Plane 2 insights & figures into Plane 1."""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from research_kit.frontmatter import dump_frontmatter, write_utf8_lf
from research_kit.pipelines.figure_catalog import register_figure
from research_kit.pipelines.myst_xref import build_vault_xref
from research_kit.pipelines.search_index import build_fts_index
from research_kit.pipelines.vault_indexes import append_sharded_log, rebuild_vault_indexes
from research_kit.validators.disclosure_log import append_disclosure_entry


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _is_own_git_repo(repo: Path) -> bool:
    if not (repo / ".git").exists():
        return False
    top_proc = _git(repo, "rev-parse", "--show-toplevel")
    if top_proc.returncode != 0 or not top_proc.stdout.strip():
        return False
    return Path(top_proc.stdout.strip()).resolve() == repo.resolve()


def graduate_project(
    plane2_dir: Path,
    vault_root: Path,
    *,
    tag: str = "",
    doi: str = "",
    allow_dirty: bool = False,
    researcher_id: str = "researcher",
    model: str = "deterministic-pipeline",
) -> dict[str, Any]:
    """Graduate validated figures and synthesis summary from Plane 2 into Plane 1."""
    if not plane2_dir.exists():
        raise FileNotFoundError(f"Plane 2 project directory not found: {plane2_dir}")

    is_git_repo = _is_own_git_repo(plane2_dir)
    if is_git_repo and not allow_dirty:
        status_proc = _git(plane2_dir, "status", "--porcelain")
        if status_proc.returncode == 0 and status_proc.stdout.strip():
            raise ValueError(
                "Plane 2 repo has uncommitted changes. Commit/tag first or pass --allow-dirty."
            )

    rev_target = tag or "HEAD"
    if is_git_repo:
        sha_proc = _git(plane2_dir, "rev-parse", "--short=12", rev_target)
        git_sha = (
            (sha_proc.stdout.strip() or tag or "untagged")
            if sha_proc.returncode == 0
            else (tag or "untagged")
        )

        remote_proc = _git(plane2_dir, "remote", "get-url", "origin")
        git_repo = (
            (remote_proc.stdout.strip() or plane2_dir.name)
            if remote_proc.returncode == 0
            else plane2_dir.name
        )
    else:
        git_sha = tag or "untagged"
        git_repo = plane2_dir.name

    proj_slug = re.sub(r"[^a-z0-9]+", "-", plane2_dir.name.lower()).strip("-") or "project"
    grad_citekey = f"grad_{proj_slug}_{git_sha}".replace("-", "_")

    # Stage provenance stub in raw/papers/<grad_citekey>/ so OKF sources validation passes cleanly
    raw_dir = vault_root / "raw" / "papers" / grad_citekey
    raw_dir.mkdir(parents=True, exist_ok=True)
    write_utf8_lf(
        raw_dir / "metadata.json",
        json.dumps(
            {
                "citekey": grad_citekey,
                "item_type": "softwareRelease",
                "title": f"Graduated Project: {plane2_dir.name}",
                "git_repo": git_repo,
                "git_sha": git_sha,
                "tag": tag,
                "doi": doi,
                "graduated_at_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            indent=2,
        )
        + "\n",
    )
    write_utf8_lf(
        raw_dir / "citation.bib",
        f"@misc{{{grad_citekey},\n  title = {{{plane2_dir.name}}},\n"
        f"  note = {{Git SHA: {git_sha}; DOI: {doi or 'n/a'}}},\n}}\n",
    )

    # Register figures found under plane2_dir/figures or plane2_dir/build/figures
    registered_figs: list[str] = []
    fig_search_roots = [plane2_dir / "figures", plane2_dir / "build" / "figures"]
    seen_stems: set[str] = set()
    for fig_root in fig_search_roots:
        if not fig_root.exists():
            continue
        for asset in sorted(fig_root.glob("*.svg")) + sorted(fig_root.glob("*.png")):
            stem = asset.stem
            if stem in seen_stems:
                continue
            seen_stems.add(stem)
            svg_p = fig_root / f"{stem}.svg"
            png_p = fig_root / f"{stem}.png"
            pdf_p = fig_root / f"{stem}.pdf"
            py_p = fig_root / f"{stem}.py"
            if not py_p.exists() and (plane2_dir / "notebooks" / "analysis.py").exists():
                py_p = plane2_dir / "notebooks" / "analysis.py"

            fig_id = f"{proj_slug}-{stem}"
            card = register_figure(
                vault_root,
                fig_id=fig_id,
                title=f"{plane2_dir.name}: {stem.replace('_', ' ').title()}",
                claim=f"Graduated validated artifact from {plane2_dir.name} ({git_sha}).",
                origin="authored",
                venue_preset="dfg-a4",
                source_file=py_p if py_p.exists() else None,
                svg_file=svg_p if svg_p.exists() else None,
                pdf_file=pdf_p if pdf_p.exists() else None,
                png_file=png_p if png_p.exists() else None,
                source_citekey=grad_citekey,
                git_repo=git_repo,
                git_sha=git_sha,
            )
            registered_figs.append(card.relative_to(vault_root).as_posix())

    # Emit Synthesis card
    synth_dir = vault_root / "wiki" / "syntheses"
    synth_dir.mkdir(parents=True, exist_ok=True)
    synth_path = synth_dir / f"{proj_slug}.md"

    results_summary = ""
    results_json = plane2_dir / "build" / "results.json"
    if results_json.exists():
        raw_res = results_json.read_text(encoding="utf-8").strip()
        results_summary = f"\nRecorded metrics (`build/results.json`): `{raw_res}`.\n"

    fig_links = (
        "\n".join(f"- [[figures/{Path(f).stem}]]" for f in registered_figs)
        if registered_figs
        else "- _No figures graduated._"
    )
    synth_meta: dict[str, Any] = {
        "type": "Synthesis",
        "okf_version": "0.3",
        "title": f"Graduation Synthesis: {plane2_dir.name}",
        "trust_tier": "machine-confirmed",
        "sources": [grad_citekey],
        "git_repo": git_repo,
        "git_sha": git_sha,
        "doi": doi,
        "tags": ["graduation", f"project/{proj_slug}"],
    }
    synth_body = "\n".join(
        [
            f"# Graduation Synthesis: {plane2_dir.name}",
            "",
            f"Distilled from Plane 2 repository `{git_repo}` at commit `{git_sha}`"
            + (f" (DOI: `{doi}`)" if doi else "")
            + f" [@{grad_citekey}].",
            results_summary,
            "## Graduated Figures",
            "",
            fig_links,
            "",
        ]
    )
    write_utf8_lf(synth_path, dump_frontmatter(synth_meta, synth_body))

    append_sharded_log(
        vault_root,
        researcher_id,
        f"Graduated `{plane2_dir.name}` (`{git_sha}`) -> `{synth_path.name}` "
        f"({len(registered_figs)} figures).",
    )
    rebuild_vault_indexes(vault_root)
    build_fts_index(vault_root)
    build_vault_xref(vault_root)
    append_disclosure_entry(
        vault_root / "AI_DISCLOSURE_LOG.tsv",
        harness="research-kit",
        model=model,
        task="graduate-project",
        scope_paths=[synth_path.relative_to(vault_root).as_posix(), *registered_figs],
        human_reviewer=researcher_id,
    )

    return {
        "synthesis": synth_path.relative_to(vault_root).as_posix(),
        "figures": registered_figs,
        "git_sha": git_sha,
        "citekey": grad_citekey,
    }
