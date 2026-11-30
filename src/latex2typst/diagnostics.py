"""Warnings and errors with source spans, shared by every stage."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


@dataclass(frozen=True)
class Span:
    """A half-open range ``[start, end)`` of character offsets in a source file."""

    file: str
    start: int
    end: int


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class Diagnostic:
    severity: Severity
    message: str
    span: Span | None = None


@dataclass
class Diagnostics:
    """Collects diagnostics from all stages of one conversion."""

    items: list[Diagnostic] = field(default_factory=list)

    def info(self, message: str, span: Span | None = None) -> None:
        self.items.append(Diagnostic(Severity.INFO, message, span))

    def warning(self, message: str, span: Span | None = None) -> None:
        self.items.append(Diagnostic(Severity.WARNING, message, span))

    def error(self, message: str, span: Span | None = None) -> None:
        self.items.append(Diagnostic(Severity.ERROR, message, span))

    def of(self, severity: Severity) -> list[Diagnostic]:
        return [d for d in self.items if d.severity == severity]

    @property
    def has_errors(self) -> bool:
        return any(d.severity == Severity.ERROR for d in self.items)

    def render(self, source: str) -> str:
        """Format every diagnostic as ``file:line:col: severity: message``."""
        return "\n".join(format_diagnostic(d, source) for d in self.items)


def line_col(source: str, offset: int) -> tuple[int, int]:
    """1-based line and column of ``offset`` in ``source``."""
    line = source.count("\n", 0, offset) + 1
    col = offset - (source.rfind("\n", 0, offset) + 1) + 1
    return line, col


def format_diagnostic(diag: Diagnostic, source: str) -> str:
    if diag.span is None:
        return f"{diag.severity}: {diag.message}"
    line, col = line_col(source, diag.span.start)
    return f"{diag.span.file}:{line}:{col}: {diag.severity}: {diag.message}"
