"""Declarative chair-slide-16x9 Assertion-Evidence PPTX builder & LibreOffice+PyMuPDF QA."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pymupdf
import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from research_kit.design_tokens.compile_tokens import DEFAULT_COMPILED_DIR, compile_tokens
from research_kit.models import Diagnostic, ValidationReport
from research_kit.validators.lint_slop import SLOP_CLICHES

ALLOWED_SLIDE_LAYOUTS = {
    "title",
    "section",
    "assertion-figure",
    "assertion-two-col",
    "assertion-table",
}


def _hex_to_rgb(hex_color: str) -> RGBColor:
    cleaned = hex_color.lstrip("#")
    return RGBColor(  # type: ignore[no-untyped-call]
        int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)
    )


def _load_deck_theme(theme_path: Path | None = None) -> dict[str, Any]:
    target = theme_path or (DEFAULT_COMPILED_DIR / "deck-theme.json")
    if not target.exists():
        compile_tokens()
    loaded = json.loads(target.read_text(encoding="utf-8"))
    return {str(k): v for k, v in loaded.items()}


def _find_soffice(explicit_bin: str | None = None) -> str | None:
    if explicit_bin:
        return explicit_bin if Path(explicit_bin).exists() else shutil.which(explicit_bin)
    found = shutil.which("soffice")
    if found:
        return found
    win_default = Path("C:/Program Files/LibreOffice/program/soffice.exe")
    return str(win_default) if win_default.exists() else None


def lint_deck_spec(
    deck: dict[str, Any],
    *,
    vault_root: Path | None = None,
    deck_dir: Path | None = None,
    theme_path: Path | None = None,
) -> ValidationReport:
    """Lint declarative deck.yml against Assertion-Evidence and overflow rules."""
    report = ValidationReport()
    theme = _load_deck_theme(theme_path)
    max_words = int(theme.get("headline_max_words", 14))

    slides = deck.get("slides")
    if not isinstance(slides, list) or not slides:
        report.diagnostics.append(
            Diagnostic(
                file="deck.yml",
                code="DECK-EMPTY",
                severity="error",
                message="Deck specification must contain a non-empty 'slides' list.",
                hint="Add at least one slide entry under 'slides:'.",
            )
        )
        return report

    for idx, slide in enumerate(slides, start=1):
        loc = f"deck.yml#slide-{idx}"
        if not isinstance(slide, dict):
            report.diagnostics.append(
                Diagnostic(
                    file=loc,
                    code="DECK-INVALID-SLIDE",
                    severity="error",
                    message="Slide entry must be a mapping.",
                    hint="Define slide fields (layout, headline, evidence).",
                )
            )
            continue

        layout = str(slide.get("layout") or "")
        if layout not in ALLOWED_SLIDE_LAYOUTS:
            report.diagnostics.append(
                Diagnostic(
                    file=loc,
                    code="DECK-INVALID-LAYOUT",
                    severity="error",
                    message=f"Unsupported slide layout '{layout}'.",
                    hint=f"Use one of: {sorted(ALLOWED_SLIDE_LAYOUTS)}.",
                )
            )

        headline = str(slide.get("headline") or slide.get("title") or "").strip()
        if layout.startswith("assertion-"):
            if not headline:
                report.diagnostics.append(
                    Diagnostic(
                        file=loc,
                        code="DECK-MISSING-HEADLINE",
                        severity="error",
                        message="Assertion slide requires a full-sentence 'headline'.",
                        hint="Write a concise 8–14 word scientific takeaway headline.",
                    )
                )
            else:
                words = headline.split()
                if len(words) > max_words:
                    report.diagnostics.append(
                        Diagnostic(
                            file=loc,
                            code="DECK-HEADLINE-TOO-LONG",
                            severity="error",
                            message=f"Headline has {len(words)} words (max {max_words}).",
                            hint="Trim headline to a single crisp 1–2 line assertion.",
                        )
                    )
                if len(headline) > 124:
                    report.diagnostics.append(
                        Diagnostic(
                            file=loc,
                            code="DECK-TEXT-OVERFLOW",
                            severity="error",
                            message=(
                                f"Headline length ({len(headline)} chars) risks 3-line overflow."
                            ),
                            hint="Keep headline <= 124 characters (~2 lines at 24 pt).",
                        )
                    )
                low_head = headline.lower()
                for cliche in SLOP_CLICHES:
                    if cliche in low_head:
                        report.diagnostics.append(
                            Diagnostic(
                                file=loc,
                                code="DECK-SLOP-HEADLINE",
                                severity="error",
                                message=f"Headline contains AI cliché '{cliche}'.",
                                hint="State the concrete empirical assertion instead.",
                            )
                        )

        # Check bullets constraints
        bullet_blocks: list[list[Any]] = []
        evidence = slide.get("evidence")
        if isinstance(slide.get("bullets"), list):
            bullet_blocks.append(slide["bullets"])
        if isinstance(evidence, dict):
            if isinstance(evidence.get("bullets"), list):
                bullet_blocks.append(evidence["bullets"])
            for side in ("left", "right"):
                side_obj = evidence.get(side)
                if isinstance(side_obj, dict) and isinstance(side_obj.get("bullets"), list):
                    bullet_blocks.append(side_obj["bullets"])

        for bullets in bullet_blocks:
            if len(bullets) > 4:
                report.diagnostics.append(
                    Diagnostic(
                        file=loc,
                        code="DECK-BULLET-OVERFLOW",
                        severity="error",
                        message=f"Slide block has {len(bullets)} bullets (max 4).",
                        hint="Split across slides or pair concise points with visual evidence.",
                    )
                )
            for b in bullets:
                if len(str(b).split()) > 12:
                    report.diagnostics.append(
                        Diagnostic(
                            file=loc,
                            code="DECK-BULLET-OVERFLOW",
                            severity="error",
                            message="Bullet exceeds 12 words, risking slide overflow.",
                            hint="Condense bullet to <= 12 words.",
                        )
                    )

        # Check figure existence
        fig_ids: list[str] = []
        if isinstance(evidence, dict) and evidence.get("fig_id"):
            fig_ids.append(str(evidence["fig_id"]))
        elif slide.get("fig_id"):
            fig_ids.append(str(slide["fig_id"]))
        if layout == "assertion-two-col" and isinstance(evidence, dict):
            for side_key in ("left", "right"):
                side_obj = evidence.get(side_key)
                if isinstance(side_obj, dict) and side_obj.get("fig_id"):
                    fig_ids.append(str(side_obj["fig_id"]))

        for fig_id in fig_ids:
            vault_ok = (
                vault_root is not None
                and (vault_root / "assets" / "figures" / fig_id / "manifest.yml").exists()
            )
            local_ok = deck_dir is not None and (deck_dir / fig_id).resolve().is_file()
            is_rel_file = (
                "/" in fig_id
                or "\\" in fig_id
                or Path(fig_id).suffix.lower() in {".png", ".svg", ".jpg", ".jpeg"}
            )
            if (
                not vault_ok
                and not local_ok
                and (vault_root is not None or (deck_dir is not None and is_rel_file))
            ):
                report.diagnostics.append(
                    Diagnostic(
                        file=loc,
                        code="DECK-MISSING-FIGURE",
                        severity="error",
                        message=(
                            f"Referenced fig_id '{fig_id}' not found in vault assets/figures/ "
                            "or as a local file relative to deck.yml."
                        ),
                        hint=(
                            "Run 'pixi run build-artifacts' for local figures or register "
                            "the figure first with 'research-kit register-figure'."
                        ),
                    )
                )

    return report


def _resolve_slide_image(
    fig_id: str,
    vault_root: Path | None,
    deck_dir: Path,
    tmp_dir: Path,
) -> Path | None:
    if not fig_id:
        return None
    if vault_root is not None:
        manifest_path = vault_root / "assets" / "figures" / fig_id / "manifest.yml"
        if manifest_path.exists():
            mdata = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
            files = mdata.get("files") or {}
            if files.get("png") and (vault_root / str(files["png"])).exists():
                return vault_root / str(files["png"])
            if files.get("svg") and (vault_root / str(files["svg"])).exists():
                svg_p = vault_root / str(files["svg"])
                doc: Any = pymupdf.open(str(svg_p))  # type: ignore[no-untyped-call]
                try:
                    pix = doc.load_page(0).get_pixmap(dpi=240)
                    out_png = tmp_dir / f"{fig_id}.png"
                    pix.save(str(out_png))
                    return out_png
                finally:
                    doc.close()
    direct = (deck_dir / fig_id).resolve()
    return direct if direct.exists() else None


def render_pptx_qa_pngs(
    pptx_path: Path,
    qa_dir: Path,
    *,
    soffice_bin: str | None = None,
    dpi: int = 150,
) -> tuple[list[Path], Diagnostic | None]:
    """Convert PPTX -> PDF via isolated headless LibreOffice and render PNGs via PyMuPDF."""
    soffice = _find_soffice(soffice_bin)
    if not soffice:
        return [], Diagnostic(
            file=pptx_path.as_posix(),
            code="DECK-QA-SKIPPED-NO-SOFFICE",
            severity="warning",
            message="LibreOffice (soffice) not found; visual PNG QA skipped.",
            hint="Install LibreOffice so headless PPTX -> PDF -> PNG visual QA can run.",
        )

    qa_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lo_qa_") as tmp_str:
        tmp_dir = Path(tmp_str)
        lo_profile = tmp_dir / "lo_profile"
        lo_profile.mkdir(parents=True, exist_ok=True)
        out_dir = tmp_dir / "pdf_out"
        out_dir.mkdir(parents=True, exist_ok=True)

        proc = subprocess.run(
            [
                soffice,
                "--headless",
                f"-env:UserInstallation={lo_profile.resolve().as_uri()}",
                "--convert-to",
                "pdf",
                str(pptx_path),
                "--outdir",
                str(out_dir),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        pdf_candidates = list(out_dir.glob("*.pdf"))
        if proc.returncode != 0 or not pdf_candidates:
            return [], Diagnostic(
                file=pptx_path.as_posix(),
                code="DECK-QA-SOFFICE-FAILED",
                severity="warning",
                message=f"soffice PDF conversion failed: {proc.stderr or proc.stdout}",
                hint="Inspect LibreOffice installation and PPTX XML integrity.",
            )

        pngs: list[Path] = []
        doc: Any = pymupdf.open(str(pdf_candidates[0]))  # type: ignore[no-untyped-call]
        try:
            for idx in range(len(doc)):
                pix = doc[idx].get_pixmap(dpi=dpi)
                out_png = qa_dir / f"slide_{idx + 1:02d}.png"
                pix.save(str(out_png))
                pngs.append(out_png)
        finally:
            doc.close()

    return pngs, None


def build_deck_pptx(
    deck_yaml_path: Path,
    *,
    output_pptx: Path | None = None,
    vault_root: Path | None = None,
    run_qa: bool = True,
    require_qa: bool = False,
    soffice_bin: str | None = None,
) -> tuple[Path, list[Path], ValidationReport]:
    """Lint `deck.yml`, generate editable 16:9 `deck.pptx`, and optionally render QA PNGs."""
    deck = yaml.safe_load(deck_yaml_path.read_text(encoding="utf-8")) or {}
    if not isinstance(deck, dict):
        raise ValueError(f"Expected YAML mapping in {deck_yaml_path}")

    resolved_vault = vault_root
    if resolved_vault is None and deck.get("vault_path"):
        resolved_vault = (deck_yaml_path.parent / str(deck["vault_path"])).resolve()

    report = lint_deck_spec(deck, vault_root=resolved_vault, deck_dir=deck_yaml_path.parent)
    if not report.passed:
        msgs = "; ".join(d.format_line() for d in report.diagnostics if d.severity == "error")
        raise ValueError(f"Deck lint failed: {msgs}")

    theme = _load_deck_theme()
    colors = theme["colors"]
    primary_rgb = _hex_to_rgb(str(colors["primary"]))
    text_rgb = _hex_to_rgb(str(colors["text"]))
    muted_rgb = _hex_to_rgb(str(colors["muted"]))
    font_name = str(theme.get("headline_font", "Arial"))
    head_pt = int(theme.get("headline_pt", 24))
    body_pt = int(theme.get("body_pt", 14))

    prs = Presentation()
    prs.slide_width = Inches(float(theme.get("width_in", 13.333)))
    prs.slide_height = Inches(float(theme.get("height_in", 7.5)))
    blank_layout = prs.slide_layouts[6]

    with tempfile.TemporaryDirectory(prefix="deck_img_") as tmp_img_str:
        tmp_img_dir = Path(tmp_img_str)
        for slide_spec in deck["slides"]:
            slide = prs.slides.add_slide(blank_layout)
            layout = str(slide_spec["layout"])
            headline = str(slide_spec.get("headline") or slide_spec.get("title") or "").strip()

            # Top accent bar
            bar = slide.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, Inches(0.12))
            bar.fill.solid()
            bar.fill.fore_color.rgb = primary_rgb
            bar.line.fill.background()

            if layout in {"title", "section"}:
                tb = slide.shapes.add_textbox(Inches(0.9), Inches(2.4), Inches(11.5), Inches(2.2))
                tf = tb.text_frame
                tf.word_wrap = True
                p = tf.paragraphs[0]
                p.text = headline or str(deck.get("title", "Presentation"))
                p.font.name = font_name
                p.font.size = Pt(34 if layout == "title" else 28)
                p.font.bold = True
                p.font.color.rgb = primary_rgb
                sub = str(slide_spec.get("subtitle") or deck.get("author") or "").strip()
                if sub:
                    p2 = tf.add_paragraph()
                    p2.text = sub
                    p2.font.name = font_name
                    p2.font.size = Pt(16)
                    p2.font.color.rgb = muted_rgb
            else:
                # Assertion headline box (top 0.3..1.45 in)
                hb = slide.shapes.add_textbox(Inches(0.6), Inches(0.32), Inches(12.1), Inches(1.1))
                htf = hb.text_frame
                htf.word_wrap = True
                hp = htf.paragraphs[0]
                hp.text = headline
                hp.font.name = font_name
                hp.font.size = Pt(head_pt)
                hp.font.bold = True
                hp.font.color.rgb = text_rgb

                evidence = slide_spec.get("evidence") or {}
                fig_id = ""
                if isinstance(evidence, dict) and evidence.get("fig_id"):
                    fig_id = str(evidence["fig_id"])
                elif slide_spec.get("fig_id"):
                    fig_id = str(slide_spec["fig_id"])

                img_path = _resolve_slide_image(
                    fig_id, resolved_vault, deck_yaml_path.parent, tmp_img_dir
                )
                if layout == "assertion-figure" and img_path is not None:
                    slide.shapes.add_picture(
                        str(img_path), Inches(0.9), Inches(1.6), width=Inches(11.4)
                    )
                elif layout == "assertion-two-col" and isinstance(evidence, dict):
                    for col_idx, side_key in enumerate(("left", "right")):
                        left_in = 0.6 + col_idx * 6.2
                        side_obj = evidence.get(side_key) or {}
                        if isinstance(side_obj, dict) and side_obj.get("fig_id"):
                            s_img = _resolve_slide_image(
                                str(side_obj["fig_id"]),
                                resolved_vault,
                                deck_yaml_path.parent,
                                tmp_img_dir,
                            )
                            if s_img:
                                slide.shapes.add_picture(
                                    str(s_img), Inches(left_in), Inches(1.65), width=Inches(5.8)
                                )
                                continue
                        col_tb = slide.shapes.add_textbox(
                            Inches(left_in), Inches(1.65), Inches(5.8), Inches(4.8)
                        )
                        ctf = col_tb.text_frame
                        ctf.word_wrap = True
                        bullets = side_obj.get("bullets", []) if isinstance(side_obj, dict) else []
                        for b_idx, b_text in enumerate(bullets):
                            bp = ctf.paragraphs[0] if b_idx == 0 else ctf.add_paragraph()
                            bp.text = f"• {b_text}"
                            bp.font.name = font_name
                            bp.font.size = Pt(body_pt)
                            bp.font.color.rgb = text_rgb
                elif layout == "assertion-table" and isinstance(evidence, dict):
                    rows = evidence.get("rows") or []
                    if rows and isinstance(rows, list):
                        n_rows = len(rows)
                        n_cols = len(rows[0])
                        tbl_shape = slide.shapes.add_table(
                            n_rows, n_cols, Inches(0.8), Inches(1.8), Inches(11.7), Inches(4.2)
                        )
                        tbl = tbl_shape.table
                        for r_i, r_vals in enumerate(rows):
                            for c_i, val in enumerate(r_vals):
                                cell = tbl.cell(r_i, c_i)
                                cell.text = str(val)
                                for p in cell.text_frame.paragraphs:
                                    p.font.name = font_name
                                    p.font.size = Pt(body_pt)
                                    p.font.bold = r_i == 0
                else:
                    # Bullets fallback
                    bullets = slide_spec.get("bullets") or (
                        evidence.get("bullets", []) if isinstance(evidence, dict) else []
                    )
                    btb = slide.shapes.add_textbox(
                        Inches(0.8), Inches(1.75), Inches(11.5), Inches(4.6)
                    )
                    btf = btb.text_frame
                    btf.word_wrap = True
                    for b_idx, b_text in enumerate(bullets):
                        bp = btf.paragraphs[0] if b_idx == 0 else btf.add_paragraph()
                        bp.text = f"• {b_text}"
                        bp.font.name = font_name
                        bp.font.size = Pt(body_pt)
                        bp.font.color.rgb = text_rgb

            # Footer citation
            citation = str(slide_spec.get("citation") or "").strip()
            if citation:
                fb = slide.shapes.add_textbox(Inches(0.6), Inches(6.95), Inches(12.1), Inches(0.4))
                fp = fb.text_frame.paragraphs[0]
                fp.text = citation
                fp.font.name = font_name
                fp.font.size = Pt(10)
                fp.font.color.rgb = muted_rgb

            notes_txt = str(slide_spec.get("notes") or "").strip()
            if notes_txt:
                slide.notes_slide.notes_text_frame.text = notes_txt

    out_pptx = output_pptx or (deck_yaml_path.parent / "build" / "deck.pptx")
    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))

    qa_pngs: list[Path] = []
    if run_qa:
        qa_pngs, qa_diag = render_pptx_qa_pngs(
            out_pptx, out_pptx.parent / "qa_slides", soffice_bin=soffice_bin
        )
        if qa_diag is not None:
            if require_qa:
                report.diagnostics.append(
                    Diagnostic(
                        file=qa_diag.file,
                        code=qa_diag.code,
                        severity="error",
                        message=qa_diag.message,
                        hint=qa_diag.hint,
                    )
                )
            else:
                report.diagnostics.append(qa_diag)

    return out_pptx, qa_pngs, report
