"""CLI integration, Zotero HTTP mock, boundary depth, OKF hardened edges, and LF drift tests."""

from __future__ import annotations

import datetime as dt
import io
from pathlib import Path

import httpx
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf
from typer.testing import CliRunner

from research_kit.cli import app
from research_kit.design_tokens import get_mplstyle_path
from research_kit.design_tokens.compile_tokens import compile_tokens
from research_kit.frontmatter import dump_frontmatter, write_utf8_lf
from research_kit.pipelines.figure_catalog import register_figure
from research_kit.pipelines.zotero_sync import sync_zotero_items
from research_kit.validators.check_boundaries import check_paths_for_actor
from research_kit.validators.lint_figures import lint_plot_script, lint_svg_file
from research_kit.validators.validate_okf import promote_to_human_reviewed, validate_vault_okf

runner = CliRunner()


def _make_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Stored File Paper Content\nClaim: LF and enclosure download work.")
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def test_compiled_tokens_up_to_date_and_lf(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parent.parent
    compiled_dir = repo_root / "research_kit" / "design_tokens" / "compiled"
    fresh_dir = tmp_path / "fresh"
    compile_tokens(output_dir=fresh_dir)

    for fresh_file in sorted(fresh_dir.iterdir()):
        committed_file = compiled_dir / fresh_file.name
        assert committed_file.exists(), f"Missing compiled file: {committed_file}"
        raw_bytes = committed_file.read_bytes()
        assert b"\r\n" not in raw_bytes, f"CRLF detected in {committed_file}"
        assert raw_bytes == fresh_file.read_bytes(), f"Stale compiled token: {committed_file}"

    style_path = get_mplstyle_path("dfg-a4")
    assert style_path.exists() and style_path.name == "paper-dfg-a4.mplstyle"

    vault_dir = repo_root / "vault-starter"
    for p in vault_dir.rglob("*"):
        if p.is_file() and p.suffix in {
            ".md",
            ".yml",
            ".yaml",
            ".py",
            ".svg",
            ".css",
            ".base",
            ".tsv",
        }:
            assert b"\r\n" not in p.read_bytes(), f"CRLF detected in {p}"

    assert (vault_dir / "AI_DISCLOSURE_LOG.tsv").exists()
    assert (vault_dir / "wiki" / "inbox-queue.md").exists()
    res_starter = runner.invoke(app, ["validate-vault", str(vault_dir)])
    assert res_starter.exit_code == 0, res_starter.stdout
    assert "0 error(s), 0 warning(s)" in res_starter.stdout
    queue_text = (vault_dir / "wiki" / "review-queue.md").read_text(encoding="utf-8")
    assert "wiki/figures/index.md" not in queue_text


def test_boundaries_nested_raw_and_allowlist() -> None:
    blocked = [
        "D:/data/raw/papers/x.md",
        "projects/p1/vault/raw/x.md",
        "D:/scientific-research-life/vault-starter/raw/x.md",
    ]
    for path in blocked:
        rep = check_paths_for_actor([path], actor="agent", cloud_context=True)
        assert any(d.code == "BOUNDARY-RAW-IMMUTABLE" for d in rep.diagnostics), path

    allowed = ["experiments/raw/sensor.csv", "src/raw/fixture.json"]
    rep_ok = check_paths_for_actor(allowed, actor="agent", cloud_context=True)
    assert rep_ok.passed


def test_zotero_pagination_stored_files_404_unc_and_inbox_pruning(tmp_path: Path) -> None:
    pdf_bytes = _make_pdf_bytes()
    collections = [
        {"key": "COL_TARGET", "data": {"name": "10_Active-Projects", "parentCollection": ""}},
        {
            "key": "COL_ARCHIVE",
            "data": {"name": "10_Active-Projects-Archive", "parentCollection": ""},
        },
    ]
    # 105 items across 2 pages (100 + 5); only item 0 matches 10_Active-Projects, item 1 is Archive
    items_all = [
        {
            "key": "ITEM0001",
            "data": {
                "itemType": "journalArticle",
                "citationKey": "stored2026",
                "title": "Stored File Paper",
                "collections": ["COL_TARGET"],
                "tags": [],
            },
        },
        {
            "key": "ITEM0002",
            "data": {
                "itemType": "journalArticle",
                "citationKey": "archived2026",
                "title": "Archived Leak Check",
                "collections": ["COL_ARCHIVE"],
                "tags": [],
            },
        },
    ]
    for idx in range(3, 106):
        items_all.append(
            {
                "key": f"PAD{idx:05d}",
                "data": {
                    "itemType": "journalArticle",
                    "citationKey": f"pad{idx}",
                    "title": f"Pad {idx}",
                    "collections": [],
                    "tags": [],
                },
            }
        )
    # Item 105 (on page 2!) matches target collection and has offline 404 PDF enclosure
    items_all[-1]["data"]["collections"] = ["COL_TARGET"]
    items_all[-1]["data"]["citationKey"] = "offline2026"

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/users/0/collections":
            return httpx.Response(200, json=collections, headers={"Total-Results": "2"})
        if path == "/api/users/0/items/top":
            start = int(request.url.params.get("start", "0"))
            limit = int(request.url.params.get("limit", "100"))
            page = items_all[start : start + limit]
            return httpx.Response(200, json=page, headers={"Total-Results": str(len(items_all))})
        if path == "/api/users/0/items/ITEM0001/children":
            return httpx.Response(
                200,
                json=[
                    {
                        "key": "ATT0001",
                        "data": {
                            "itemType": "attachment",
                            "contentType": "application/pdf",
                            "path": "storage:paper.pdf",
                        },
                        "links": {
                            "enclosure": {
                                "href": "http://127.0.0.1:23119/api/users/0/items/ATT0001/file"
                            }
                        },
                    }
                ],
            )
        if path == "/api/users/0/items/ATT0001/children":
            return httpx.Response(200, json=[])
        if path == "/api/users/0/items/ATT0001/file":
            return httpx.Response(200, content=pdf_bytes)
        if path == "/api/users/0/items/PAD00105/children":
            return httpx.Response(
                200,
                json=[
                    {
                        "key": "ATT0105",
                        "data": {
                            "itemType": "attachment",
                            "contentType": "application/pdf",
                            "path": "storage:missing.pdf",
                        },
                        "links": {
                            "enclosure": {
                                "href": "http://127.0.0.1:23119/api/users/0/items/ATT0105/file"
                            }
                        },
                    }
                ],
            )
        if path == "/api/users/0/items/ATT0105/children":
            return httpx.Response(200, json=[])
        if path == "/api/users/0/items/ATT0105/file":
            return httpx.Response(404)
        return httpx.Response(404)

    vault = tmp_path / "vault"
    summary = sync_zotero_items(
        vault,
        watch_collections=["10_Active-Projects"],
        transport=httpx.MockTransport(handler),
        extract_figures=False,
    )
    assert "stored2026" in summary.staged_citekeys
    assert "offline2026" in summary.staged_citekeys
    assert "archived2026" not in summary.staged_citekeys
    assert "offline2026" in summary.offline_missing_pdfs
    assert (vault / "raw" / "papers" / "stored2026" / "source.pdf").exists()
    assert "Stored File Paper Content" in (
        vault / "raw" / "papers" / "stored2026" / "fulltext.md"
    ).read_text(encoding="utf-8")

    # Inbox queue contains stored2026, then prunes it once wiki/literature/stored2026.md exists
    inbox_text = (vault / "wiki" / "inbox-queue.md").read_text(encoding="utf-8")
    assert "`stored2026`" in inbox_text
    lit_card = vault / "wiki" / "literature" / "stored2026.md"
    write_utf8_lf(
        lit_card,
        dump_frontmatter(
            {
                "type": "LiteratureNote",
                "okf_version": "0.3",
                "title": "Stored",
                "trust_tier": "machine-confirmed",
                "sources": ["stored2026"],
            },
            "# Stored\n\nClaim [@stored2026].\n",
        ),
    )
    sync_zotero_items(
        vault,
        watch_collections=["10_Active-Projects"],
        transport=httpx.MockTransport(handler),
        extract_figures=False,
    )
    inbox_after = (vault / "wiki" / "inbox-queue.md").read_text(encoding="utf-8")
    assert "`stored2026`" not in inbox_after
    assert "`offline2026`" in inbox_after


def test_validate_okf_hardened_edges_and_figure_reregistration(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    (vault / "raw" / "papers" / "doe2025").mkdir(parents=True)
    (vault / "raw" / "books").mkdir(parents=True)
    (vault / "wiki" / "concepts").mkdir(parents=True)
    (vault / "wiki" / "literature").mkdir(parents=True)
    write_utf8_lf(
        vault / "wiki" / "index.md",
        dump_frontmatter(
            {
                "type": "BundleIndex",
                "okf_version": "0.3",
                "title": "V",
                "description": "D",
                "license": "Apache-2.0",
                "trust_tier": "machine-confirmed",
            },
            "# Root\n\nCode example `[[not-a-real-link]]`.\n\n```md\n[[also-ignored]]\n```\n",
        ),
    )
    write_utf8_lf(
        vault / "wiki" / "literature" / "missing.md",
        dump_frontmatter(
            {
                "type": "LiteratureNote",
                "okf_version": "0.3",
                "title": "Missing Raw",
                "trust_tier": "machine-confirmed",
                "sources": ["missing_key"],
            },
            "# Missing\n\nText [@missing_key].\n",
        ),
    )
    write_utf8_lf(
        vault / "wiki" / "concepts" / "ext.md",
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "External Ref",
                "trust_tier": "machine-confirmed",
                "sources": ["external2020"],
            },
            "# Ext\n\nSee [[index]].\n",
        ),
    )

    rep = validate_vault_okf(vault, today=dt.date(2026, 11, 27))
    codes = {d.code for d in rep.diagnostics}
    assert "OKF-DEAD-WIKILINK" not in codes
    assert "OKF-MISSING-RAW-SOURCE" in codes
    assert "OKF-UNSTAGED-SOURCE" in codes

    # Register figure, promote to human-reviewed, re-register in-place -> trust downgraded
    style = get_mplstyle_path("dfg-a4")
    svg = tmp_path / "f.svg"
    png = tmp_path / "f.png"
    with plt.style.context(str(style)):
        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, 1])
        fig.savefig(svg)
        fig.savefig(png, dpi=300)
        plt.close(fig)

    card = register_figure(
        vault,
        fig_id="inplace-fig",
        title="Inplace",
        claim="Works in place.",
        svg_file=svg,
        png_file=png,
    )
    promote_to_human_reviewed(card, "bill")
    # Re-register directly using the asset path inside assets/figures/ (in-place!)
    stored_svg = vault / "assets" / "figures" / "inplace-fig" / "figure.svg"
    stored_png = vault / "assets" / "figures" / "inplace-fig" / "preview.png"
    register_figure(
        vault,
        fig_id="inplace-fig",
        title="Inplace Updated",
        claim="Updated claim.",
        svg_file=stored_svg,
        png_file=stored_png,
    )
    assert "trust_tier: unverified" in card.read_text(encoding="utf-8")

    # Tamper SVG -> manifest mismatch
    write_utf8_lf(stored_svg, stored_svg.read_text(encoding="utf-8") + "\n<!-- tamper -->\n")
    rep_tamper = validate_vault_okf(vault)
    assert any(d.code == "OKF-FIGURE-MANIFEST-MISMATCH" for d in rep_tamper.diagnostics)


def test_lint_figures_rc_usetex_and_xml_fontsize(tmp_path: Path) -> None:
    rc_script = tmp_path / "rc_usetex.py"
    write_utf8_lf(
        rc_script,
        "# plt.style.use('fake.mplstyle')\nimport matplotlib.pyplot as plt\n"
        "plt.rc('text', usetex=True)\nplt.savefig('x.svg')\n",
    )
    rep = lint_plot_script(rc_script)
    codes = {d.code for d in rep.diagnostics}
    assert "FIG-USETEX-SVG" in codes
    assert "FIG-UNSTYLED-PLOT" in codes  # comment must not satisfy style check

    attr_svg = tmp_path / "attr.svg"
    write_utf8_lf(
        attr_svg,
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="80mm">'
        '<text font-size="4pt">Small</text></svg>',
    )
    assert any(d.code == "FIG-FONT-TOO-SMALL" for d in lint_svg_file(attr_svg).diagnostics)


def test_cli_runner_end_to_end(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    (vault / "wiki" / "concepts").mkdir(parents=True)
    (vault / "human-notes").mkdir(parents=True)
    write_utf8_lf(
        vault / "research-os.yml",
        "researcher_id: alice\ndefault_venue: dfg-a4\n",
    )
    write_utf8_lf(
        vault / "wiki" / "index.md",
        dump_frontmatter(
            {
                "type": "BundleIndex",
                "okf_version": "0.3",
                "title": "CLI Vault",
                "description": "Test",
                "license": "Apache-2.0",
                "trust_tier": "machine-confirmed",
            },
            "# Root\n\nSee [[alpha]].\n",
        ),
    )
    alpha = vault / "wiki" / "concepts" / "alpha.md"
    write_utf8_lf(
        alpha,
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Alpha",
                "trust_tier": "machine-confirmed",
            },
            "# Alpha\n\nDFG scalability claim [@seed2026].\n",
        ),
    )

    assert runner.invoke(app, ["compile-tokens"]).exit_code == 0
    assert runner.invoke(app, ["validate-vault", str(vault)]).exit_code == 0
    assert runner.invoke(app, ["promote-trust", str(alpha), "--human", "alice"]).exit_code == 0
    assert (vault / "wiki" / "review-queue.md").exists()

    # Reject promote-trust outside wiki/
    outside = vault / "human-notes" / "note.md"
    write_utf8_lf(outside, "# Human\n")
    assert runner.invoke(app, ["promote-trust", str(outside), "--human", "alice"]).exit_code == 2

    # check-boundaries human vs agent
    assert (
        runner.invoke(
            app, ["check-boundaries", str(outside), "--actor", "human", "--local"]
        ).exit_code
        == 0
    )
    assert runner.invoke(app, ["check-boundaries", str(outside), "--actor", "agent"]).exit_code == 1

    assert runner.invoke(app, ["index-vault", str(vault)]).exit_code == 0
    assert runner.invoke(app, ["search", str(vault), "DFG", "--mode", "hybrid"]).exit_code == 0
    assert runner.invoke(app, ["search", str(vault), "alpha", "--mode", "graph"]).exit_code == 0

    res_log = runner.invoke(
        app,
        [
            "log-disclosure",
            "--vault",
            str(vault),
            "--model",
            "Gemini 4",
            "--task",
            "audit",
            "--compliance-tier",
            "green",
        ],
    )
    assert res_log.exit_code == 0
    tsv = vault / "AI_DISCLOSURE_LOG.tsv"
    assert tsv.exists() and "alice" in tsv.read_text(encoding="utf-8")
    res_render = runner.invoke(app, ["render-disclosure", "--log", str(tsv), "--publisher", "dfg"])
    assert res_render.exit_code == 0 and "Gemini 4" in res_render.stdout
