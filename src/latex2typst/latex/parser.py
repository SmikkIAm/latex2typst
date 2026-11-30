"""Build a LaTeX AST from tokens, using the argument signatures in ``specs.py``."""

from __future__ import annotations

from collections.abc import Callable

from latex2typst.diagnostics import Span
from latex2typst.latex import ast
from latex2typst.latex.lexer import Token, TokenKind, tokenize
from latex2typst.latex.specs import command_spec, environment_spec

Stop = Callable[[Token], bool]


class LatexSyntaxError(Exception):
    def __init__(self, message: str, span: Span) -> None:
        super().__init__(message)
        self.message = message
        self.span = span


def parse(source: str, file: str = "<input>") -> ast.Document:
    return Parser(tokenize(source), file).parse_document()


class Parser:
    def __init__(self, tokens: list[Token], file: str) -> None:
        self.tokens = tokens
        self.file = file
        self.pos = 0

    # -- token helpers -----------------------------------------------------

    def _peek(self) -> Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _next(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _span(self, start: int, end: int) -> Span:
        return Span(self.file, start, end)

    def _end_offset(self) -> int:
        """End offset of the last consumed token."""
        return self.tokens[self.pos - 1].end if self.pos else 0

    def _skip_blanks(self) -> None:
        """Skip spaces, single newlines and comments (but not a blank line)."""
        while (tok := self._peek()) and tok.kind in (TokenKind.WS, TokenKind.COMMENT):
            self.pos += 1

    def _split_first_char(self) -> None:
        """Split the TEXT token at ``pos`` so its first character is a token."""
        tok = self.tokens[self.pos]
        if len(tok.value) > 1:
            head = Token(TokenKind.TEXT, tok.value[0], tok.start, tok.start + 1)
            tail = Token(TokenKind.TEXT, tok.value[1:], tok.start + 1, tok.end)
            self.tokens[self.pos : self.pos + 1] = [head, tail]

    # -- document ----------------------------------------------------------

    def parse_document(self) -> ast.Document:
        nodes = self.parse_nodes(stop=None)
        for i, node in enumerate(nodes):
            if isinstance(node, ast.Environment) and node.name == "document":
                # Anything after \end{document} is ignored, as in LaTeX.
                return ast.Document(nodes[:i], node.children, span=node.span)
        end = self.tokens[-1].end if self.tokens else 0
        return ast.Document([], nodes, span=self._span(0, end))

    def parse_nodes(self, stop: Stop | None) -> list[ast.Node]:
        """Parse until ``stop`` matches the next token (not consumed) or EOF."""
        nodes: list[ast.Node] = []
        while (tok := self._peek()) is not None:
            if stop is not None and stop(tok):
                break
            nodes.append(self.parse_node())
        return nodes

    def parse_node(self) -> ast.Node:
        tok = self._next()
        span = self._span(tok.start, tok.end)
        match tok.kind:
            case TokenKind.TEXT | TokenKind.WS:
                return ast.Text(tok.value, span=span)
            case TokenKind.PAR:
                return ast.ParBreak(span=span)
            case TokenKind.COMMENT:
                return ast.Comment(tok.value, span=span)
            case TokenKind.LBRACKET | TokenKind.RBRACKET:
                return ast.Text(tok.value, span=span)
            case TokenKind.BGROUP:
                children = self._group_rest(tok)
                return ast.Group(
                    children, span=self._span(tok.start, self._end_offset())
                )
            case TokenKind.EGROUP:
                raise LatexSyntaxError("unmatched '}'", span)
            case TokenKind.CMD:
                if tok.value == "begin":
                    return self._environment(tok)
                if tok.value == "end":
                    name = self._braced_name(tok)
                    raise LatexSyntaxError(f"\\end{{{name}}} without \\begin", span)
                return self._command(tok)
        raise AssertionError(f"unhandled token {tok}")

    # -- arguments -----------------------------------------------------------

    def _group_rest(self, open_tok: Token) -> list[ast.Node]:
        """Parse after an already consumed ``{`` up to and including ``}``."""
        children = self.parse_nodes(stop=lambda t: t.kind == TokenKind.EGROUP)
        if self._peek() is None:
            raise LatexSyntaxError(
                "missing '}'", self._span(open_tok.start, open_tok.end)
            )
        self._next()
        return children

    def _required_arg(self, owner: Token) -> ast.Arg:
        """A ``{...}`` group, or a single token as TeX would take it."""
        self._skip_blanks()
        tok = self._peek()
        if tok is None or tok.kind in (TokenKind.EGROUP, TokenKind.PAR):
            raise LatexSyntaxError(
                f"missing argument for \\{owner.value}",
                self._span(owner.start, owner.end),
            )
        if tok.kind == TokenKind.BGROUP:
            self._next()
            children = self._group_rest(tok)
        elif tok.kind == TokenKind.CMD:
            # A single control sequence, without its own arguments.
            self._next()
            children = [ast.Command(tok.value, span=self._span(tok.start, tok.end))]
        else:
            if tok.kind == TokenKind.TEXT:
                self._split_first_char()
            children = [self.parse_node()]
        return ast.Arg(
            "required", children, span=self._span(tok.start, self._end_offset())
        )

    def _optional_arg(self) -> ast.Arg | None:
        saved = self.pos
        self._skip_blanks()
        tok = self._peek()
        if tok is None or tok.kind != TokenKind.LBRACKET:
            self.pos = saved
            return None
        self._next()
        children = self.parse_nodes(stop=lambda t: t.kind == TokenKind.RBRACKET)
        if self._peek() is None:
            raise LatexSyntaxError("missing ']'", self._span(tok.start, tok.end))
        self._next()
        return ast.Arg(
            "optional", children, span=self._span(tok.start, self._end_offset())
        )

    def _star(self) -> bool:
        saved = self.pos
        self._skip_blanks()
        tok = self._peek()
        if tok is not None and tok.kind == TokenKind.TEXT and tok.value[0] == "*":
            self._split_first_char()
            self._next()
            return True
        self.pos = saved
        return False

    def _args(self, owner: Token, spec: str) -> tuple[bool, list[ast.Arg]]:
        star = False
        args: list[ast.Arg] = []
        for ch in spec:
            if ch == "*":
                star = self._star()
            elif ch == "[":
                if (arg := self._optional_arg()) is not None:
                    args.append(arg)
            elif ch == "{":
                args.append(self._required_arg(owner))
        return star, args

    # -- commands and environments -------------------------------------------

    def _command(self, tok: Token) -> ast.Command:
        star, args = self._args(tok, command_spec(tok.value))
        return ast.Command(
            tok.value, star, args, span=self._span(tok.start, self._end_offset())
        )

    def _braced_name(self, owner: Token) -> str:
        self._skip_blanks()
        tok = self._peek()
        if tok is None or tok.kind != TokenKind.BGROUP:
            raise LatexSyntaxError(
                f"expected '{{' after \\{owner.value}",
                self._span(owner.start, owner.end),
            )
        self._next()
        parts: list[str] = []
        while (t := self._peek()) is not None and t.kind == TokenKind.TEXT:
            parts.append(self._next().value)
        if t is None or t.kind != TokenKind.EGROUP or not parts:
            raise LatexSyntaxError(
                f"malformed environment name after \\{owner.value}",
                self._span(owner.start, owner.end),
            )
        self._next()
        return "".join(parts)

    def _environment(self, begin: Token) -> ast.Environment:
        name = self._braced_name(begin)
        _, args = self._args(begin, environment_spec(name))
        children = self.parse_nodes(
            stop=lambda t: t.kind == TokenKind.CMD and t.value == "end"
        )
        end = self._peek()
        if end is None:
            raise LatexSyntaxError(
                f"missing \\end{{{name}}}", self._span(begin.start, begin.end)
            )
        self._next()
        end_name = self._braced_name(end)
        if end_name != name:
            raise LatexSyntaxError(
                f"\\begin{{{name}}} ended by \\end{{{end_name}}}",
                self._span(end.start, self._end_offset()),
            )
        return ast.Environment(
            name, args, children, span=self._span(begin.start, self._end_offset())
        )
