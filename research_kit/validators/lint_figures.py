"""Static & exported figure validator enforcing tokens.yml and co-editability."""

from __future__ import annotations

import ast
import io
import re
import tokenize
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

from research_kit.design_tokens.compile_tokens import DEFAULT_TOKENS_PATH, load_tokens
from research_kit.models import Diagnostic, ValidationReport

_LENGTH_MM_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|pt|px|in)?\s*$")
_FONT_SIZE_RE = re.compile(r"font-size\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*(pt|px)?", re.IGNORECASE)
_FONT_VAL_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(pt|px)?\s*$", re.IGNORECASE)
_USETEX_RC_RE = re.compile(
    r"(?:text\.usetex[\"'\]\s]*[:=]\s*True|rc\s*\(\s*['\"]text['\"][^)]*usetex\s*=\s*True)"
)


def _to_mm(raw: str | None) -> float | None:
    if not raw:
        return None
    m = _LENGTH_MM_RE.match(raw)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2) or "px"
    factors = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0, "px": 25.4 / 96.0}
    return val * factors.get(unit, 25.4 / 96.0)


def _strip_python_comments(source: str) -> str:
    """Return Python source with comment tokens removed."""
    try:
        tokens_out = [
            (tok.type, tok.string)
            for tok in tokenize.generate_tokens(io.StringIO(source).readline)
            if tok.type != tokenize.COMMENT
        ]
        return tokenize.untokenize(tokens_out)
    except tokenize.TokenError:
        return source


def lint_plot_script(
    script_path: Path,
    *,
    venue: str = "dfg-a4",
    tokens_path: Path = DEFAULT_TOKENS_PATH,
) -> ValidationReport:
    """Inspect a Python plotting script for forbidden colormaps, usetex+SVG, and styling."""
    report = ValidationReport()
    tokens = load_tokens(tokens_path)
    forbidden = {str(c).lower() for c in tokens["colormaps"]["forbidden"]}
    text = script_path.read_text(encoding="utf-8")
    rel = script_path.as_posix()

    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        report.diagnostics.append(
            Diagnostic(
                file=rel,
                code="FIG-SYNTAX",
                severity="error",
                message=f"Syntax error in plot script: {exc}",
                hint="Fix Python syntax before generating figures.",
            )
        )
        return report

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            val_low = node.value.strip().lower()
            if val_low in forbidden:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="FIG-FORBIDDEN-CMAP",
                        severity="error",
                        message=f"Forbidden colormap '{node.value}' detected.",
                        hint=(
                            "Replace with a Crameri Scientific Colour Map ('batlow', 'vik', 'roma')"
                            " or 'viridis'/'cividis' per tokens.yml."
                        ),
                    )
                )

    code_no_comments = _strip_python_comments(text)
    if "usetex" in code_no_comments and _USETEX_RC_RE.search(code_no_comments) and ".svg" in text:
        report.diagnostics.append(
            Diagnostic(
                file=rel,
                code="FIG-USETEX-SVG",
                severity="error",
                message="text.usetex=True converts SVG text into non-editable paths.",
                hint="Disable text.usetex and use Matplotlib mathtext with svg.fonttype='none'.",
            )
        )

    uses_style = (
        ".mplstyle" in code_no_comments
        or "plt.style.use" in code_no_comments
        or "style.use" in code_no_comments
        or "get_mplstyle_path" in code_no_comments
        or "svg.fonttype" in code_no_comments
        or "#0072B2" in code_no_comments
    )
    if not uses_style:
        report.diagnostics.append(
            Diagnostic(
                file=rel,
                code="FIG-UNSTYLED-PLOT",
                severity="warning",
                message="Plot script does not reference a compiled .mplstyle or Okabe-Ito tokens.",
                hint=(
                    f"Use research_kit.design_tokens.get_mplstyle_path({venue!r}) with "
                    "plt.style.use(...)."
                ),
            )
        )

    return report


def lint_svg_file(
    svg_path: Path,
    *,
    venue: str = "dfg-a4",
    tokens_path: Path = DEFAULT_TOKENS_PATH,
    require_editable_text: bool = True,
) -> ValidationReport:
    """Validate SVG co-editability (non-outlined text) and venue dimensions/font sizes."""
    report = ValidationReport()
    tokens = load_tokens(tokens_path)
    venues = tokens["venues"]
    if venue not in venues:
        raise ValueError(f"Unknown venue '{venue}'. Available: {sorted(venues)}")
    spec = venues[venue]
    rel = svg_path.as_posix()

    try:
        tree = ET.parse(svg_path)
    except ET.ParseError as exc:
        report.diagnostics.append(
            Diagnostic(
                file=rel,
                code="FIG-BAD-SVG",
                severity="error",
                message=f"Invalid SVG XML: {exc}",
                hint="Re-export a clean SVG from Matplotlib or Inkscape.",
            )
        )
        return report

    root = tree.getroot()
    raw_width = root.attrib.get("width")
    width_mm = _to_mm(raw_width)
    height_mm = _to_mm(root.attrib.get("height"))
    max_w = float(spec["full_width_mm"]) * 1.05
    max_h = float(spec["max_height_mm"]) * 1.05

    if width_mm is not None and width_mm > max_w:
        report.diagnostics.append(
            Diagnostic(
                file=rel,
                code="FIG-WIDTH-EXCEEDED",
                severity="error",
                message=(
                    f"SVG width {width_mm:.1f} mm exceeds '{venue}' "
                    f"limit ({spec['full_width_mm']} mm)."
                ),
                hint=(
                    f"Use paper-{venue}.mplstyle figsize or resize width "
                    f"<= {spec['full_width_mm']} mm."
                ),
            )
        )
    if height_mm is not None and height_mm > max_h:
        report.diagnostics.append(
            Diagnostic(
                file=rel,
                code="FIG-HEIGHT-EXCEEDED",
                severity="error",
                message=(
                    f"SVG height {height_mm:.1f} mm exceeds '{venue}' "
                    f"limit ({spec['max_height_mm']} mm)."
                ),
                hint=f"Reduce figure height <= {spec['max_height_mm']} mm.",
            )
        )

    text_nodes = [el for el in root.iter() if el.tag.endswith("text")]
    path_nodes = [el for el in root.iter() if el.tag.endswith("path")]
    if require_editable_text and (
        (not text_nodes and len(path_nodes) > 10) or (len(path_nodes) > 50 and len(text_nodes) <= 2)
    ):
        report.diagnostics.append(
            Diagnostic(
                file=rel,
                code="FIG-OUTLINED-TEXT",
                severity="error",
                message="SVG contains dense glyph paths with missing editable <text> elements.",
                hint="Set 'svg.fonttype: none' and 'text.usetex: False' before exporting SVG.",
            )
        )

    min_pt = float(spec["min_pt"])
    raw_svg = svg_path.read_text(encoding="utf-8")
    pt_user_units = bool(raw_width and raw_width.strip().endswith("pt"))

    detected_sizes_pt: list[float] = []
    for m in _FONT_SIZE_RE.finditer(raw_svg):
        size_val = float(m.group(1))
        unit = (m.group(2) or "pt").lower()
        detected_sizes_pt.append(size_val if (unit == "pt" or pt_user_units) else size_val * 0.75)

    for el in root.iter():
        attr_fs = el.attrib.get("font-size")
        if attr_fs:
            fm = _FONT_VAL_RE.match(attr_fs)
            if fm:
                size_val = float(fm.group(1))
                unit = (fm.group(2) or "pt").lower()
                detected_sizes_pt.append(
                    size_val if (unit == "pt" or pt_user_units) else size_val * 0.75
                )

    for size_pt in detected_sizes_pt:
        if size_pt < min_pt - 0.5:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="FIG-FONT-TOO-SMALL",
                    severity="error",
                    message=(
                        f"Detected font size {size_pt:.1f} pt below '{venue}' min ({min_pt} pt)."
                    ),
                    hint=f"Increase axis/tick/annotation font sizes >= {min_pt} pt.",
                )
            )
            break

    return report


def lint_png_file(
    png_path: Path,
    *,
    venue: str = "dfg-a4",
    tokens_path: Path = DEFAULT_TOKENS_PATH,
) -> ValidationReport:
    """Validate raster PNG preview DPI/resolution against target venue minimum."""
    report = ValidationReport()
    tokens = load_tokens(tokens_path)
    spec = tokens["venues"][venue]
    min_dpi = int(spec["min_dpi"])
    rel = png_path.as_posix()

    with Image.open(png_path) as img:
        dpi_info = img.info.get("dpi")
        w_px, _h_px = img.size
        if dpi_info:
            dpi_x = float(dpi_info[0])
            if dpi_x < min_dpi - 5:
                report.diagnostics.append(
                    Diagnostic(
                        file=rel,
                        code="FIG-LOW-DPI",
                        severity="warning",
                        message=f"PNG DPI is {dpi_x:.0f}, below '{venue}' target {min_dpi} DPI.",
                        hint=f"Export with dpi={min_dpi} or use vector SVG/PDF for print.",
                    )
                )
        elif w_px < 600:
            report.diagnostics.append(
                Diagnostic(
                    file=rel,
                    code="FIG-LOW-RES",
                    severity="warning",
                    message=f"PNG width {w_px}px has no DPI metadata and may be low resolution.",
                    hint=f"Export at {min_dpi} DPI.",
                )
            )

    return report
