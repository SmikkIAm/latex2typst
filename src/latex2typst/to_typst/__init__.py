"""Stage 3: IR -> Typst tree. Chooses which Typst construct expresses each node."""

from __future__ import annotations

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics
from latex2typst.to_typst import sections, text
from latex2typst.typst import ast as typst


def ir_to_typst(doc: ir.Document, diags: Diagnostics) -> typst.Document:
    children: list[typst.Node] = []
    numbering_on = sections.needs_numbering(doc.blocks)
    if numbering_on:
        children += [sections.numbering_rule(), typst.Parbreak()]
    prev: ir.Block | None = None
    for block in doc.blocks:
        if prev is not None:
            # A heading ends at its line end, so what follows it needs only a
            # newline; everything else is separated by a blank line.
            if isinstance(prev, ir.Heading):
                children.append(typst.Space(newline=True))
            else:
                children.append(typst.Parbreak())
        children.extend(_block(block, numbering_on))
        prev = block
    return typst.Document(children, span=doc.span)


def _block(block: ir.Block, numbering_on: bool) -> list[typst.Node]:
    match block:
        case ir.Heading():
            return sections.heading(block, numbering_on=numbering_on)
        case ir.Paragraph():
            return text.paragraph(block)
        case ir.Unsupported():
            return [text.unsupported(block)]
    raise AssertionError(f"unhandled IR block {block!r}")
