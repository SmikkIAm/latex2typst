"""LaTeX AST: syntactic and generic.

The parser knows argument signatures (``specs.py``) but not meanings, so
``\\section{x}`` is just a ``Command``.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, fields
from typing import Literal

from latex2typst.diagnostics import Span


@dataclass
class Node:
    span: Span | None = field(default=None, kw_only=True, compare=False, repr=False)


@dataclass
class Text(Node):
    """A run of ordinary characters (whitespace without a blank line included)."""

    value: str


@dataclass
class Arg(Node):
    kind: Literal["required", "optional"]
    children: list[Node]


@dataclass
class Command(Node):
    name: str
    star: bool = False
    args: list[Arg] = field(default_factory=list)

    @property
    def required(self) -> list[Arg]:
        return [a for a in self.args if a.kind == "required"]


@dataclass
class Environment(Node):
    name: str
    args: list[Arg] = field(default_factory=list)
    children: list[Node] = field(default_factory=list)


@dataclass
class Group(Node):
    """``{ ... }`` with no command in front."""

    children: list[Node]


@dataclass
class ParBreak(Node):
    """One or more blank lines."""


@dataclass
class AlignTab(Node):
    """An unescaped ``&``, which separates cells in tables and aligned math."""


@dataclass
class Comment(Node):
    text: str


@dataclass
class Document(Node):
    """``preamble`` is everything before ``\\begin{document}``.

    A file without a ``document`` environment is a fragment: all of it is body.
    """

    preamble: list[Node]
    body: list[Node]


def walk(node: Node) -> Iterator[Node]:
    """Yield a node and all LaTeX nodes nested in its dataclass fields."""
    yield node
    for descriptor in fields(node):
        yield from _walk_value(getattr(node, descriptor.name))


def _walk_value(value: object) -> Iterator[Node]:
    if isinstance(value, Node):
        yield from walk(value)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _walk_value(child)
