"""Parse a table's column spec: ``{l|c|p{3cm}}`` -> a list of ``Column``.

The same syntax is used by ``tabular`` and by the second argument of
``\\multicolumn``.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from latex2typst.diagnostics import Diagnostics, Span
from latex2typst.latex import ast
from latex2typst.latex.parser import LatexSyntaxError

type Align = Literal["left", "center", "right"]

_ALIGN: dict[str, Align] = {"l": "left", "c": "center", "r": "right"}

# ``>{\centering}p{3cm}`` is how a column with a width gets its alignment.
_ALIGN_COMMANDS: dict[str, Align] = {
    "raggedright": "left",
    "centering": "center",
    "raggedleft": "right",
}


@dataclass
class Column(ast.Node):
    """One column; its span is the column letter in the source."""

    align: Align
    width: list[ast.Node] | None = None
    """The argument of ``p``, ``m`` or ``b`` as written, e.g. ``3cm``."""

    left_rules: int = 0
    """The number of ``|`` before the column; only the first column has any."""

    right_rules: int = 0
    """The number of ``|`` after the column."""


def parse_columns(spec: ast.Arg, diags: Diagnostics) -> list[Column]:
    """Parse a column spec, with repetitions such as ``*{3}{c}`` expanded.

    Unknown column types become left-aligned columns, so the number of columns
    stays right. They and other ignored parts of the spec are reported as warnings.

    Raises ``LatexSyntaxError`` if an argument is missing or a count is not a number.
    """
    return _ColumnParser(spec, diags).parse()


class _ColumnParser:
    def __init__(self, spec: ast.Arg, diags: Diagnostics) -> None:
        self.diags = diags
        self._items = deque(_items(spec.children))
        self._columns: list[Column] = []
        self._left_rules = 0
        self._next_align: Align | None = None  # set by ``>{\centering}``

    def parse(self) -> list[Column]:
        while self._items:
            item = self._items.popleft()
            if isinstance(item, ast.Text):
                self._letter(item)
            else:
                self.diags.warning("unexpected content in a column spec", item.span)
        return self._columns

    def _letter(self, item: ast.Text) -> None:
        match item.value:
            case "|":
                if self._columns:
                    self._columns[-1].right_rules += 1
                else:
                    self._left_rules += 1
            case "l" | "c" | "r" as letter:
                self._add(_ALIGN[letter], item)
            case "p" | "m" | "b":
                width = self._argument(item)
                self._add(self._next_align or "left", item, width)
            case ">":
                self._before_column(item)
            case "<" | "@" | "!":
                # An empty one, as in ``@{}``, only removes space.
                if _items(self._argument(item)):
                    self._ignored(item)
            case "*":
                count = self._count(item)
                body = _items(self._argument(item))
                self._items.extendleft(reversed(body * count))
            case _:
                self._unknown(item)

    def _add(
        self, align: Align, item: ast.Text, width: list[ast.Node] | None = None
    ) -> None:
        left_rules = 0 if self._columns else self._left_rules
        self._columns.append(Column(align, width, left_rules, span=item.span))
        self._next_align = None

    def _before_column(self, item: ast.Text) -> None:
        """``>{...}``: code run before every cell of the next column."""
        ignored = False
        for node in _items(self._argument(item)):
            if isinstance(node, ast.Command) and node.name in _ALIGN_COMMANDS:
                self._next_align = _ALIGN_COMMANDS[node.name]
            elif node != ast.Command("arraybackslash"):
                ignored = True
        if ignored:
            self._ignored(item)

    def _unknown(self, item: ast.Text) -> None:
        self.diags.warning(
            f"unknown column type '{item.value}' is treated as 'l'", item.span
        )
        # Its arguments are not columns: S[table-format=1.2], D{.}{.}{2}.
        if self._items and self._items[0] == ast.Text("["):
            while self._items and self._items.popleft() != ast.Text("]"):
                pass
        while self._items and isinstance(self._items[0], ast.Group):
            self._items.popleft()
        self._add("left", item)

    def _argument(self, item: ast.Text) -> list[ast.Node]:
        """The next argument: a group, or a single token as TeX takes it."""
        if not self._items:
            raise LatexSyntaxError(
                f"'{item.value}' in a column spec needs an argument", _span(item)
            )
        node = self._items.popleft()
        return node.children if isinstance(node, ast.Group) else [node]

    def _count(self, item: ast.Text) -> int:
        match self._argument(item):
            case [ast.Text(value=value)] if value.strip().isdecimal():
                return int(value)
        raise LatexSyntaxError(
            "'*' in a column spec needs a number of repetitions", _span(item)
        )

    def _ignored(self, item: ast.Text) -> None:
        self.diags.warning(
            f"'{item.value}{{...}}' in a column spec is ignored", item.span
        )


def _items(nodes: list[ast.Node]) -> list[ast.Node]:
    """Split text into single characters; drop spaces and comments."""
    return [item for node in nodes for item in _split(node)]


def _split(node: ast.Node) -> Iterator[ast.Node]:
    match node:
        case ast.Text(value=value, span=span):
            for i, char in enumerate(value):
                if not char.isspace():
                    yield ast.Text(char, span=_char_span(span, i))
        case ast.Comment() | ast.ParBreak():
            pass
        case _:
            yield node


def _char_span(span: Span | None, i: int) -> Span | None:
    return span and Span(span.file, span.start + i, span.start + i + 1)


def _span(node: ast.Node) -> Span:
    # Only hand-built trees have no spans.
    return node.span or Span("<input>", 0, 0)
