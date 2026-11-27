"""Shared data models and diagnostic helpers for validators and pipelines."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Severity = Literal["error", "warning", "info"]


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """Deterministic validation finding with an embedded repair hint."""

    file: str
    code: str
    severity: Severity
    message: str
    hint: str = ""

    def format_line(self) -> str:
        """Render a concise, human- and agent-readable diagnostic line."""
        prefix = f"[{self.severity.upper()}] {self.code} ({self.file}): {self.message}"
        return f"{prefix} -> Fix: {self.hint}" if self.hint else prefix


@dataclass(slots=True)
class ValidationReport:
    """Aggregated result from one or more deterministic validators."""

    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == "warning")

    @property
    def passed(self) -> bool:
        return self.error_count == 0

    def extend(self, items: list[Diagnostic]) -> None:
        self.diagnostics.extend(items)
