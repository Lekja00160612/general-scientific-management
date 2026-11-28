"""Phase 3 tests: Copier templates, MyST/Typst dfg-a4, graduate, PPTX builder, probe, goals."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import copier
from pptx import Presentation
from typer.testing import CliRunner

from research_kit.cli import app
from research_kit.frontmatter import dump_frontmatter, write_utf8_lf
from research_kit.pipelines.deck_builder import build_deck_pptx, lint_deck_spec
from research_kit.pipelines.vault_indexes import rebuild_vault_indexes
from research_kit.validators.validate_okf import promote_to_human_reviewed, validate_vault_okf

runner = CliRunner()


def test_copier_templates_vault_project_book_and_skip_if_exists(tmp_path: Path) -> None:
    vault_dir = tmp_path / "chair-vault"
    res_v = runner.invoke(
        app,
        [
            "scaffold",
            "vault",
            str(vault_dir),
            "-d",
            "chair_name=control-chair",
            "-d",
            "researcher_id=alice",
        ],
    )
    assert res_v.exit_code == 0, res_v.stdout
    assert (vault_dir / "AGENTS.md").exists()
    assert (vault_dir / ".agents" / "skills" / "ingest-zotero" / "SKILL.md").exists()
    assert (vault_dir / "research-os.yml").exists()
    assert (vault_dir / "research-os.local.yml").exists()
    assert runner.invoke(app, ["validate-vault", str(vault_dir)]).exit_code == 0

    # Verify _skip_if_exists protects researcher files on copier update/re-copy
    human_note = vault_dir / "human-notes" / "README.md"
    write_utf8_lf(human_note, "# Sovereign User Note\nDo not overwrite!\n")
    tpl_vault = Path(__file__).resolve().parent.parent / "templates" / "plane1-vault"
    copier.run_copy(
        str(tpl_vault),
        str(vault_dir),
        data={"chair_name": "control-chair", "researcher_id": "alice"},
        defaults=True,
        overwrite=True,
    )
    assert "Do not overwrite!" in human_note.read_text(encoding="utf-8")

    proj_dir = tmp_path / "2026-pilot"
    res_p = runner.invoke(
        app,
        [
            "scaffold",
            "project",
            str(proj_dir),
            "-d",
            "project_slug=2026-pilot",
            "-d",
            f"plane1_vault_path={(vault_dir / 'wiki').as_posix()}",
        ],
    )
    assert res_p.exit_code == 0, res_p.stdout
    assert (proj_dir / "notebooks" / "analysis.py").exists()
    assert (proj_dir / "slides" / "deck.yml").exists()

    book_dir = tmp_path / "bishop-lab"
    res_b = runner.invoke(app, ["scaffold", "book-lab", str(book_dir), "-d", "book_id=bishop-lab"])
    assert res_b.exit_code == 0, res_b.stdout
    assert (book_dir / "code" / "test_book.py").exists()
    assert (book_dir / "book.yml").exists()


def test_plane2_marimo_xref_typst_pdf_and_graduate(tmp_path: Path) -> None:
    vault_dir = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault_dir)]).exit_code == 0

    proj_dir = tmp_path / "2026-pinn"
    assert (
        runner.invoke(
            app,
            [
                "scaffold",
                "project",
                str(proj_dir),
                "-d",
                "project_slug=2026-pinn",
                "-d",
                f"plane1_vault_path={(vault_dir / 'wiki').as_posix()}",
            ],
        ).exit_code
        == 0
    )

    # Execute Marimo analysis.py deterministically
    proc = subprocess.run(
        [sys.executable, str(proj_dir / "notebooks" / "analysis.py")],
        cwd=str(proj_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert (proj_dir / "figures" / "scaling_curve.svg").exists()
    assert (proj_dir / "build" / "results.json").exists()

    # Build xref on vault and compile dfg-a4 PDF in Plane 2 paper/
    assert runner.invoke(app, ["build-xref", str(vault_dir)]).exit_code == 0
    xref_data = json.loads((vault_dir / "wiki" / "myst.xref.json").read_text(encoding="utf-8"))
    assert xref_data["version"] == "1"

    res_pdf = runner.invoke(app, ["compile-paper", str(proj_dir / "paper")])
    assert res_pdf.exit_code == 0, res_pdf.stdout
    pdf_file = proj_dir / "paper" / "build" / "paper.pdf"
    assert pdf_file.exists() and pdf_file.read_bytes().startswith(b"%PDF-")

    # Git init + commit + tag in Plane 2, then graduate to Plane 1
    subprocess.run(["git", "-C", str(proj_dir), "init", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(proj_dir), "config", "user.name", "Test"], check=True)
    subprocess.run(
        ["git", "-C", str(proj_dir), "config", "user.email", "test@example.com"], check=True
    )
    subprocess.run(["git", "-C", str(proj_dir), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(proj_dir), "commit", "-m", "release"], check=True)
    subprocess.run(["git", "-C", str(proj_dir), "tag", "v0.1.0"], check=True)

    res_grad = runner.invoke(
        app, ["graduate", str(proj_dir), "--vault", str(vault_dir), "--tag", "v0.1.0"]
    )
    assert res_grad.exit_code == 0, res_grad.stdout
    assert (vault_dir / "wiki" / "syntheses" / "2026-pinn.md").exists()
    assert runner.invoke(app, ["validate-vault", str(vault_dir)]).exit_code == 0


def test_deck_builder_lint_pptx_and_qa_pngs(tmp_path: Path) -> None:
    bad_deck = {
        "slides": [
            {
                "layout": "assertion-figure",
                "headline": (
                    "This assertion headline intentionally contains far too many words "
                    "and also a rich tapestry cliché"
                ),
                "bullets": ["1", "2", "3", "4", "5"],
                "fig_id": "missing-fig",
            }
        ]
    }
    rep = lint_deck_spec(bad_deck, vault_root=tmp_path)
    codes = {d.code for d in rep.diagnostics}
    assert "DECK-HEADLINE-TOO-LONG" in codes
    assert "DECK-SLOP-HEADLINE" in codes
    assert "DECK-BULLET-OVERFLOW" in codes
    assert "DECK-MISSING-FIGURE" in codes

    # Build valid deck referencing starter vault's figure + fake soffice binary creating PDF
    vault_starter = Path(__file__).resolve().parent.parent / "vault-starter"
    deck_yml = tmp_path / "deck.yml"
    write_utf8_lf(
        deck_yml,
        "\n".join(
            [
                'title: "Chair Seminar"',
                'author: "Alice"',
                "slides:",
                "  - layout: title",
                '    headline: "Scientific Research OS Demo"',
                "  - layout: assertion-figure",
                '    headline: "Deterministic parsing cuts token cost across batches"',
                "    evidence:",
                '      fig_id: "dfg-token-scaling-example"',
                '    citation: "Vault Figure"',
                '    notes: "Key chart"',
            ]
        )
        + "\n",
    )

    fake_soffice = tmp_path / "fake_soffice.py"
    write_utf8_lf(
        fake_soffice,
        "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import pymupdf",
                "outdir = Path(sys.argv[sys.argv.index('--outdir') + 1])",
                "doc = pymupdf.open()",
                "p = doc.new_page()",
                "p.insert_text((72, 72), 'Slide 1 QA')",
                "doc.save(str(outdir / 'deck.pdf'))",
                "doc.close()",
            ]
        )
        + "\n",
    )
    wrapper = tmp_path / (
        "fake_soffice.bat" if sys.platform.startswith("win") else "fake_soffice.sh"
    )
    if sys.platform.startswith("win"):
        write_utf8_lf(wrapper, f'@echo off\n"{sys.executable}" "{fake_soffice}" %*\n')
    else:
        write_utf8_lf(wrapper, f'#!/bin/sh\n"{sys.executable}" "{fake_soffice}" "$@"\n')
        wrapper.chmod(0o755)

    pptx_path, qa_pngs, build_rep = build_deck_pptx(
        deck_yml,
        vault_root=vault_starter,
        run_qa=True,
        require_qa=True,
        soffice_bin=str(wrapper),
    )
    assert build_rep.passed
    assert pptx_path.exists()
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 2
    assert len(qa_pngs) == 1 and qa_pngs[0].exists()


def test_feynman_probe_and_project_goals(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault)]).exit_code == 0

    res_goal = runner.invoke(
        app,
        [
            "add-goal",
            str(vault),
            "--title",
            "DFG Solver Convergence",
            "-q",
            "Does mesh refinement achieve O(h^2)?",
        ],
    )
    assert res_goal.exit_code == 0, res_goal.stdout
    res_list = runner.invoke(app, ["list-goals", str(vault)])
    assert res_list.exit_code == 0 and "dfg-solver-convergence" in res_list.stdout

    # Run probe on starter concept's SymPy block copied into temp vault
    starter_concept = (
        Path(__file__).resolve().parent.parent
        / "vault-starter"
        / "wiki"
        / "concepts"
        / "bounded-autonomy-okf.md"
    )
    concept_copy = vault / "wiki" / "concepts" / "bounded-autonomy-okf.md"
    write_utf8_lf(concept_copy, starter_concept.read_text(encoding="utf-8"))
    res_probe_ok = runner.invoke(app, ["probe", str(concept_copy), "--vault", str(vault)])
    assert res_probe_ok.exit_code == 0, res_probe_ok.stdout
    assert "probe_status: passed" in concept_copy.read_text(encoding="utf-8")

    # Failing probe downgrades human-reviewed trust
    bad_card = vault / "wiki" / "concepts" / "bad-probe.md"
    write_utf8_lf(
        bad_card,
        dump_frontmatter(
            {
                "type": "Concept",
                "okf_version": "0.3",
                "title": "Bad Probe",
                "trust_tier": "machine-confirmed",
            },
            "# Bad\n\n```python\nassert 1 == 2\n```\n",
        ),
    )
    promote_to_human_reviewed(bad_card, "alice")
    res_probe_fail = runner.invoke(app, ["probe", str(bad_card), "--vault", str(vault)])
    assert res_probe_fail.exit_code == 1
    assert "trust_tier: unverified" in bad_card.read_text(encoding="utf-8")


def test_rebuild_indexes_idempotent(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    assert runner.invoke(app, ["scaffold", "vault", str(vault)]).exit_code == 0
    runner.invoke(app, ["add-goal", str(vault), "--title", "Goal One"])
    written = rebuild_vault_indexes(vault)
    assert all(p.exists() for p in written)
    assert validate_vault_okf(vault).passed
