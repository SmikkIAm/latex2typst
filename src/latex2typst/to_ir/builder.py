"""Walk the LaTeX AST and build IR blocks.

The builder knows nothing about individual commands or environments: it
dispatches each to a handler from a feature module (``sections.py``, ...).
Anything without a handler becomes ``Unsupported`` plus a warning.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics
from latex2typst.latex import ast as latex
from latex2typst.to_ir import sections, text

type Handler = Callable[[latex.Command, IRBuilder], None]
type EnvHandler = Callable[[latex.Environment, IRBuilder], None]


@dataclass
class BuildContext:
    source: str
    diags: Diagnostics


COMMANDS: dict[str, Handler] = {
    **sections.COMMANDS,
}
ENVIRONMENTS: dict[str, EnvHandler] = {}


def latex_to_ir(doc: latex.Document, source: str, diags: Diagnostics) -> ir.Document:
    for node in doc.preamble:
        if isinstance(node, (latex.Command, latex.Environment)):
            diags.warning(f"{_describe(node)} in the preamble is ignored", node.span)
    builder = IRBuilder(BuildContext(source, diags))
    builder.walk(doc.body)
    return ir.Document(builder.finish(), span=doc.span)


class IRBuilder:
    def __init__(self, context: BuildContext) -> None:
        self.context = context
        self._blocks: list[ir.Block] = []
        self._paragraph = text.ParagraphBuilder()

    @property
    def source(self) -> str:
        return self.context.source

    @property
    def diags(self) -> Diagnostics:
        return self.context.diags

    # -- walking -------------------------------------------------------------

    def walk(self, nodes: list[latex.Node]) -> None:
        for node in nodes:
            self.node(node)

    def node(self, node: latex.Node) -> None:
        match node:
            case latex.Text(value=value):
                for inline in text.split_text(value, node.span):
                    self.add_inline(inline)
            case latex.AlignTab():
                # Tables and aligned math split at these themselves; a stray one
                # is kept as a plain character.
                self.add_inline(ir.Text("&", span=node.span))
            case latex.ParBreak():
                self.flush()
            case latex.Comment():
                pass
            case latex.Group(children=children):
                self.walk(children)
            case latex.Command(name=name) if name in COMMANDS:
                COMMANDS[name](node, self)
            case latex.Environment(name=name) if name in ENVIRONMENTS:
                ENVIRONMENTS[name](node, self)
            case latex.Command() | latex.Environment():
                self.unsupported(node)
            case _:
                raise AssertionError(f"unhandled LaTeX node {node!r}")

    def blocks(self, nodes: list[latex.Node]) -> list[ir.Block]:
        """Convert nodes in an isolated block list, sharing build context."""
        sub = self._child()
        sub.walk(nodes)
        return sub.finish()

    def inlines(self, nodes: list[latex.Node]) -> list[ir.Inline]:
        """Convert nodes that must produce inline content only (e.g. a title)."""
        sub = self._child()
        sub.walk(nodes)
        return text.blocks_to_inlines(sub.finish(), self.diags)

    def _child(self) -> IRBuilder:
        return IRBuilder(self.context)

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
        self._blocks.append(block)

    def flush(self) -> None:
        """End the current paragraph, if any."""
        if paragraph := self._paragraph.take():
            self._blocks.append(paragraph)

    def finish(self) -> list[ir.Block]:
        """Flush and return the blocks built by this builder."""
        self.flush()
        return self._blocks


def _describe(node: latex.Command | latex.Environment) -> str:
    if isinstance(node, latex.Environment):
        return f"environment '{node.name}'"
    return f"command \\{node.name}"
