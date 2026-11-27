"""Cross-plane MyST xref manifest builder and deterministic dfg-a4 Typst PDF compiler."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml

from research_kit.frontmatter import read_markdown_with_frontmatter, write_utf8_lf
from research_kit.validators.validate_okf import EXEMPT_FILENAMES

_MYST_TARGET_RE = re.compile(r"^\(([A-Za-z0-9_.:-]+)\)=\s*$", re.MULTILINE)
_MYST_FIGURE_RE = re.compile(r"```\{figure\}\s+([^\s\n]+)\s*\r?\n(.*?)\r?\n```", re.DOTALL)
_XREF_IMG_RE = re.compile(r"!\[([^\]]*)\]\(xref:([^)#\s]+)#([A-Za-z0-9_.:-]+)\)")
_XREF_LINK_RE = re.compile(r"\[([^\]]+)\]\(xref:([^)#\s]+)#([A-Za-z0-9_.:-]+)\)")

DEFAULT_DFG_TEMPLATE = (
    Path(__file__).resolve().parent.parent.parent
    / "templates"
    / "typst"
    / "dfg-a4"
    / "template.typ"
)


def build_vault_xref(vault_root: Path) -> Path:
    """Scan `vault_root/wiki/` and emit `wiki/myst.xref.json` for cross-plane transclusion."""
    wiki_dir = vault_root / "wiki"
    wiki_dir.mkdir(parents=True, exist_ok=True)
    references: list[dict[str, Any]] = []

    for md_path in sorted(wiki_dir.rglob("*.md")):
        if (
            not md_path.is_file()
            or md_path.name in EXEMPT_FILENAMES
            or md_path.parent.name == "logs"
        ):
            continue
        rel_wiki = md_path.relative_to(wiki_dir).as_posix()
        url_slug = "/" + rel_wiki.removesuffix(".md")
        meta, body, err = read_markdown_with_frontmatter(md_path)
        title = str((meta or {}).get("title") or md_path.stem) if not err else md_path.stem
        doc_type = str((meta or {}).get("type") or "Document") if not err else "Document"

        references.append(
            {
                "identifier": md_path.stem,
                "kind": doc_type.lower(),
                "url": url_slug,
                "title": title,
                "data": rel_wiki,
            }
        )

        for match in _MYST_TARGET_RE.finditer(body):
            target_id = match.group(1)
            fig_path = ""
            if doc_type == "FigureResource" and meta:
                vec = str(meta.get("vector_asset") or "").strip()
                prev = str(meta.get("preview_asset") or "").strip()
                fig_path = vec or prev
            references.append(
                {
                    "identifier": target_id,
                    "kind": "figure" if target_id.startswith("fig-") else "target",
                    "url": f"{url_slug}#{target_id}",
                    "title": title,
                    "data": rel_wiki,
                    "asset": fig_path,
                }
            )

    xref_payload = {
        "version": "1",
        "myst": "1.3.0",
        "references": references,
    }
    xref_path = wiki_dir / "myst.xref.json"
    write_utf8_lf(xref_path, json.dumps(xref_payload, indent=2) + "\n")
    return xref_path


def _resolve_xref_assets(
    paper_dir: Path,
    md_text: str,
) -> tuple[str, list[str]]:
    """Resolve `xref:<ref>#<target>` image/link syntax against Plane 1 `myst.xref.json`."""
    myst_cfg_path = paper_dir / "myst.yml"
    ref_roots: dict[str, Path] = {}
    if myst_cfg_path.exists():
        cfg = yaml.safe_load(myst_cfg_path.read_text(encoding="utf-8")) or {}
        refs = (cfg.get("project") or {}).get("references") or {}
        for ref_name, ref_rel in refs.items():
            ref_roots[str(ref_name)] = (paper_dir / str(ref_rel)).resolve()

    xref_maps: dict[str, dict[str, dict[str, Any]]] = {}
    for ref_name, wiki_path in ref_roots.items():
        xref_file = wiki_path / "myst.xref.json"
        if not xref_file.exists() and (wiki_path / "index.md").exists():
            build_vault_xref(wiki_path.parent)
        if xref_file.exists():
            data = json.loads(xref_file.read_text(encoding="utf-8"))
            xref_maps[ref_name] = {
                str(r["identifier"]): r for r in (data.get("references") or []) if "identifier" in r
            }

    resolved_notes: list[str] = []

    def _replace_img(match: re.Match[str]) -> str:
        caption, ref_name, target_id = match.group(1), match.group(2), match.group(3)
        entry = xref_maps.get(ref_name, {}).get(target_id)
        if entry and entry.get("asset") and ref_name in ref_roots:
            vault_root = ref_roots[ref_name].parent
            asset_abs = (vault_root / str(entry["asset"])).resolve()
            resolved_notes.append(f"{ref_name}#{target_id} -> {asset_abs.as_posix()}")
            return f"![{caption or entry.get('title', target_id)}]({asset_abs.as_posix()})"
        return match.group(0)

    def _replace_link(match: re.Match[str]) -> str:
        label, ref_name, target_id = match.group(1), match.group(2), match.group(3)
        entry = xref_maps.get(ref_name, {}).get(target_id)
        if entry:
            return f"{label} ({entry.get('title', target_id)})"
        return label

    updated = _XREF_IMG_RE.sub(_replace_img, md_text)
    updated = _XREF_LINK_RE.sub(_replace_link, updated)

    # Convert MyST ```{figure} path\ncaption\n``` blocks into standard Markdown ![caption](path)
    def _replace_fig_block(match: re.Match[str]) -> str:
        img_path = match.group(1).strip()
        cap_lines = [
            ln.strip()
            for ln in match.group(2).splitlines()
            if ln.strip() and not ln.strip().startswith(":")
        ]
        caption = " ".join(cap_lines)
        return f"![{caption}]({img_path})"

    updated = _MYST_FIGURE_RE.sub(_replace_fig_block, updated)
    return updated, resolved_notes


def _md_to_typst_body(md_body: str, paper_dir: Path) -> str:
    """Convert Markdown prose + figures + inline citations to clean Typst markup."""
    pandoc_bin = shutil.which("pandoc")
    if pandoc_bin:
        proc = subprocess.run(
            [pandoc_bin, "--from=markdown", "--to=typst"],
            input=md_body,
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(paper_dir),
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            # Fix absolute Windows paths for Typst (#image("D:/...") works in Typst 0.15)
            return proc.stdout

    # Deterministic pure-Python fallback if pandoc is absent
    out_lines: list[str] = []
    for line in md_body.splitlines():
        if line.startswith("# "):
            out_lines.append(f"= {line[2:].strip()}")
        elif line.startswith("## "):
            out_lines.append(f"== {line[3:].strip()}")
        elif line.startswith("### "):
            out_lines.append(f"=== {line[4:].strip()}")
        else:
            img_m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", line.strip())
            if img_m:
                cap, path_str = img_m.group(1), img_m.group(2)
                out_lines.append(f'#figure(image("{path_str}", width: 90%), caption: [{cap}])')
            else:
                out_lines.append(line)
    return "\n".join(out_lines) + "\n"


def compile_paper_typst_pdf(
    paper_dir: Path,
    *,
    output_pdf: Path | None = None,
    template_typ: Path | None = None,
) -> Path:
    """Compile `paper_dir/main.md` into `build/paper.pdf` via `dfg-a4` Typst template."""
    main_md = paper_dir / "main.md"
    if not main_md.exists():
        raise FileNotFoundError(f"Paper entry file not found: {main_md}")

    meta, body, err = read_markdown_with_frontmatter(main_md)
    if err:
        raise ValueError(err)

    title = str((meta or {}).get("title") or "Scientific Paper Draft")
    raw_authors = (meta or {}).get("authors") or []
    authors = [
        str(a.get("name", a)) if isinstance(a, dict) else str(a)
        for a in (raw_authors if isinstance(raw_authors, list) else [raw_authors])
    ]
    date_str = str((meta or {}).get("date") or "")

    resolved_body, _notes = _resolve_xref_assets(paper_dir, body)
    typst_body = _md_to_typst_body(resolved_body, paper_dir)

    build_dir = paper_dir / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    tpl_src = template_typ or (paper_dir / "template.typ")
    if not tpl_src.exists():
        tpl_src = DEFAULT_DFG_TEMPLATE
    tpl_dest = build_dir / "dfg_template.typ"
    write_utf8_lf(tpl_dest, tpl_src.read_text(encoding="utf-8"))

    # Copy referenced external figures into build/assets so Typst resolves paths cleanly
    assets_dir = build_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    def _localize_img(match: re.Match[str]) -> str:
        raw_p = match.group(1)
        p_obj = Path(raw_p)
        if not p_obj.is_absolute():
            p_obj = (paper_dir / raw_p).resolve()
        if p_obj.exists():
            dest_img = assets_dir / p_obj.name
            if p_obj.resolve() != dest_img.resolve():
                shutil.copy2(p_obj, dest_img)
            return f'image("assets/{dest_img.name}"'
        return match.group(0)

    typst_body = re.sub(r'image\("([^"]+)"', _localize_img, typst_body)

    authors_typ = ", ".join(f'"{a.replace(chr(34), "")}"' for a in authors)
    date_typ = f'"{date_str}"' if date_str else "none"
    safe_title = title.replace('"', "'")

    main_typ_content = "\n".join(
        [
            '#import "dfg_template.typ": project',
            (
                f'#show: project.with(title: "{safe_title}", '
                f"authors: ({authors_typ},), date: {date_typ})"
            ),
            "",
            typst_body,
        ]
    )
    main_typ = build_dir / "paper.typ"
    write_utf8_lf(main_typ, main_typ_content)

    pdf_out = output_pdf or (build_dir / "paper.pdf")
    typst_bin = shutil.which("typst")
    if not typst_bin:
        raise FileNotFoundError("typst CLI not found on PATH.")

    proc = subprocess.run(
        [typst_bin, "compile", str(main_typ), str(pdf_out)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Typst compilation failed: {proc.stderr or proc.stdout}")
    return pdf_out
