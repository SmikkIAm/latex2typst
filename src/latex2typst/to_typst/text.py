"""Inline content and paragraphs."""

from __future__ import annotations

from latex2typst import ir
from latex2typst.typst import ast as typst


def inlines(content: list[ir.Inline], *, single_line: bool = False) -> list[typst.Node]:
    """Convert inline IR; ``single_line`` turns line ends into spaces."""
    result: list[typst.Node] = []
    for node in content:
        match node:
            case ir.Text(value=value):
                result.append(typst.Text(value, span=node.span))
            case ir.Space():
                result.append(typst.Space(span=node.span))
            case ir.SoftBreak():
                result.append(typst.Space(newline=not single_line, span=node.span))
            case ir.Unsupported():
                result.append(unsupported(node))
            case _:
                raise AssertionError(f"unhandled IR inline {node!r}")
    return result


def paragraph(block: ir.Paragraph) -> list[typst.Node]:
    return inlines(block.content)


def unsupported(node: ir.Unsupported) -> typst.Comment:
    return typst.Comment(f"unsupported: {node.source}", span=node.span)
