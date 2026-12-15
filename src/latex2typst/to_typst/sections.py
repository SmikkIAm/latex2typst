"""Headings: ``Heading(n)`` -> ``= Title`` with ``n`` equals signs.

Typst headings are unnumbered by default, LaTeX sections are numbered. If any
heading is numbered, the document gets one ``#set heading(numbering: "1.")``
and each unnumbered (starred) heading becomes ``#heading(numbering: none)[..]``.
"""

from __future__ import annotations

from latex2typst import ir
from latex2typst.to_typst.text import inlines
from latex2typst.typst import ast as typst


def needs_numbering(blocks: list[ir.Block]) -> bool:
    return any(isinstance(b, ir.Heading) and b.numbered for b in blocks)


def numbering_rule() -> typst.SetRule:
    return typst.SetRule("heading", [typst.Arg("numbering", typst.Str("1."))])


def heading(block: ir.Heading, *, numbering_on: bool) -> list[typst.Node]:
    # A Typst heading ends at the line end, so the title must stay on one line.
    body = inlines(block.content, single_line=True)
    if numbering_on and not block.numbered:
        args = [typst.Arg("numbering", typst.NoneLit())]
        if block.level > 1:  # the function form defaults to level 1
            args.insert(0, typst.Arg("level", typst.Int(block.level)))
        return [typst.FuncCall("heading", args, [body], span=block.span)]
    return [typst.Heading(block.level, body, span=block.span)]
