"""Build a LaTeX AST with pylatexenc, using the argument signatures in ``specs.py``.

pylatexenc does the tokenizing and parsing. This module only converts its
nodes into our own ``ast`` nodes, so the later stages do not depend on it.

Two things pylatexenc leaves inside other nodes are split out here, to match
TeX: a blank line becomes a ``ParBreak``, and so does a blank line that
follows a comment (pylatexenc keeps that one in the comment's trailing space).
"""

from __future__ import annotations

import re

from pylatexenc import latexwalker as lw

from latex2typst.diagnostics import Span
from latex2typst.latex import ast
from latex2typst.latex.specs import latex_context

_WS_RUN = re.compile(r"[ \t\n]+")


class LatexSyntaxError(Exception):
    def __init__(self, message: str, span: Span) -> None:
        super().__init__(message)
        self.message = message
        self.span = span


def parse(source: str, file: str = "<input>") -> ast.Document:
    walker = lw.LatexWalker(
        source, latex_context=latex_context(), tolerant_parsing=False
    )
    try:
        nodes, _, _ = walker.get_latex_nodes()
    except lw.LatexWalkerParseError as e:
        raise _syntax_error(e, source, file) from None
    return _Converter(file).document(nodes, len(source))


def _syntax_error(
    e: lw.LatexWalkerParseError, source: str, file: str
) -> LatexSyntaxError:
    pos = e.pos if e.pos is not None else len(source)
    # At end of input, point at what was left open rather than at the end.
    if pos >= len(source) and e.open_contexts:
        _, pos, _, _ = e.open_contexts[-1]
    return LatexSyntaxError(e.msg, Span(file, pos, pos))


class _Converter:
    def __init__(self, file: str) -> None:
        self.file = file

    def _span(self, start: int, end: int) -> Span:
        return Span(self.file, start, end)

    # -- document ----------------------------------------------------------

    def document(self, pnodes: list[lw.LatexNode], length: int) -> ast.Document:
        nodes = self.nodes(pnodes)
        for i, node in enumerate(nodes):
            if isinstance(node, ast.Environment) and node.name == "document":
                # Anything after \end{document} is ignored, as in LaTeX.
                return ast.Document(nodes[:i], node.children, span=node.span)
        return ast.Document([], nodes, span=self._span(0, length))

    def nodes(self, pnodes: list[lw.LatexNode] | None) -> list[ast.Node]:
        result: list[ast.Node] = []
        for pnode in pnodes or []:
            after_comment = bool(result) and isinstance(result[-1], ast.Comment)
            result.extend(self.node(pnode, after_comment))
        return result

    def node(self, n: lw.LatexNode, after_comment: bool = False) -> list[ast.Node]:
        match n:
            case lw.LatexCharsNode():
                return self._chars(n.chars, n.pos, after_comment)
            case lw.LatexCommentNode():
                return self._comment(n)
            case lw.LatexGroupNode():
                span = self._span(n.pos, n.pos + n.len)
                return [ast.Group(self.nodes(n.nodelist), span=span)]
            case lw.LatexMacroNode():
                return [self._command(n)]
            case lw.LatexEnvironmentNode():
                _, args = self._args(n)
                span = self._span(n.pos, n.pos + n.len)
                children = self.nodes(n.nodelist)
                return [ast.Environment(n.environmentname, args, children, span=span)]
            case lw.LatexMathNode():
                return self._math(n)
            case lw.LatexSpecialsNode(specials_chars="&"):
                return [ast.AlignTab(span=self._span(n.pos, n.pos + n.len))]
        raise AssertionError(f"unhandled pylatexenc node {n!r}")

    # -- text --------------------------------------------------------------

    def _chars(self, chars: str, pos: int, after_comment: bool) -> list[ast.Node]:
        """Split text at blank lines, which are paragraph breaks."""
        result: list[ast.Node] = []
        start = 0
        for m in _WS_RUN.finditer(chars):
            newlines = m.group().count("\n")
            # A newline right after a comment means the line was blank.
            first_after_comment = after_comment and m.start() == 0
            if newlines >= 2 or (first_after_comment and newlines >= 1):
                if m.start() > start:
                    result.append(self._text(chars[start : m.start()], pos + start))
                result.append(
                    ast.ParBreak(span=self._span(pos + m.start(), pos + m.end()))
                )
                start = m.end()
        if start < len(chars):
            result.append(self._text(chars[start:], pos + start))
        return result

    def _text(self, value: str, pos: int) -> ast.Text:
        return ast.Text(value, span=self._span(pos, pos + len(value)))

    def _comment(self, n: lw.LatexCommentNode) -> list[ast.Node]:
        # pylatexenc counts the newline and indentation the comment eats as
        # part of it; the comment itself ends at the line end.
        post = n.comment_post_space or ""
        end = n.pos + n.len - len(post)
        result: list[ast.Node] = [ast.Comment(n.comment, span=self._span(n.pos, end))]
        if post.count("\n") >= 2:
            result.append(ast.ParBreak(span=self._span(end, n.pos + n.len)))
        return result

    def _math(self, n: lw.LatexMathNode) -> list[ast.Node]:
        """Math is not supported yet: keep it as delimiters around plain content.

        ``$`` stays text; ``\\(`` and ``\\[`` become the commands they are.
        """
        open_, close = n.delimiters
        end = n.pos + n.len
        return [
            self._delimiter(open_, n.pos),
            *self.nodes(n.nodelist),
            self._delimiter(close, end - len(close)),
        ]

    def _delimiter(self, value: str, pos: int) -> ast.Node:
        span = self._span(pos, pos + len(value))
        if value.startswith("\\"):
            return ast.Command(value[1:], span=span)
        return ast.Text(value, span=span)

    # -- commands and arguments --------------------------------------------

    def _command(self, n: lw.LatexMacroNode) -> ast.Command:
        star, args = self._args(n)
        # Spaces TeX skips after \name are not part of the command.
        end = n.pos + n.len - len(n.macro_post_space or "")
        return ast.Command(n.macroname, star, args, span=self._span(n.pos, end))

    def _args(
        self, n: lw.LatexMacroNode | lw.LatexEnvironmentNode
    ) -> tuple[bool, list[ast.Arg]]:
        star = False
        args: list[ast.Arg] = []
        argd = n.nodeargd
        if argd is None or not argd.argspec:
            return star, args
        for kind, arg in zip(argd.argspec, argd.argnlist, strict=True):
            if arg is None:  # an optional star or [...] that was not given
                continue
            if kind == "*":
                star = True
                continue
            span = self._span(arg.pos, arg.pos + arg.len)
            if isinstance(arg, lw.LatexGroupNode):
                children = self.nodes(arg.nodelist)
            else:
                # A single token, as TeX takes it: \section x or \section\foo.
                children = self.node(arg)
            kind_name = "optional" if kind == "[" else "required"
            args.append(ast.Arg(kind_name, children, span=span))
        return star, args
