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


# -- Math ----------------------------------------------------------------------
#
# Inside math, ``Text`` is one letter, one operator or one number (``3.14``),
# and spaces and comments are dropped. Commands stay generic: ``\frac{a}{b}`` is a
# ``Command`` with two arguments and ``\alpha`` is a ``Command`` with none.


@dataclass
class Math(Node):
    """``$...$`` and ``\\(...\\)``, or ``$$...$$`` and ``\\[...\\]`` if ``display``."""

    display: bool
    children: list[Node]


@dataclass
class MathCell(Node):
    children: list[Node]


@dataclass
class MathRow(Node):
    cells: list[MathCell]


@dataclass
class MathEnvironment(Node):
    """A math environment, split into rows at ``\\\\`` and cells at ``&``.

    Every environment inside math is one of these, even an unknown one. The name
    keeps its star: ``align*``.
    """

    name: str
    args: list[Arg] = field(default_factory=list)
    rows: list[MathRow] = field(default_factory=list)


@dataclass
class Script(Node):
    """A base with a subscript, a superscript or primes.

    ``base`` is what TeX attaches the script to, so in ``(a+b)^2`` it is only
    ``)``. It is ``None`` when nothing comes before the script. ``sub`` and
    ``sup`` are ``None`` when absent, and empty for ``x^{}``.
    """

    base: Node | None
    sub: list[Node] | None = None
    sup: list[Node] | None = None
    primes: int = 0
    limits: bool | None = None
    """True after ``\\limits``, False after ``\\nolimits``, otherwise None."""


@dataclass
class Fenced(Node):
    """``\\left( ... \\right)``; the empty delimiter is ``Text(".")``."""

    open: Node
    close: Node
    children: list[Node]


# -- Document ------------------------------------------------------------------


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
