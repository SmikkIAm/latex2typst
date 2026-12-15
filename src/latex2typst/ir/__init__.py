"""Intermediate representation: semantic and target-neutral.

Modelled loosely on the Pandoc AST. Nothing here is LaTeX- or Typst-specific.
Only the nodes needed for sections exist so far; other features add theirs.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, fields

from latex2typst.diagnostics import Span


@dataclass
class Node:
    span: Span | None = field(default=None, kw_only=True, compare=False, repr=False)


# -- Inlines -------------------------------------------------------------------


@dataclass
class Text(Node):
    value: str


@dataclass
class Space(Node):
    """Inter-word space."""


@dataclass
class SoftBreak(Node):
    """A line end in the source; in the output it is just a space."""


# -- Blocks --------------------------------------------------------------------


@dataclass
class Heading(Node):
    level: int
    numbered: bool
    content: list[Inline]
    label: str | None = field(default=None, kw_only=True)
    """The key exactly as written in ``\\label{...}`` (e.g. ``"sec:intro"``).

    Making it a valid Typst label is stage 3's job."""


@dataclass
class Paragraph(Node):
    content: list[Inline]


@dataclass
class Unsupported(Node):
    """Source the converter cannot handle yet, kept so it is emitted as a comment.

    May appear both as a block and inside inline content.
    """

    source: str
    reason: str


@dataclass
class Document(Node):
    blocks: list[Block]


type Inline = Text | Space | SoftBreak | Unsupported
type Block = Heading | Paragraph | Unsupported


def walk(node: Node) -> Iterator[Node]:
    """Yield a node and all IR nodes nested in its dataclass fields."""
    yield node
    for descriptor in fields(node):
        yield from _walk_value(getattr(node, descriptor.name))


def _walk_value(value: object) -> Iterator[Node]:
    if isinstance(value, Node):
        yield from walk(value)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _walk_value(child)
