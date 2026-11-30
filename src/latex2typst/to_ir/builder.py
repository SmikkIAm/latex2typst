"""Walk the LaTeX AST and build IR blocks.

The builder knows nothing about individual commands: it dispatches each
command to a handler from a feature module (``sections.py``, ...). Anything
without a handler becomes ``Unsupported`` plus a warning.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics, Span
from latex2typst.latex import ast as latex
from latex2typst.to_ir import sections

type Handler = Callable[[latex.Command, IRBuilder], None]

COMMANDS: dict[str, Handler] = {
    **sections.COMMANDS,
}

_WS = re.compile(r"(\s+)")


def split_text(value: str, span: Span | None = None) -> list[ir.Inline]:
    """Split a run of characters into words and spaces.

    As in LaTeX, a line end is just a space (``SoftBreak``) and runs of
    whitespace collapse into one.
    """
    result: list[ir.Inline] = []
    for part in _WS.split(value):
        if not part:
            continue
        if part.isspace():
            result.append(ir.SoftBreak() if "\n" in part else ir.Space())
        else:
            result.append(ir.Text(part, span=span))
    return result


def latex_to_ir(doc: latex.Document, source: str, diags: Diagnostics) -> ir.Document:
    for node in doc.preamble:
        if isinstance(node, (latex.Command, latex.Environment)):
            diags.warning(f"{_describe(node)} in the preamble is ignored", node.span)
    builder = IRBuilder(source, diags)
    builder.walk(doc.body)
    builder.flush()
    return ir.Document(builder.blocks, span=doc.span)


class IRBuilder:
    def __init__(self, source: str, diags: Diagnostics) -> None:
        self.source = source
        self.diags = diags
        self.blocks: list[ir.Block] = []
        self._inlines: list[ir.Inline] = []

    # -- walking -------------------------------------------------------------

    def walk(self, nodes: list[latex.Node]) -> None:
        for node in nodes:
            self.node(node)

    def node(self, node: latex.Node) -> None:
        match node:
            case latex.Text(value=value):
                for inline in split_text(value, node.span):
                    self.add_inline(inline)
            case latex.ParBreak():
                self.flush()
            case latex.Comment():
                pass
            case latex.Group(children=children):
                self.walk(children)
            case latex.Command(name=name) if name in COMMANDS:
                COMMANDS[name](node, self)
            case latex.Command() | latex.Environment():
                self.unsupported(node)
            case _:
                raise AssertionError(f"unhandled LaTeX node {node!r}")

    def inlines(self, nodes: list[latex.Node]) -> list[ir.Inline]:
        """Convert nodes that must produce inline content only (e.g. a title)."""
        sub = IRBuilder(self.source, self.diags)
        sub.walk(nodes)
        sub.flush()
        result: list[ir.Inline] = []
        for block in sub.blocks:
            if result:
                result.append(ir.Space())
            match block:
                case ir.Paragraph(content=content):
                    result.extend(content)
                case ir.Unsupported():
                    result.append(block)
                case _:
                    self.diags.warning("block content is not allowed here", block.span)
        return result

    def unsupported(self, node: latex.Command | latex.Environment) -> None:
        self.diags.warning(f"{_describe(node)} is not supported yet", node.span)
        source = self.source[node.span.start : node.span.end] if node.span else ""
        result = ir.Unsupported(source, f"unknown {_describe(node)}", span=node.span)
        if isinstance(node, latex.Environment):
            self.add_block(result)
        else:
            self.add_inline(result)

    # -- output --------------------------------------------------------------

    def add_inline(self, inline: ir.Inline) -> None:
        last = self._inlines[-1] if self._inlines else None
        match inline:
            case ir.Space() | ir.SoftBreak():
                if last is None:
                    return  # no leading whitespace in a paragraph
                if isinstance(last, (ir.Space, ir.SoftBreak)):
                    if isinstance(inline, ir.SoftBreak):
                        self._inlines[-1] = inline
                    return
            case ir.Text() if isinstance(last, ir.Text):
                self._inlines[-1] = ir.Text(last.value + inline.value, span=last.span)
                return
        self._inlines.append(inline)

    def add_block(self, block: ir.Block) -> None:
        self.flush()
        self.blocks.append(block)

    def flush(self) -> None:
        """End the current paragraph, if any."""
        while self._inlines and isinstance(self._inlines[-1], (ir.Space, ir.SoftBreak)):
            self._inlines.pop()
        if self._inlines:
            self.blocks.append(ir.Paragraph(self._inlines))
            self._inlines = []


def _describe(node: latex.Command | latex.Environment) -> str:
    if isinstance(node, latex.Environment):
        return f"environment '{node.name}'"
    return f"command \\{node.name}"
