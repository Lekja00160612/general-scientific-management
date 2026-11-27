"""Lifelong Figure & Visualization Vault manager (assets/figures + wiki/figures)."""

from __future__ import annotations

import datetime as dt
import hashlib
import shutil
from pathlib import Path
from typing import Any, Literal

import yaml

from research_kit.frontmatter import dump_frontmatter, read_markdown_with_frontmatter, write_utf8_lf
from research_kit.models import Diagnostic
from research_kit.validators.lint_figures import lint_plot_script, lint_png_file, lint_svg_file

FigureOrigin = Literal["authored", "extracted"]
_TEXT_EXTS = {".py", ".svg", ".vsz", ".drawio", ".excalidraw"}


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def register_figure(
    vault_root: Path,
    *,
    fig_id: str,
    title: str,
    claim: str,
    origin: FigureOrigin = "authored",
    venue_preset: str = "dfg-a4",
    palette: str = "okabe-ito",
    source_file: Path | None = None,
    svg_file: Path | None = None,
    pdf_file: Path | None = None,
    png_file: Path | None = None,
    source_citekey: str = "",
    variables: list[str] | None = None,
    tags: list[str] | None = None,
    git_repo: str = "",
    git_sha: str = "",
    enforce_lint: bool = True,
    diagnostics_out: list[Diagnostic] | None = None,
) -> Path:
    """Register an authored or extracted figure into the Lifelong Figure Vault."""
    clean_id = fig_id.strip().lower().replace(" ", "-")
    if not clean_id:
        raise ValueError("fig_id must be non-empty.")

    if enforce_lint and origin == "authored":
        if source_file and source_file.suffix == ".py":
            rep = lint_plot_script(source_file, venue=venue_preset)
            if diagnostics_out is not None:
                diagnostics_out.extend(rep.diagnostics)
            if not rep.passed:
                msgs = "; ".join(d.format_line() for d in rep.diagnostics if d.severity == "error")
                raise ValueError(f"Figure script failed lint_figures: {msgs}")
        if svg_file and svg_file.exists():
            rep = lint_svg_file(svg_file, venue=venue_preset)
            if diagnostics_out is not None:
                diagnostics_out.extend(rep.diagnostics)
            if not rep.passed:
                msgs = "; ".join(d.format_line() for d in rep.diagnostics if d.severity == "error")
                raise ValueError(f"SVG failed lint_figures: {msgs}")
        if png_file and png_file.exists():
            png_rep = lint_png_file(png_file, venue=venue_preset)
            if diagnostics_out is not None:
                diagnostics_out.extend(png_rep.diagnostics)

    asset_dir = vault_root / "assets" / "figures" / clean_id
    asset_dir.mkdir(parents=True, exist_ok=True)

    checksums: dict[str, str] = {}
    stored_files: dict[str, str] = {}

    def _copy_if_present(src: Path | None, dest_name: str, key: str) -> None:
        if not src or not src.exists():
            return
        dest = asset_dir / dest_name
        if dest.suffix.lower() in _TEXT_EXTS:
            write_utf8_lf(dest, src.read_text(encoding="utf-8"))
        elif src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        checksums[dest_name] = _sha256_file(dest)
        stored_files[key] = f"assets/figures/{clean_id}/{dest_name}"

    if source_file and source_file.exists():
        _copy_if_present(source_file, f"source{source_file.suffix}", "source")
    _copy_if_present(svg_file, "figure.svg", "svg")
    _copy_if_present(pdf_file, "figure.pdf", "pdf")
    _copy_if_present(png_file, "preview.png", "png")

    manifest: dict[str, Any] = {
        "fig_id": clean_id,
        "title": title,
        "origin": origin,
        "venue_preset": venue_preset,
        "palette": palette,
        "source_citekey": source_citekey,
        "variables": variables or [],
        "git_repo": git_repo,
        "git_sha": git_sha,
        "registered_at_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": stored_files,
        "sha256": checksums,
    }
    write_utf8_lf(asset_dir / "manifest.yml", yaml.safe_dump(manifest, sort_keys=False))

    figures_wiki_dir = vault_root / "wiki" / "figures"
    figures_wiki_dir.mkdir(parents=True, exist_ok=True)
    card_path = figures_wiki_dir / f"{clean_id}.md"

    preserved_used_in: list[Any] = []
    trust_tier = "machine-confirmed"
    stale_reason: str | None = None
    if card_path.exists():
        old_meta, _old_body, old_err = read_markdown_with_frontmatter(card_path)
        if not old_err and old_meta is not None:
            if isinstance(old_meta.get("used_in"), list):
                preserved_used_in = list(old_meta["used_in"])
            if old_meta.get("trust_tier") == "human-reviewed":
                trust_tier = "unverified"
                stale_reason = (
                    f"Figure re-registered after verification by "
                    f"{old_meta.get('verified_by', 'human')}"
                )

    embed_rel = ""
    for pref_key in ("svg", "pdf", "png"):
        if pref_key in stored_files:
            embed_rel = f"../../{stored_files[pref_key]}"
            break

    meta: dict[str, Any] = {
        "type": "FigureResource",
        "okf_version": "0.3",
        "title": title,
        "fig_id": clean_id,
        "origin": origin,
        "trust_tier": trust_tier,
        "venue_preset": venue_preset,
        "palette": palette,
        "sources": [source_citekey] if source_citekey else [],
        "variables": variables or [],
        "tags": sorted(set(["figure", f"origin/{origin}", f"venue/{venue_preset}", *(tags or [])])),
        "reusable_script": stored_files.get("source", ""),
        "vector_asset": stored_files.get("svg") or stored_files.get("pdf", ""),
        "preview_asset": stored_files.get("png", ""),
        "used_in": preserved_used_in,
    }
    if stale_reason:
        meta["stale_reason"] = stale_reason

    embed_block = (
        f"```{{figure}} {embed_rel}\n{claim}\n```" if embed_rel else "_No visual preview attached._"
    )
    cite_line = (
        f"Source: [@{source_citekey}]." if source_citekey else "Origin: Chair authored script."
    )
    body = "\n".join(
        [
            f"# {title}",
            "",
            f"(fig-{clean_id})=",
            embed_block,
            "",
            "## Scientific Claim & Provenance",
            "",
            f"{claim} {cite_line}",
            "",
            "## Reuse & Assets",
            "",
            f"- Manifest: `assets/figures/{clean_id}/manifest.yml`",
            f"- Editable source: `{stored_files.get('source', 'n/a')}`",
            f"- Archival vector: `{stored_files.get('svg') or stored_files.get('pdf', 'n/a')}`",
            "",
        ]
    )
    write_utf8_lf(card_path, dump_frontmatter(meta, body))

    rebuild_figure_indexes(vault_root)
    return card_path


def rebuild_figure_indexes(vault_root: Path) -> None:
    """Rebuild wiki/figures/index.md and .obsidian/bases/figures.base."""
    figures_wiki_dir = vault_root / "wiki" / "figures"
    figures_wiki_dir.mkdir(parents=True, exist_ok=True)

    rows: list[tuple[str, str, str, str, str]] = []
    for card in sorted(figures_wiki_dir.glob("*.md")):
        if card.name == "index.md":
            continue
        meta, _body, err = read_markdown_with_frontmatter(card)
        if err or meta is None or meta.get("type") != "FigureResource":
            continue
        fid = str(meta.get("fig_id", card.stem))
        title = str(meta.get("title", card.stem)).replace("|", "/")
        origin = str(meta.get("origin", "authored"))
        venue = str(meta.get("venue_preset", "dfg-a4"))
        trust = str(meta.get("trust_tier", "unverified"))
        rows.append((fid, title, origin, venue, trust))

    index_meta = {
        "type": "BundleIndex",
        "okf_version": "0.3",
        "title": "Lifelong Figure & Visualization Vault",
        "description": (
            "Catalog of reusable editable scientific figures and attributed paper extracts."
        ),
        "license": "Apache-2.0",
        "trust_tier": "machine-confirmed",
    }
    table_lines = [
        "# Lifelong Figure & Visualization Vault",
        "",
        "| Figure ID | Title | Origin | Venue Preset | Trust Tier |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for fid, title, origin, venue, trust in rows:
        table_lines.append(f"| [[{fid}]] | {title} | `{origin}` | `{venue}` | `{trust}` |")
    if not rows:
        table_lines.append(
            "| _none_ | _Register figures with `research-kit register-figure`_ | - | - | - |"
        )
    table_lines.append("")

    write_utf8_lf(
        figures_wiki_dir / "index.md", dump_frontmatter(index_meta, "\n".join(table_lines))
    )

    bases_dir = vault_root / ".obsidian" / "bases"
    bases_dir.mkdir(parents=True, exist_ok=True)
    base_yaml = "\n".join(
        [
            "filters:",
            "  and:",
            '    - file.inFolder("wiki/figures")',
            '    - type == "FigureResource"',
            "views:",
            "  - type: cards",
            '    name: "Figure Gallery"',
            "    order:",
            "      - fig_id",
            "      - title",
            "      - origin",
            "      - venue_preset",
            "      - trust_tier",
            "      - sources",
            "",
        ]
    )
    write_utf8_lf(bases_dir / "figures.base", base_yaml)
