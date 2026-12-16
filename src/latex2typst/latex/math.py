"""Our own math parser: the source of one formula -> tokens.

pylatexenc only finds where a formula starts and ends. The lexer reads the
original source between those two positions, so spans need no correction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from latex2typst.diagnostics import Span
from latex2typst.latex.errors import LatexSyntaxError

_COMMAND_WORD = re.compile(r"[A-Za-z]+")


class TokenKind(StrEnum):
    CHAR = "character"
    COMMAND = "command"
    OPEN = "{"
    CLOSE = "}"
    SUP = "^"
    SUB = "_"
    PRIME = "'"
    ALIGN = "&"
    ROW_END = r"\\"
    END = "end of math"


_SPECIAL = {
    str(kind): kind
    for kind in (
        TokenKind.OPEN,
        TokenKind.CLOSE,
        TokenKind.SUP,
        TokenKind.SUB,
        TokenKind.PRIME,
        TokenKind.ALIGN,
    )
}


@dataclass(frozen=True)
class Token:
    kind: TokenKind
    value: str
    """The source text; for a command, its name without the backslash."""
    span: Span
    spaced: bool = False
    """Whether there is a space before it: ``\\\\[2pt]`` is not ``\\\\ [0,1)``."""


class Lexer:
    """Reads the tokens of one formula, which ends at ``end`` in ``source``.

    It reads one token at a time from any position instead of the whole formula
    at once. The parser can then leave ``\\text{...}``, which is not math, to
    pylatexenc and go on after it.
    """

    def __init__(self, source: str, end: int, file: str) -> None:
        self.source = source
        self.end = end
        self.file = file

    def token(self, pos: int) -> Token:
        """The first token at or after ``pos``; the next one is at its span's end."""
        start = self._skip_space(pos)
        spaced = self._has_space(pos, start)
        if start >= self.end:
            return Token(TokenKind.END, "", self._span(self.end, self.end), spaced)
        char = self.source[start]
        if char == "\\":
            return self._command(start, spaced)
        span = self._span(start, start + 1)
        if char == "$":
            raise LatexSyntaxError("unexpected '$' inside math", span)
        return Token(_SPECIAL.get(char, TokenKind.CHAR), char, span, spaced)

    def _command(self, start: int, spaced: bool) -> Token:
        word = _COMMAND_WORD.match(self.source, start + 1, self.end)
        stop = word.end() if word else start + 2
        span = self._span(start, min(stop, self.end))
        if stop > self.end:
            raise LatexSyntaxError("expected a command name after '\\'", span)
        name = self.source[start + 1 : stop]
        if name == "\\":
            return Token(TokenKind.ROW_END, r"\\", span, spaced)
        if name in ("(", ")", "[", "]"):
            raise LatexSyntaxError(f"unexpected '\\{name}' inside math", span)
        if name.isspace():  # a backslash at a line end is the same as "\ "
            name = " "
        return Token(TokenKind.COMMAND, name, span, spaced)

    def _skip_space(self, pos: int) -> int:
        """Skip spaces and comments. A blank line is an error, as in TeX."""
        line_start: int | None = None  # set once the rest of a line was skipped
        while pos < self.end:
            char = self.source[pos]
            if char == "\n":
                if line_start is not None:
                    span = self._span(line_start, pos)
                    raise LatexSyntaxError("blank line inside math", span)
                pos += 1
                line_start = pos
            elif char == "%":
                # A comment takes its line end with it.
                newline = self.source.find("\n", pos, self.end)
                if newline == -1:
                    return self.end
                pos = newline + 1
                line_start = pos
            elif char.isspace():
                pos += 1
            else:
                break
        return pos

    def _has_space(self, start: int, stop: int) -> bool:
        # TeX also skips the indentation after a comment, so only what is
        # before the first comment counts.
        return stop > start and self.source[start] != "%"

    def _span(self, start: int, end: int) -> Span:
        return Span(self.file, start, end)
