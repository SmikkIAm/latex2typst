"""The math lexer, on formulas without their delimiters."""

import pytest

from latex2typst.diagnostics import Span
from latex2typst.latex import LatexSyntaxError
from latex2typst.latex.math import Lexer, Token, TokenKind

# -- Lexer ---------------------------------------------------------------------


def tokenize(source: str, start: int = 0, end: int | None = None) -> list[Token]:
    """All tokens of ``source[start:end]``, without the final END."""
    lexer = Lexer(source, len(source) if end is None else end, "<input>")
    tokens = []
    token = lexer.token(start)
    while token.kind != TokenKind.END:
        tokens.append(token)
        token = lexer.token(token.span.end)
    return tokens


def kinds(source: str) -> list[tuple[TokenKind, str]]:
    return [(t.kind, t.value) for t in tokenize(source)]


def test_lex_every_kind():
    assert kinds(r"x_i^{2}' & \alpha \\") == [
        (TokenKind.CHAR, "x"),
        (TokenKind.SUB, "_"),
        (TokenKind.CHAR, "i"),
        (TokenKind.SUP, "^"),
        (TokenKind.OPEN, "{"),
        (TokenKind.CHAR, "2"),
        (TokenKind.CLOSE, "}"),
        (TokenKind.PRIME, "'"),
        (TokenKind.ALIGN, "&"),
        (TokenKind.COMMAND, "alpha"),
        (TokenKind.ROW_END, r"\\"),
    ]


def test_lex_digits_and_letters_one_by_one():
    # "\frac12" is one half, so joining digits is up to the parser.
    assert [t.value for t in tokenize(r"\frac12ab")] == ["frac", "1", "2", "a", "b"]


@pytest.mark.parametrize(
    ("source", "name"),
    [
        (r"\{", "{"),
        (r"\$", "$"),
        (r"\%", "%"),
        (r"\&", "&"),
        (r"\,", ","),
        ("\\\n", " "),
    ],
)
def test_lex_one_character_command(source, name):
    assert kinds(source) == [(TokenKind.COMMAND, name)]


def test_lex_command_name_ends_at_first_non_letter():
    assert [t.value for t in tokenize(r"\pi2\pi_x")] == ["pi", "2", "pi", "_", "x"]


def test_lex_spans_are_positions_in_the_whole_source():
    source = r"Let $a +\beta$ be"
    tokens = tokenize(source, source.index("$") + 1, source.rindex("$"))
    assert [t.span for t in tokens] == [
        Span("<input>", 5, 6),
        Span("<input>", 7, 8),
        Span("<input>", 8, 13),
    ]
    assert source[8:13] == r"\beta"


def test_lex_stops_at_the_end_position():
    assert [t.value for t in tokenize(r"\alphabet", end=6)] == ["alpha"]


def test_lex_end_is_repeated():
    lexer = Lexer("x ", 2, "<input>")
    end = lexer.token(1)
    assert (end.kind, end.span) == (TokenKind.END, Span("<input>", 2, 2))
    assert lexer.token(end.span.end).kind == TokenKind.END


@pytest.mark.parametrize(
    ("source", "spaced"),
    [
        (r"\\[", False),
        (r"\\ [", True),
        ("\\\\\n[", True),
        ("\\\\%c\n  [", False),
        ("\\\\ %c\n[", True),
    ],
)
def test_lex_space_before_a_token(source, spaced):
    _, bracket = tokenize(source)
    assert (bracket.value, bracket.spaced) == ("[", spaced)


@pytest.mark.parametrize("source", ["a %c $ {\n b", "a\n%c\nb", "a%c\n%d\nb", "a b%c"])
def test_lex_skips_comments(source):
    assert [t.value for t in tokenize(source)] == ["a", "b"]


def test_lex_does_not_read_past_the_requested_token():
    # The parser skips the argument of \text, which may hold "$".
    source = r"\text{if $x$} y"
    lexer = Lexer(source, len(source), "<input>")
    assert lexer.token(0).value == "text"
    assert lexer.token(source.index(" y")).value == "y"


@pytest.mark.parametrize(
    ("source", "message", "start", "end"),
    [
        ("a\n\nb", "blank line inside math", 2, 2),
        ("a\n  \nb", "blank line inside math", 2, 4),
        ("a %c\n\nb", "blank line inside math", 5, 5),
        ("x $y$", "unexpected '$' inside math", 2, 3),
        (r"x \[y\]", r"unexpected '\[' inside math", 2, 4),
        (r"x \)", r"unexpected '\)' inside math", 2, 4),
        ("x \\", "expected a command name after '\\'", 2, 3),
    ],
)
def test_lex_errors(source, message, start, end):
    with pytest.raises(LatexSyntaxError) as exc:
        tokenize(source)
    assert exc.value.message == message
    assert exc.value.span == Span("<input>", start, end)
