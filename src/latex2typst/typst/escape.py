"""Escaping for Typst markup. All escaping lives here and nowhere else."""

from __future__ import annotations

import re

# Characters that start markup anywhere in a line.
_ALWAYS = set("\\#$*_<>@[]`~")
# Markers that only mean something at the start of a line:
# = heading, - bullet, + numbered item, / term.
_LINE_START = set("=-+/")
_ENUM_MARKER = re.compile(r"^(\d+)\.")


def escape_markup(text: str, *, line_start: bool) -> str:
    out: list[str] = []
    for i, c in enumerate(text):
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if (
            c in _ALWAYS
            or (c == "/" and nxt in ("/", "*"))  # // and /* start comments
            or (c == "-" and nxt == "?")  # -? is a soft hyphen
        ):
            out.append("\\")
        out.append(c)
    escaped = "".join(out)
    if line_start:
        if escaped[:1] in _LINE_START:
            escaped = "\\" + escaped
        escaped = _ENUM_MARKER.sub(r"\1\\.", escaped)
    return escaped


def escape_string(text: str) -> str:
    """Escape the body of a ``"..."`` string literal."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def escape_comment(text: str) -> str:
    """Keep text from closing (or, since they nest, opening) a block comment."""
    return text.replace("*/", "* /").replace("/*", "/ *")
