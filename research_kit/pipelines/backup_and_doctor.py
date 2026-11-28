"""Zero-daemon system doctor, Zotero SQLite snapshot, backup, and scheduled maintenance."""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import httpx

from research_kit.config import ResearchOSConfig
from research_kit.models import Diagnostic, ValidationReport
from research_kit.pipelines.myst_xref import build_vault_xref
from research_kit.pipelines.search_index import build_fts_index
from research_kit.pipelines.vault_indexes import rebuild_vault_indexes
from research_kit.validators.lint_slop import lint_vault_slop
from research_kit.validators.validate_okf import downgrade_if_hash_stale, validate_vault_okf


def _check_tool(name: str, win_fallback: Path | None = None) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    if win_fallback and win_fallback.exists():
        return str(win_fallback)
    return None


def run_doctor(vault_root: Path) -> tuple[list[dict[str, str]], ValidationReport]:
    """Run zero-daemon environment and vault preflight diagnostics."""
    report = ValidationReport()
    checks: list[dict[str, str]] = []
    cfg = ResearchOSConfig.load_for_vault(vault_root)

    tool_specs: list[tuple[str, bool, Path | None]] = [
        ("git", True, None),
        ("python", True, None),
        ("pixi", False, Path.home() / ".pixi" / "bin" / "pixi.exe"),
        ("typst", False, None),
        ("pandoc", False, None),
        ("soffice", False, Path("C:/Program Files/LibreOffice/program/soffice.exe")),
        ("rclone", False, None),
        ("restic", False, None),
        ("qmd", False, None),
    ]
    for tool_name, required, fallback in tool_specs:
        located = _check_tool(tool_name, fallback)
        status = "ok" if located else ("missing-required" if required else "missing-optional")
        checks.append({"check": f"tool:{tool_name}", "status": status, "detail": located or "n/a"})
        if not located and required:
            report.diagnostics.append(
                Diagnostic(
                    file=tool_name,
                    code="DOCTOR-MISSING-TOOL",
                    severity="error",
                    message=f"Required tool '{tool_name}' not found on PATH.",
                    hint=f"Install '{tool_name}' and ensure it is on PATH.",
                )
            )

    # Check optional in-process vision/embedding package (no server)
    try:
        import fastembed  # noqa: F401

        fe_status = "installed (in-process)"
    except ImportError:
        fe_status = "not-installed (optional vision env)"
    checks.append({"check": "pkg:fastembed", "status": "ok", "detail": fe_status})

    # Probe Zotero Local API (informational only)
    zot_detail = "unreachable (Zotero closed or Local API off)"
    try:
        with httpx.Client(timeout=1.5) as client:
            resp = client.get(f"{cfg.zotero_api_url.rstrip('/')}/api/users/0/collections")
            zot_detail = "reachable" if resp.status_code == 200 else f"http {resp.status_code}"
    except httpx.HTTPError:
        pass
    checks.append({"check": "zotero:local-api", "status": "info", "detail": zot_detail})

    # Check .gitignore confidential/ & .gitattributes LF safety
    gi = vault_root / ".gitignore"
    if gi.exists() and "confidential/" in gi.read_text(encoding="utf-8"):
        checks.append(
            {"check": "vault:gitignore", "status": "ok", "detail": "confidential/ ignored"}
        )
    else:
        checks.append({"check": "vault:gitignore", "status": "warning", "detail": "missing rule"})
        report.diagnostics.append(
            Diagnostic(
                file=gi.as_posix(),
                code="DOCTOR-GITIGNORE-CONFIDENTIAL",
                severity="warning",
                message="Vault .gitignore does not explicitly exclude confidential/.",
                hint="Add 'confidential/' and 'books/*/source/*.pdf' to vault .gitignore.",
            )
        )

    ga = vault_root / ".gitattributes"
    if not ga.exists():
        ga = Path(".gitattributes")
    checks.append(
        {
            "check": "repo:gitattributes",
            "status": "ok" if ga.exists() else "warning",
            "detail": ga.as_posix() if ga.exists() else "missing",
        }
    )

    return checks, report


def snapshot_zotero_sqlite(sqlite_src: Path, dest_snapshot: Path) -> Path:
    """Create a hot, lock-safe read-only SQLite backup snapshot of `zotero.sqlite`."""
    if not sqlite_src.exists():
        raise FileNotFoundError(f"Zotero SQLite database not found: {sqlite_src}")
    dest_snapshot.parent.mkdir(parents=True, exist_ok=True)
    uri = f"file:{sqlite_src.resolve().as_posix()}?mode=ro"
    src_conn = sqlite3.connect(uri, uri=True)
    dst_conn = sqlite3.connect(str(dest_snapshot))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return dest_snapshot


def run_backup(
    vault_root: Path,
    *,
    remote: str = "",
    zotero_sqlite: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Safely back up gitignored PDFs, book sources, confidential/, and zotero.sqlite snapshot."""
    target_remote = remote.strip()
    if target_remote:
        remote_cand = Path(target_remote)
        if (remote_cand / ".git").exists() or ".git" in remote_cand.parts:
            raise ValueError("Never point backup directly into a live .git directory.")

    cfg = ResearchOSConfig.load_for_vault(vault_root)
    books_rel = cfg.books_dir.replace("\\", "/").strip().strip("/") or "books"

    targets: list[Path] = []
    for cand in (
        vault_root / "raw" / "papers",
        vault_root / "confidential",
    ):
        if cand.exists():
            targets.append(cand)

    books_dir = vault_root / books_rel
    if books_dir.exists():
        for src_dir in sorted(books_dir.glob("*/source")):
            if src_dir.is_dir():
                targets.append(src_dir)

    snapshot_path: Path | None = None
    if zotero_sqlite is not None:
        snapshot_path = snapshot_zotero_sqlite(
            zotero_sqlite, vault_root / ".cache" / "zotero-backup.sqlite"
        )
        targets.append(snapshot_path)

    file_count = 0
    total_bytes = 0
    for t in targets:
        if t.is_file():
            file_count += 1
            total_bytes += t.stat().st_size
        elif t.is_dir():
            for f in t.rglob("*"):
                if f.is_file():
                    file_count += 1
                    total_bytes += f.stat().st_size

    executed = False
    if not dry_run and target_remote:
        if target_remote.startswith("restic:") or os.environ.get("RESTIC_REPOSITORY"):
            restic_bin = shutil.which("restic")
            if not restic_bin:
                raise FileNotFoundError("restic CLI not found on PATH.")
            repo_val = target_remote.removeprefix("restic:") or os.environ["RESTIC_REPOSITORY"]
            cmd = [restic_bin, "-r", repo_val, "backup", *[str(t) for t in targets]]
            proc = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", check=False
            )
            if proc.returncode != 0:
                raise RuntimeError(f"restic backup failed: {proc.stderr or proc.stdout}")
            executed = True
        else:
            rclone_bin = shutil.which("rclone")
            if not rclone_bin:
                raise FileNotFoundError("rclone CLI not found on PATH.")
            base_remote = target_remote.rstrip("/\\")
            sep = "" if base_remote.endswith(":") else "/"
            for t in targets:
                rel = (
                    t.parent.relative_to(vault_root).as_posix()
                    if t.is_file()
                    else t.relative_to(vault_root).as_posix()
                )
                dest = f"{base_remote}{sep}{rel}" if rel and rel != "." else base_remote
                proc = subprocess.run(
                    [rclone_bin, "copy", str(t), dest],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=False,
                )
                if proc.returncode != 0:
                    raise RuntimeError(f"rclone copy failed: {proc.stderr or proc.stdout}")
            executed = True

    return {
        "targets": [t.as_posix() for t in targets],
        "file_count": file_count,
        "total_bytes": total_bytes,
        "snapshot": snapshot_path.as_posix() if snapshot_path else None,
        "remote": target_remote,
        "dry_run": dry_run or not target_remote,
        "executed": executed,
    }


def run_maintain(vault_root: Path) -> dict[str, Any]:
    """Zero-LLM deterministic maintenance pass over wiki/ and books/*/chapters/."""
    cfg = ResearchOSConfig.load_for_vault(vault_root)
    books_rel = cfg.books_dir.replace("\\", "/").strip().strip("/") or "books"
    downgraded = 0
    for scan_root in [vault_root / "wiki", vault_root / books_rel]:
        if not scan_root.exists():
            continue
        for md in scan_root.rglob("*.md"):
            if downgrade_if_hash_stale(md):
                downgraded += 1

    rebuild_vault_indexes(vault_root)
    indexed = build_fts_index(vault_root)
    xref = build_vault_xref(vault_root)
    okf_rep = validate_vault_okf(vault_root, write_review_queue=True)
    slop_rep = lint_vault_slop(vault_root)

    return {
        "downgraded": downgraded,
        "indexed": indexed,
        "xref": xref.as_posix(),
        "errors": okf_rep.error_count + slop_rep.error_count,
        "warnings": okf_rep.warning_count + slop_rep.warning_count,
    }
