"""Executable Feynman-Probe verification runner for OKF v0.3 concept/method cards."""

from __future__ import annotations

import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

from research_kit.frontmatter import dump_frontmatter, read_markdown_with_frontmatter, write_utf8_lf
from research_kit.pipelines.vault_indexes import append_sharded_log

_PROBE_BLOCK_RE = re.compile(r"```(?:python|sympy)\s*\r?\n(.*?)\r?\n```", re.DOTALL)


def _infer_vault(card_path: Path) -> Path | None:
    resolved = card_path.resolve()
    for parent in resolved.parents:
        if parent.name.lower() == "wiki":
            return parent.parent
    return None


def run_feynman_probe(
    card_path: Path,
    *,
    vault_root: Path | None = None,
    researcher_id: str = "researcher",
    timeout_sec: float = 60.0,
) -> tuple[bool, list[str]]:
    """Execute python/sympy verification blocks (or probe_script) and stamp probe_status."""
    meta, body, err = read_markdown_with_frontmatter(card_path)
    if err or meta is None:
        return False, [err or f"Missing YAML frontmatter in {card_path}"]

    resolved_vault = vault_root or _infer_vault(card_path)
    blocks = _PROBE_BLOCK_RE.findall(body)
    probe_script_rel = str(meta.get("probe_script") or "").strip()

    scripts_to_run: list[tuple[str, str]] = [
        (f"block_{i + 1}", blk) for i, blk in enumerate(blocks)
    ]
    if probe_script_rel:
        base_dir = resolved_vault if resolved_vault is not None else card_path.parent
        script_path = base_dir / probe_script_rel
        if not script_path.exists():
            return False, [f"Configured probe_script not found: {probe_script_rel}"]
        scripts_to_run.append((probe_script_rel, script_path.read_text(encoding="utf-8")))

    if not scripts_to_run:
        return False, ["No ```python or ```sympy verification block or probe_script found in card."]

    messages: list[str] = []
    all_ok = True
    for label, code in scripts_to_run:
        try:
            proc = subprocess.run(
                [sys.executable, "-c", code],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=timeout_sec,
                check=False,
            )
            if proc.returncode == 0:
                out = proc.stdout.strip()
                messages.append(f"{label}: PASSED" + (f" ({out})" if out else ""))
            else:
                all_ok = False
                err_txt = (proc.stderr or proc.stdout).strip()
                messages.append(f"{label}: FAILED (exit {proc.returncode}): {err_txt}")
        except subprocess.TimeoutExpired:
            all_ok = False
            messages.append(f"{label}: FAILED (timeout after {timeout_sec}s)")

    meta["probe_status"] = "passed" if all_ok else "failed"
    meta["probe_ran_at"] = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    if not all_ok and meta.get("trust_tier") == "human-reviewed":
        meta["trust_tier"] = "unverified"
        meta.pop("verified_hash", None)
        meta["stale_reason"] = "Feynman probe failed"

    write_utf8_lf(card_path, dump_frontmatter(meta, body))
    if resolved_vault is not None:
        status_word = "PASSED" if all_ok else "FAILED"
        append_sharded_log(
            resolved_vault,
            researcher_id,
            f"Feynman probe {status_word} for `{card_path.name}`.",
        )

    return all_ok, messages
