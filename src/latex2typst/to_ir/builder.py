"""Walk the LaTeX AST and build IR blocks.

The builder knows nothing about individual commands: it dispatches each
command to a handler from a feature module (``sections.py``, ...). Anything
without a handler becomes ``Unsupported`` plus a warning.
"""

from __future__ import annotations

from collections.abc import Callable

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics
from latex2typst.latex import ast as latex
from latex2typst.to_ir import sections, text

type Handler = Callable[[latex.Command, IRBuilder], None]

COMMANDS: dict[str, Handler] = {
    **sections.COMMANDS,
}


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
        self._paragraph = text.ParagraphBuilder()

    # -- walking -------------------------------------------------------------

    def walk(self, nodes: list[latex.Node]) -> None:
        for node in nodes:
            self.node(node)

    def node(self, node: latex.Node) -> None:
        match node:
            case latex.Text(value=value):
                for inline in text.split_text(value, node.span):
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
        return text.blocks_to_inlines(sub.blocks, self.diags)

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
        self._paragraph.add(inline)

    def add_block(self, block: ir.Block) -> None:
        self.flush()
        self.blocks.append(block)

    def flush(self) -> None:
        """End the current paragraph, if any."""
        if paragraph := self._paragraph.take():
            self.blocks.append(paragraph)


def _describe(node: latex.Command | latex.Environment) -> str:
    if isinstance(node, latex.Environment):
        return f"environment '{node.name}'"
    return f"command \\{node.name}"
