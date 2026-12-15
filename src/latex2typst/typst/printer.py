"""Turn a Typst tree into text. Layout decisions are made here, once."""

from __future__ import annotations

from latex2typst.typst import ast
from latex2typst.typst.escape import escape_comment, escape_markup, escape_string


def print_typst(doc: ast.Document) -> str:
    return Printer().document(doc)


class Printer:
    def __init__(self) -> None:
        self._buf: list[str] = []
        self._line_start = True

    def _write(self, s: str) -> None:
        if s:
            self._buf.append(s)
            self._line_start = s.endswith("\n")

    def document(self, doc: ast.Document) -> str:
        self.nodes(doc.children)
        return "".join(self._buf)

    def nodes(self, nodes: list[ast.Node]) -> None:
        for node in nodes:
            self.node(node)

    def node(self, node: ast.Node) -> None:
        match node:
            case ast.Heading(level=level, body=body):
                self._write("=" * level + " ")
                self._line_start = True  # a heading body starts like a new line
                self.nodes(body)
            case ast.Text(value=value):
                self._write(escape_markup(value, line_start=self._line_start))
            case ast.Space(newline=newline):
                self._write("\n" if newline else " ")
            case ast.Parbreak():
                self._write("\n\n")
            case ast.Comment(text=text):
                self._write(f"/* {escape_comment(text)} */")
            case ast.SetRule(target=target, args=args):
                self._write(f"#set {target}({self._args(args)})")
            case ast.FuncCall(name=name, args=args, trailing_content=content):
                self._write(f"#{name}")
                if args or not content:
                    self._write(f"({self._args(args)})")
                for body in content:
                    self._write("[")
                    self._line_start = True  # a content block starts like a new line
                    self.nodes(body)
                    self._write("]")
            case _:
                raise AssertionError(f"unhandled Typst node {node!r}")

    def _args(self, args: list[ast.Arg]) -> str:
        return ", ".join(
            self._expr(a.value)
            if a.name is None
            else f"{a.name}: {self._expr(a.value)}"
            for a in args
        )

    def _expr(self, expr: ast.Expr) -> str:
        match expr:
            case ast.Str(value=value):
                return f'"{escape_string(value)}"'
            case ast.Int(value=value):
                return str(value)
            case ast.NoneLit():
                return "none"
        raise AssertionError(f"unhandled Typst expression {expr!r}")
