"""The error for LaTeX that cannot be parsed, shared by both parsers."""

from __future__ import annotations

from latex2typst.diagnostics import Span


class LatexSyntaxError(Exception):
    def __init__(self, message: str, span: Span) -> None:
        super().__init__(message)
        self.message = message
        self.span = span
