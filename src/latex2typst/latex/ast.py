"""LaTeX AST: syntactic and generic.

The parser knows argument signatures (``specs.py``) but not meanings, so
``\\section{x}`` is just a ``Command``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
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
class Comment(Node):
    text: str


@dataclass
class Document(Node):
    """``preamble`` is everything before ``\\begin{document}``.

    A file without a ``document`` environment is a fragment: all of it is body.
    """

    preamble: list[Node]
    body: list[Node]
