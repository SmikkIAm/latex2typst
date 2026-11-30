"""Split LaTeX source into tokens.

The lexer follows TeX's own rules where they change what the parser sees:
spaces after a control word are skipped, ``%`` eats the rest of the line plus
the next line's indentation, and a blank line is a paragraph break.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class TokenKind(StrEnum):
    TEXT = "text"  # run of ordinary characters
    WS = "ws"  # whitespace with at most one newline
    PAR = "par"  # whitespace containing a blank line
    CMD = "cmd"  # \name or \<symbol>; value is the name without the backslash
    BGROUP = "bgroup"  # {
    EGROUP = "egroup"  # }
    LBRACKET = "lbracket"  # [
    RBRACKET = "rbracket"  # ]
    COMMENT = "comment"  # % ...; value is the text after %


@dataclass
class Token:
    kind: TokenKind
    value: str
    start: int
    end: int


_SINGLE = {
    "{": TokenKind.BGROUP,
    "}": TokenKind.EGROUP,
    "[": TokenKind.LBRACKET,
    "]": TokenKind.RBRACKET,
}
_TEXT_STOP = set("\\{}[]%") | set(" \t\n")


def _is_letter(c: str) -> bool:
    return c.isascii() and c.isalpha()


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i, n = 0, len(source)

    while i < n:
        c = source[i]

        if c == "\\":
            j = i + 1
            if j < n and _is_letter(source[j]):
                while j < n and _is_letter(source[j]):
                    j += 1
                tokens.append(Token(TokenKind.CMD, source[i + 1 : j], i, j))
                i = _skip_space_after_control_word(source, j)
            else:
                # Control symbol such as \% or \\ (or a lone trailing backslash).
                j = min(i + 2, n)
                tokens.append(Token(TokenKind.CMD, source[i + 1 : j], i, j))
                i = j

        elif c == "%":
            end = source.find("\n", i)
            end = n if end == -1 else end
            tokens.append(Token(TokenKind.COMMENT, source[i + 1 : end], i, end))
            # The comment also eats the newline and the next line's indentation.
            i = end
            if i < n:
                i += 1
                while i < n and source[i] in " \t":
                    i += 1

        elif c in " \t\n":
            j = i
            while j < n and source[j] in " \t\n":
                j += 1
            newlines = source.count("\n", i, j)
            after_comment = bool(tokens) and tokens[-1].kind == TokenKind.COMMENT
            # A newline right after a comment means the line was blank.
            is_par = newlines >= 2 or (after_comment and newlines >= 1)
            kind = TokenKind.PAR if is_par else TokenKind.WS
            tokens.append(Token(kind, source[i:j], i, j))
            i = j

        elif c in _SINGLE:
            tokens.append(Token(_SINGLE[c], c, i, i + 1))
            i += 1

        else:
            j = i
            while j < n and source[j] not in _TEXT_STOP:
                j += 1
            tokens.append(Token(TokenKind.TEXT, source[i:j], i, j))
            i = j

    return tokens


def _skip_space_after_control_word(source: str, i: int) -> int:
    """TeX drops spaces and one line end after ``\\name``, but not a blank line."""
    n = len(source)
    while i < n and source[i] in " \t":
        i += 1
    if i < n and source[i] == "\n":
        j = i + 1
        while j < n and source[j] in " \t":
            j += 1
        if j < n and source[j] == "\n":
            return i  # a blank line follows: keep it as a paragraph break
        return j
    return i
