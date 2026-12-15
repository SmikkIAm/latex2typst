"""Typst tree: syntactic, close to the Typst grammar.

Only the nodes needed for sections exist so far; other features add theirs.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, fields

from latex2typst.diagnostics import Span


@dataclass
class Node:
    span: Span | None = field(default=None, kw_only=True, compare=False, repr=False)


@dataclass
class Heading(Node):
    """``= Title``; ``level`` is the number of ``=`` signs."""

    level: int
    body: list[Node]


@dataclass
class Text(Node):
    """Plain text; the printer escapes it."""

    value: str


# -- Expressions (code mode) ---------------------------------------------------


@dataclass
class Str(Node):
    """A string literal; the printer quotes and escapes it."""

    value: str


@dataclass
class Int(Node):
    value: int


@dataclass
class NoneLit(Node):
    """The ``none`` keyword."""


type Expr = Str | Int | NoneLit


@dataclass
class Arg(Node):
    """A positional (``name`` is None) or named argument."""

    name: str | None
    value: Expr


@dataclass
class SetRule(Node):
    """``#set target(args)``."""

    target: str
    args: list[Arg]


@dataclass
class FuncCall(Node):
    """``#name(args)[content]...``; each trailing content block is markup."""

    name: str
    args: list[Arg]
    trailing_content: list[list[Node]] = field(default_factory=list)


@dataclass
class Space(Node):
    newline: bool = False


@dataclass
class Parbreak(Node):
    pass


@dataclass
class Comment(Node):
    text: str


@dataclass
class Document(Node):
    children: list[Node]


def walk(node: Node) -> Iterator[Node]:
    """Yield a node and all Typst nodes nested in its dataclass fields."""
    yield node
    for descriptor in fields(node):
        yield from _walk_value(getattr(node, descriptor.name))


def _walk_value(value: object) -> Iterator[Node]:
    if isinstance(value, Node):
        yield from walk(value)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _walk_value(child)
