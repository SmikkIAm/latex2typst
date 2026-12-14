"""Inline content and paragraphs: words, spaces, line ends, paragraph breaks."""

from __future__ import annotations

import re

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics, Span

_WS = re.compile(r"(\s+)")


def split_text(value: str, span: Span | None = None) -> list[ir.Inline]:
    """Split a run of characters into words and spaces.

    As in LaTeX, a line end is just a space (``SoftBreak``) and runs of
    whitespace collapse into one.
    """
    result: list[ir.Inline] = []
    offset = 0
    for part in _WS.split(value):
        if not part:
            continue
        part_span = (
            Span(span.file, span.start + offset, span.start + offset + len(part))
            if span is not None
            else None
        )
        if part.isspace():
            result.append(
                ir.SoftBreak(span=part_span)
                if "\n" in part
                else ir.Space(span=part_span)
            )
        else:
            result.append(ir.Text(part, span=part_span))
        offset += len(part)
    return result


def _cover(a: Span | None, b: Span | None) -> Span | None:
    if a is None:
        return b
    if b is None:
        return a
    return Span(a.file, a.start, b.end)


class ParagraphBuilder:
    """Collects the inlines of one paragraph, normalizing whitespace as they come.

    No leading or trailing whitespace, no two spaces in a row (a line end wins
    over a plain space), and adjacent words are merged into one ``Text``.
    """

    def __init__(self) -> None:
        self._inlines: list[ir.Inline] = []

    def add(self, inline: ir.Inline) -> None:
        last = self._inlines[-1] if self._inlines else None
        match inline:
            case ir.Space() | ir.SoftBreak():
                if last is None:
                    return  # no leading whitespace in a paragraph
                if isinstance(last, (ir.Space, ir.SoftBreak)):
                    kind = (
                        ir.SoftBreak
                        if isinstance(last, ir.SoftBreak)
                        or isinstance(inline, ir.SoftBreak)
                        else ir.Space
                    )
                    self._inlines[-1] = kind(span=_cover(last.span, inline.span))
                    return
            case ir.Text() if isinstance(last, ir.Text):
                self._inlines[-1] = ir.Text(
                    last.value + inline.value,
                    span=_cover(last.span, inline.span),
                )
                return
        self._inlines.append(inline)

    def take(self) -> ir.Paragraph | None:
        """End the paragraph: return it (``None`` if empty) and start a new one."""
        while self._inlines and isinstance(self._inlines[-1], (ir.Space, ir.SoftBreak)):
            self._inlines.pop()
        if not self._inlines:
            return None
        paragraph = ir.Paragraph(
            self._inlines,
            span=_cover(self._inlines[0].span, self._inlines[-1].span),
        )
        self._inlines = []
        return paragraph


def blocks_to_inlines(blocks: list[ir.Block], diags: Diagnostics) -> list[ir.Inline]:
    """Flatten blocks into inline content (e.g. for a title), joined by spaces.

    Paragraphs and ``Unsupported`` are kept; any other block is dropped with
    a warning, since it cannot appear inline.
    """
    result: list[ir.Inline] = []
    for block in blocks:
        if result:
            result.append(ir.Space())
        match block:
            case ir.Paragraph(content=content):
                result.extend(content)
            case ir.Unsupported():
                result.append(block)
            case _:
                diags.warning("block content is not allowed here", block.span)
    return result
