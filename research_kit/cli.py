"""Unified Typer CLI for Scientific Research OS validators and pipelines."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Literal

import copier
import typer
from rich.console import Console
from rich.table import Table

from research_kit.config import ResearchOSConfig
from research_kit.design_tokens.compile_tokens import compile_tokens
from research_kit.models import Diagnostic
from research_kit.pipelines.backup_and_doctor import run_backup, run_doctor, run_maintain
from research_kit.pipelines.book_capsule import (
    init_book_capsule,
    split_book_source,
    sync_book_companion_repo,
)
from research_kit.pipelines.deck_builder import build_deck_pptx
from research_kit.pipelines.feynman_probe import run_feynman_probe
from research_kit.pipelines.figure_catalog import FigureOrigin, register_figure
from research_kit.pipelines.goals import add_project_goal, list_project_goals
from research_kit.pipelines.graduate import graduate_project
from research_kit.pipelines.myst_xref import build_vault_xref, compile_paper_typst_pdf
from research_kit.pipelines.search_index import (
    build_fts_index,
    exact_lookup,
    fts_search,
    graph_neighbors,
    qmd_search_or_fallback,
)
from research_kit.pipelines.vault_indexes import rebuild_vault_indexes
from research_kit.pipelines.zotero_sync import sync_from_json_file, sync_zotero_items
from research_kit.validators.check_boundaries import Actor, check_paths_for_actor, get_staged_paths
from research_kit.validators.disclosure_log import (
    append_disclosure_entry,
    render_disclosure_statement,
)
from research_kit.validators.lint_figures import lint_plot_script, lint_png_file, lint_svg_file
from research_kit.validators.lint_slop import lint_vault_slop
from research_kit.validators.validate_okf import (
    downgrade_if_hash_stale,
    promote_to_human_reviewed,
    validate_book_capsule,
    validate_vault_okf,
)

app = typer.Typer(
    name="research-kit",
    help="Deterministic guardrails, Zotero->OKF pipelines, Book Capsules, and Figure Vault CLI.",
    no_args_is_help=True,
)
console = Console()

_TEMPLATES_ROOT = Path(__file__).resolve().parent.parent / "templates"


def _infer_vault_from_wiki_file(file: Path) -> Path | None:
    resolved = file.resolve()
    for parent in resolved.parents:
        if parent.name.lower() == "wiki":
            return parent.parent
    return None


@app.command("compile-tokens")
def cmd_compile_tokens() -> None:
    """Compile research_kit/design_tokens/tokens.yml into .mplstyle, MyST, Slide, and Veusz."""
    paths = compile_tokens()
    for p in paths:
        console.print(f"[green]Compiled[/green] {p.as_posix()}")


@app.command("validate-vault")
def cmd_validate_vault(
    vault: Annotated[Path, typer.Argument(help="Path to OKF v0.3 vault root.")] = Path(
        "vault-starter"
    ),
    write_queue: Annotated[
        bool, typer.Option("--write-queue", help="Update wiki/review-queue.md.")
    ] = False,
    downgrade_stale: Annotated[
        bool,
        typer.Option("--downgrade-stale", help="Auto-downgrade modified human-reviewed pages."),
    ] = False,
) -> None:
    """Run OKF v0.3 + No-AI-Slop validation across a vault and its Book Capsules."""
    cfg = ResearchOSConfig.load_for_vault(vault)
    books_sub = cfg.books_dir.replace("\\", "/").strip().strip("/") or "books"
    if downgrade_stale:
        for scan_root in (vault / "wiki", vault / books_sub):
            if scan_root.exists():
                for md in scan_root.rglob("*.md"):
                    if downgrade_if_hash_stale(md):
                        console.print(
                            f"[yellow]Downgraded stale trust_tier:[/yellow] {md.as_posix()}"
                        )

    okf_report = validate_vault_okf(vault, write_review_queue=write_queue)
    slop_report = lint_vault_slop(vault)
    diagnostics = okf_report.diagnostics + slop_report.diagnostics

    for diag in diagnostics:
        color = "red" if diag.severity == "error" else "yellow"
        console.print(f"[{color}]{diag.format_line()}[/{color}]")

    errors = okf_report.error_count + slop_report.error_count
    warnings = okf_report.warning_count + slop_report.warning_count
    console.print(f"Summary: {errors} error(s), {warnings} warning(s).")
    if errors > 0:
        raise typer.Exit(code=1)


@app.command("promote-trust")
def cmd_promote_trust(
    file: Annotated[Path, typer.Argument(help="Markdown file inside wiki/ to certify.")],
    human: Annotated[str, typer.Option("--human", help="Human researcher ID (e.g. bill).")],
) -> None:
    """Certify an OKF card as human-reviewed with a canonical body SHA-256 hash."""
    try:
        promote_to_human_reviewed(file, human)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc

    vault_root = _infer_vault_from_wiki_file(file)
    if vault_root is not None:
        validate_vault_okf(vault_root, write_review_queue=True)
    console.print(f"[green]Promoted[/green] {file.as_posix()} -> human-reviewed (human:{human})")


@app.command("lint-figure")
def cmd_lint_figure(
    target: Annotated[Path, typer.Argument(help="Python plot script, SVG, or PNG file.")],
    venue: Annotated[
        str, typer.Option("--venue", help="Target venue preset in tokens.yml.")
    ] = "dfg-a4",
) -> None:
    """Validate a plot script (.py), vector (.svg), or preview (.png) against tokens.yml."""
    suffix = target.suffix.lower()
    if suffix == ".py":
        report = lint_plot_script(target, venue=venue)
    elif suffix == ".svg":
        report = lint_svg_file(target, venue=venue)
    elif suffix == ".png":
        report = lint_png_file(target, venue=venue)
    else:
        console.print(f"[red]Unsupported figure extension: {suffix}[/red]")
        raise typer.Exit(code=2)

    for diag in report.diagnostics:
        color = "red" if diag.severity == "error" else "yellow"
        console.print(f"[{color}]{diag.format_line()}[/{color}]")
    if not report.passed:
        raise typer.Exit(code=1)
    console.print(f"[green]Figure passed[/green] ({target.as_posix()} @ {venue})")


@app.command("check-boundaries")
def cmd_check_boundaries(
    paths: Annotated[list[str] | None, typer.Argument(help="Paths to check.")] = None,
    staged: Annotated[bool, typer.Option("--staged", help="Check git-staged files.")] = False,
    actor: Annotated[
        Actor, typer.Option("--actor", help="Actor identity: agent|pipeline|human.")
    ] = "agent",
    cloud: Annotated[
        bool, typer.Option("--cloud/--local", help="Whether context uses cloud APIs.")
    ] = True,
    vault: Annotated[
        Path | None, typer.Option("--vault", help="Optional vault root for raw/ checks.")
    ] = None,
) -> None:
    """Enforce read-only raw/, books/*/source/, human-notes/ zones, and confidential/ air-gap."""
    target_paths = list(paths or [])
    if staged:
        target_paths.extend(get_staged_paths(Path.cwd()))
    report = check_paths_for_actor(target_paths, actor=actor, cloud_context=cloud, vault_root=vault)
    for diag in report.diagnostics:
        console.print(f"[red]{diag.format_line()}[/red]")
    if not report.passed:
        raise typer.Exit(code=1)
    console.print("[green]Boundary check passed.[/green]")


@app.command("sync-zotero")
def cmd_sync_zotero(
    vault: Annotated[Path, typer.Option("--vault", help="Target vault path.")] = Path(
        "vault-starter"
    ),
    config_file: Annotated[
        Path | None, typer.Option("--config", help="Optional research-os.yml.")
    ] = None,
    from_json: Annotated[
        Path | None,
        typer.Option("--from-json", help="Offline Zotero/BBT JSON bundle instead of Local API."),
    ] = None,
    extract_figures: Annotated[bool, typer.Option("--extract-figures/--no-extract-figures")] = True,
) -> None:
    """Deterministically stage Zotero papers, 6-color highlights, and PDFs into raw/papers/."""
    cfg = ResearchOSConfig.load_for_vault(vault, explicit_config=config_file)
    if from_json:
        summary = sync_from_json_file(
            vault,
            from_json,
            zotero_storage_dir=cfg.zotero_storage_dir,
            extract_figures=extract_figures,
        )
    else:
        summary = sync_zotero_items(
            vault,
            api_url=cfg.zotero_api_url,
            watch_collections=cfg.zotero_watch_collections,
            watch_tags=cfg.zotero_watch_tags,
            zotero_storage_dir=cfg.zotero_storage_dir,
            extract_figures=extract_figures,
        )
    offline_note = (
        f", {len(summary.offline_missing_pdfs)} offline PDF(s) missing"
        if summary.offline_missing_pdfs
        else ""
    )
    console.print(
        f"Zotero sync complete: {len(summary.staged_citekeys)} staged, "
        f"{len(summary.skipped_unchanged)} unchanged, "
        f"{summary.extracted_figures} figure(s) extracted{offline_note}."
    )


@app.command("register-figure")
def cmd_register_figure(
    fig_id: Annotated[str, typer.Option("--fig-id")],
    title: Annotated[str, typer.Option("--title")],
    claim: Annotated[str, typer.Option("--claim")],
    vault: Annotated[Path, typer.Option("--vault")] = Path("vault-starter"),
    origin: Annotated[FigureOrigin, typer.Option("--origin")] = "authored",
    venue: Annotated[str | None, typer.Option("--venue")] = None,
    palette: Annotated[str, typer.Option("--palette")] = "okabe-ito",
    source_file: Annotated[Path | None, typer.Option("--source")] = None,
    svg_file: Annotated[Path | None, typer.Option("--svg")] = None,
    pdf_file: Annotated[Path | None, typer.Option("--pdf")] = None,
    png_file: Annotated[Path | None, typer.Option("--png")] = None,
    citekey: Annotated[str, typer.Option("--citekey")] = "",
    variables: Annotated[list[str] | None, typer.Option("--variable", "--variables")] = None,
    tags: Annotated[list[str] | None, typer.Option("--tag", "--tags")] = None,
    git_repo: Annotated[str, typer.Option("--git-repo")] = "",
    git_sha: Annotated[str, typer.Option("--git-sha")] = "",
) -> None:
    """Register an authored or extracted figure into the Lifelong Figure Vault."""
    cfg = ResearchOSConfig.load_for_vault(vault)
    resolved_venue = venue or cfg.default_venue
    diags: list[Diagnostic] = []
    try:
        card = register_figure(
            vault,
            fig_id=fig_id,
            title=title,
            claim=claim,
            origin=origin,
            venue_preset=resolved_venue,
            palette=palette,
            source_file=source_file,
            svg_file=svg_file,
            pdf_file=pdf_file,
            png_file=png_file,
            source_citekey=citekey,
            variables=list(variables or []),
            tags=list(tags or []),
            git_repo=git_repo,
            git_sha=git_sha,
            diagnostics_out=diags,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    for diag in diags:
        if diag.severity != "error":
            console.print(f"[yellow]{diag.format_line()}[/yellow]")
    console.print(f"[green]Registered figure card:[/green] {card.as_posix()}")


@app.command("init-book")
def cmd_init_book(
    book_id: Annotated[str, typer.Option("--book-id")],
    title: Annotated[str, typer.Option("--title")],
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
    citekey: Annotated[str, typer.Option("--citekey")] = "",
    source: Annotated[Path | None, typer.Option("--source")] = None,
    github: Annotated[str, typer.Option("--github")] = "",
    clone: Annotated[bool, typer.Option("--clone")] = False,
    with_sqlite: Annotated[bool, typer.Option("--with-sqlite")] = False,
) -> None:
    """Initialize a self-contained, extensible Book Capsule under `<vault>/books/<book-id>/`."""
    cfg = ResearchOSConfig.load_for_vault(vault)
    try:
        book_dir = init_book_capsule(
            vault,
            book_id=book_id,
            title=title,
            citekey=citekey,
            source_file=source,
            github_url=github,
            clone_repo=clone,
            with_sqlite=with_sqlite,
            ocr_backend=cfg.ocr_backend,
            books_subdir=cfg.books_dir,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Initialized Book Capsule:[/green] {book_dir.as_posix()}")


@app.command("split-book")
def cmd_split_book(
    book_dir: Annotated[Path, typer.Argument(help="Path to `books/<book-id>/` directory.")],
    ocr_backend: Annotated[str, typer.Option("--ocr-backend")] = "pymupdf4llm",
) -> None:
    """Split `source/book.pdf` or `.epub` inside a Book Capsule into chapter markdown files."""
    try:
        res = split_book_source(book_dir, ocr_backend=ocr_backend)
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    console.print(
        f"[green]Split {res['chapters']} chapter(s)[/green] -> {res['book_map'].as_posix()}"
    )


@app.command("sync-book-repo")
def cmd_sync_book_repo(
    book_dir: Annotated[Path, typer.Argument(help="Path to `books/<book-id>/` directory.")],
    github: Annotated[str, typer.Option("--github")] = "",
) -> None:
    """Clone or update the book's companion GitHub repo and pin its commit SHA in `book.yml`."""
    try:
        sha = sync_book_companion_repo(book_dir, github_url=github)
    except (ValueError, RuntimeError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Synced companion repo[/green] -> pinned commit `{sha}`")


@app.command("validate-book")
def cmd_validate_book(
    book_dir: Annotated[Path, typer.Argument(help="Path to `books/<book-id>/` directory.")],
    vault: Annotated[Path | None, typer.Option("--vault")] = None,
) -> None:
    """Validate a Book Capsule (`book.yml` and `chapters/*.md` OKF frontmatter/links)."""
    rep = validate_book_capsule(book_dir, vault_root=vault)
    for diag in rep.diagnostics:
        color = "red" if diag.severity == "error" else "yellow"
        console.print(f"[{color}]{diag.format_line()}[/{color}]")
    console.print(
        f"Book Capsule summary: {rep.error_count} error(s), {rep.warning_count} warning(s)."
    )
    if not rep.passed:
        raise typer.Exit(code=1)


@app.command("doctor")
def cmd_doctor(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
) -> None:
    """Run zero-daemon environment, Zotero API, gitignore, and tool preflight checks."""
    checks, report = run_doctor(vault)
    table = Table(title=f"Research OS Doctor ({vault.as_posix()})")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Detail")
    for c in checks:
        table.add_row(c["check"], c["status"], c["detail"])
    console.print(table)
    for diag in report.diagnostics:
        color = "red" if diag.severity == "error" else "yellow"
        console.print(f"[{color}]{diag.format_line()}[/{color}]")
    if not report.passed:
        raise typer.Exit(code=1)


@app.command("maintain")
def cmd_maintain(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
) -> None:
    """Run deterministic zero-LLM maintenance (trust downgrade, indexes, FTS5, xref, validate)."""
    summary = run_maintain(vault)
    console.print(
        f"[green]Maintenance complete:[/green] {summary['downgraded']} downgraded, "
        f"{summary['indexed']} indexed, {summary['errors']} error(s), "
        f"{summary['warnings']} warning(s)."
    )
    if int(summary["errors"]) > 0:
        raise typer.Exit(code=1)


@app.command("backup")
def cmd_backup(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
    remote: Annotated[str, typer.Option("--remote")] = "",
    zotero_sqlite: Annotated[Path | None, typer.Option("--zotero-sqlite")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run/--execute")] = False,
) -> None:
    """Snapshot `zotero.sqlite` safely and archive binary/air-gap folders via restic or rclone."""
    cfg = ResearchOSConfig.load_for_vault(vault)
    chosen_remote = remote or cfg.backup_remote
    try:
        res = run_backup(
            vault,
            remote=chosen_remote,
            zotero_sqlite=zotero_sqlite,
            dry_run=dry_run,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    mode_lbl = "DRY-RUN" if res["dry_run"] else "EXECUTED"
    console.print(
        f"[green]Backup ({mode_lbl}):[/green] {res['file_count']} file(s), "
        f"{res['total_bytes']} byte(s), snapshot={res['snapshot'] or 'none'}"
    )


@app.command("index-vault")
def cmd_index_vault(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
) -> None:
    """Build or update local SQLite FTS5 index for instant BM25 retrieval."""
    _cfg = ResearchOSConfig.load_for_vault(vault)
    updated = build_fts_index(vault)
    console.print(f"[green]Indexed[/green] {updated} updated file(s) in {vault.as_posix()}/.cache/")


@app.command("rebuild-indexes")
def cmd_rebuild_indexes(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
) -> None:
    """Regenerate deterministic `wiki/index.md`, `wiki/figures/index.md`, and `review-queue.md`."""
    _cfg = ResearchOSConfig.load_for_vault(vault)
    written = rebuild_vault_indexes(vault)
    for p in written:
        console.print(f"[green]Rebuilt[/green] {p.as_posix()}")


@app.command("build-xref")
def cmd_build_xref(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
) -> None:
    """Generate `wiki/myst.xref.json` for cross-plane MyST figure and concept transclusion."""
    _cfg = ResearchOSConfig.load_for_vault(vault)
    xref_path = build_vault_xref(vault)
    console.print(f"[green]Built MyST xref manifest:[/green] {xref_path.as_posix()}")


@app.command("compile-paper")
def cmd_compile_paper(
    paper_dir: Annotated[Path, typer.Argument(help="Path to Plane 2 paper/ directory.")],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    template: Annotated[Path | None, typer.Option("--template")] = None,
) -> None:
    """Compile Plane 2 `main.md` into `build/paper.pdf` via the `dfg-a4` Typst template."""
    try:
        pdf_path = compile_paper_typst_pdf(paper_dir, output_pdf=output, template_typ=template)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Compiled PDF:[/green] {pdf_path.as_posix()}")


@app.command("graduate")
def cmd_graduate(
    plane2_dir: Annotated[Path, typer.Argument(help="Path to Plane 2 project directory.")],
    vault: Annotated[Path, typer.Option("--vault")] = Path("vault-starter"),
    tag: Annotated[str, typer.Option("--tag")] = "",
    doi: Annotated[str, typer.Option("--doi")] = "",
    allow_dirty: Annotated[bool, typer.Option("--allow-dirty")] = False,
) -> None:
    """Distill Plane 2 figures and synthesis results upward into Plane 1 OKF vault."""
    cfg = ResearchOSConfig.load_for_vault(vault)
    try:
        res = graduate_project(
            plane2_dir,
            vault,
            tag=tag,
            doi=doi,
            allow_dirty=allow_dirty,
            researcher_id=cfg.researcher_id,
        )
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    console.print(
        f"[green]Graduated[/green] {plane2_dir.name} ({res['git_sha']}) -> {res['synthesis']}"
    )


@app.command("build-deck")
def cmd_build_deck(
    deck_yml: Annotated[Path, typer.Argument(help="Path to declarative deck.yml.")],
    vault: Annotated[Path | None, typer.Option("--vault")] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    qa: Annotated[bool, typer.Option("--qa/--no-qa")] = True,
    require_qa: Annotated[bool, typer.Option("--require-qa")] = False,
    soffice_bin: Annotated[str | None, typer.Option("--soffice")] = None,
) -> None:
    """Lint `deck.yml`, build editable `chair-slide-16x9` `.pptx`, and render QA PNGs."""
    try:
        pptx_path, qa_pngs, report = build_deck_pptx(
            deck_yml,
            output_pptx=output,
            vault_root=vault,
            run_qa=qa,
            require_qa=require_qa,
            soffice_bin=soffice_bin,
        )
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc

    for diag in report.diagnostics:
        color = "red" if diag.severity == "error" else "yellow"
        console.print(f"[{color}]{diag.format_line()}[/{color}]")
    if not report.passed:
        raise typer.Exit(code=1)
    console.print(f"[green]Built deck:[/green] {pptx_path.as_posix()} ({len(qa_pngs)} QA PNG(s))")


@app.command("probe")
def cmd_probe(
    card: Annotated[Path, typer.Argument(help="Path to OKF card containing python/sympy probe.")],
    vault: Annotated[Path | None, typer.Option("--vault")] = None,
) -> None:
    """Run embedded Python/SymPy Feynman-probe checks on an OKF card."""
    researcher_id = "researcher"
    if vault is not None:
        researcher_id = ResearchOSConfig.load_for_vault(vault).researcher_id
    passed, messages = run_feynman_probe(card, vault_root=vault, researcher_id=researcher_id)
    for msg in messages:
        color = "green" if passed else "red"
        console.print(f"[{color}]{msg}[/{color}]")
    if not passed:
        raise typer.Exit(code=1)


@app.command("add-goal")
def cmd_add_goal(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")],
    title: Annotated[str, typer.Option("--title")],
    slug: Annotated[str, typer.Option("--slug")] = "",
    venue: Annotated[str, typer.Option("--venue")] = "dfg-a4",
    question: Annotated[list[str] | None, typer.Option("--question", "-q")] = None,
    plane2_repo: Annotated[str, typer.Option("--plane2-repo")] = "",
) -> None:
    """Register a `ProjectGoal` OKF card under `wiki/goals/`."""
    cfg = ResearchOSConfig.load_for_vault(vault)
    card = add_project_goal(
        vault,
        title=title,
        slug=slug,
        target_venue=venue,
        key_questions=list(question or []),
        plane2_repo=plane2_repo,
        researcher_id=cfg.researcher_id,
    )
    console.print(f"[green]Added goal:[/green] {card.as_posix()}")


@app.command("list-goals")
def cmd_list_goals(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")] = Path("vault-starter"),
    status: Annotated[str, typer.Option("--status")] = "active",
) -> None:
    """List ProjectGoal cards in `wiki/goals/`."""
    goals = list_project_goals(vault, status_filter=status)
    table = Table(title=f"Project Goals ({status})")
    table.add_column("Goal ID")
    table.add_column("Title")
    table.add_column("Venue")
    table.add_column("Questions")
    for g in goals:
        table.add_row(g["goal_id"], g["title"], g["target_venue"], str(len(g["key_questions"])))
    console.print(table)


@app.command("scaffold")
def cmd_scaffold(
    kind: Annotated[Literal["vault", "project", "book-lab"], typer.Argument()],
    dest: Annotated[Path, typer.Argument(help="Destination directory to create.")],
    data: Annotated[list[str] | None, typer.Option("--data", "-d")] = None,
    defaults: Annotated[bool, typer.Option("--defaults/--prompt")] = True,
    overwrite: Annotated[bool, typer.Option("--overwrite")] = False,
) -> None:
    """Scaffold a Plane 1 vault, Plane 2 project, or Book Capsule via Copier."""
    tpl_map = {
        "vault": _TEMPLATES_ROOT / "plane1-vault",
        "project": _TEMPLATES_ROOT / "plane2-project",
        "book-lab": _TEMPLATES_ROOT / "book-lab",
    }
    tpl_dir = tpl_map[kind]
    parsed_data: dict[str, str] = {}
    for item in data or []:
        if "=" not in item:
            console.print(f"[red]Invalid --data '{item}', expected KEY=VALUE[/red]")
            raise typer.Exit(code=2)
        k, v = item.split("=", 1)
        parsed_data[k.strip()] = v.strip()

    copier.run_copy(
        str(tpl_dir),
        str(dest),
        data=parsed_data,
        defaults=defaults,
        overwrite=overwrite,
        unsafe=False,
    )
    console.print(f"[green]Scaffolded {kind}:[/green] {dest.as_posix()}")


@app.command("search")
def cmd_search(
    vault: Annotated[Path, typer.Argument(help="Path to OKF vault.")],
    query: Annotated[str, typer.Argument(help="Search query, citekey, or page stem.")],
    mode: Annotated[Literal["bm25", "exact", "graph", "hybrid"], typer.Option("--mode")] = "bm25",
    limit: Annotated[int, typer.Option("--limit")] = 10,
    as_json: Annotated[bool, typer.Option("--json", help="Emit raw JSON results.")] = False,
) -> None:
    """Execute Four-Route local retrieval (exact, graph, bm25, or hybrid)."""
    _cfg = ResearchOSConfig.load_for_vault(vault)
    if mode == "graph":
        neighbors = graph_neighbors(vault, query)
        if as_json:
            typer.echo(json.dumps(neighbors, indent=2))
        else:
            console.print(f"Outbound links: {neighbors['outbound']}")
            console.print(f"Inbound backlinks: {neighbors['inbound']}")
        return

    if mode == "exact":
        hits = exact_lookup(vault, query)
    elif mode == "hybrid":
        hits = qmd_search_or_fallback(vault, query, mode="hybrid", limit=limit)
    else:
        hits = fts_search(vault, query, limit=limit)

    if as_json:
        typer.echo(
            json.dumps(
                [
                    {
                        "path": h.path,
                        "type": h.doc_type,
                        "trust": h.trust_tier,
                        "snippet": h.snippet,
                    }
                    for h in hits
                ],
                indent=2,
            )
        )
        return

    table = Table(title=f"Search ({mode}): {query}")
    table.add_column("Path")
    table.add_column("Type")
    table.add_column("Trust")
    table.add_column("Snippet")
    for h in hits:
        table.add_row(h.path, h.doc_type, h.trust_tier, h.snippet)
    console.print(table)


@app.command("log-disclosure")
def cmd_log_disclosure(
    model: Annotated[str, typer.Option("--model")],
    task: Annotated[str, typer.Option("--task")],
    vault: Annotated[Path | None, typer.Option("--vault")] = None,
    log_path: Annotated[Path | None, typer.Option("--log")] = None,
    harness: Annotated[str, typer.Option("--harness")] = "antigravity",
    scope: Annotated[list[str] | None, typer.Option("--scope")] = None,
    compliance_tier: Annotated[str, typer.Option("--compliance-tier")] = "amber-disclosed",
    human_reviewer: Annotated[str | None, typer.Option("--human-reviewer")] = None,
) -> None:
    """Append an AI usage entry to AI_DISCLOSURE_LOG.tsv."""
    resolved_vault = vault or Path(".")
    cfg = (
        ResearchOSConfig.load_for_vault(resolved_vault) if vault is not None else ResearchOSConfig()
    )
    target_log = log_path or (
        (vault / "AI_DISCLOSURE_LOG.tsv") if vault is not None else Path("AI_DISCLOSURE_LOG.tsv")
    )
    reviewer = human_reviewer or (cfg.researcher_id if vault is not None else "pending")
    append_disclosure_entry(
        target_log,
        harness=harness,
        model=model,
        task=task,
        scope_paths=list(scope or []),
        compliance_tier=compliance_tier,
        human_reviewer=reviewer,
    )
    console.print(f"[green]Logged disclosure entry[/green] to {target_log.as_posix()}")


@app.command("render-disclosure")
def cmd_render_disclosure(
    log_path: Annotated[Path, typer.Option("--log")] = Path("AI_DISCLOSURE_LOG.tsv"),
    publisher: Annotated[str, typer.Option("--publisher")] = "dfg",
) -> None:
    """Render a publisher-compliant AI disclosure paragraph from AI_DISCLOSURE_LOG.tsv."""
    console.print(render_disclosure_statement(log_path, publisher=publisher))


if __name__ == "__main__":
    app()
