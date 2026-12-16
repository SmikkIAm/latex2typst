"""The column-spec parser: ``{l|c|p{3cm}}`` -> a list of ``Column``."""

import pytest

from latex2typst.diagnostics import Diagnostics, Span
from latex2typst.latex import LatexSyntaxError, parse
from latex2typst.latex import ast as latex
from latex2typst.latex.columns import Column, parse_columns


def columns(spec):
    """Parse ``spec`` as the argument of a tabular; return columns and warnings."""
    (env,) = parse(rf"\begin{{tabular}}{{{spec}}}\end{{tabular}}").body
    diags = Diagnostics()
    return parse_columns(env.args[0], diags), [d.message for d in diags.items]


def aligns(spec):
    result, warnings = columns(spec)
    assert warnings == []
    return [column.align for column in result]


def test_alignments():
    assert columns("lcr") == ([Column("left"), Column("center"), Column("right")], [])


def test_empty_spec():
    assert columns("") == ([], [])


@pytest.mark.parametrize("spec", [" l  c ", "l\n  c", "l % first\n c", "l\n\nc"])
def test_spaces_and_comments_do_not_matter(spec):
    assert aligns(spec) == ["left", "center"]


def test_rules():
    assert columns("|l||c|r") == (
        [
            Column("left", left_rules=1, right_rules=2),
            Column("center", right_rules=1),
            Column("right"),
        ],
        [],
    )


@pytest.mark.parametrize("letter", ["p", "m", "b"])
def test_width(letter):
    assert columns(f"{letter}{{3cm}}|r") == (
        [Column("left", [latex.Text("3cm")], right_rules=1), Column("right")],
        [],
    )


def test_width_with_a_command():
    ((column,), _) = columns(r"p{0.5\textwidth}")
    assert column.width == [latex.Text("0.5"), latex.Command("textwidth")]


@pytest.mark.parametrize(
    ("command", "align"),
    [("raggedright", "left"), ("centering", "center"), ("raggedleft", "right")],
)
def test_alignment_of_a_column_with_a_width(command, align):
    assert aligns(rf">{{\{command}\arraybackslash}}p{{3cm}}p{{3cm}}") == [align, "left"]


def test_repetition():
    assert aligns("l*{3}{c}r") == ["left", "center", "center", "center", "right"]
    assert aligns("*{0}{c}r") == ["right"]
    assert aligns("*2c") == ["center", "center"]


def test_repetition_with_rules():
    assert columns("|*{2}{c|}") == (
        [
            Column("center", left_rules=1, right_rules=1),
            Column("center", right_rules=1),
        ],
        [],
    )


def test_nested_repetition():
    assert aligns("*{2}{l*{2}{r}}") == ["left", "right", "right"] * 2


def test_empty_separator_is_dropped_silently():
    assert aligns("@{}lr@{}") == ["left", "right"]


@pytest.mark.parametrize(
    ("spec", "letter"),
    [("l@{:}l", "@"), ("l!{:}l", "!"), (r">{\bfseries}ll", ">"), (r"l<{:}l", "<")],
)
def test_ignored_parts_are_reported(spec, letter):
    result, warnings = columns(spec)
    assert result == [Column("left"), Column("left")]
    assert warnings == [f"'{letter}{{...}}' in a column spec is ignored"]


@pytest.mark.parametrize("spec", ["X", "S[table-format=1.2]", "D{.}{.}{2}"])
def test_unknown_type_is_one_left_column(spec):
    result, warnings = columns(f"c{spec}r")
    assert result == [Column("center"), Column("left"), Column("right")]
    assert warnings == [f"unknown column type '{spec[0]}' is treated as 'l'"]


def test_unexpected_content_is_reported():
    assert columns(r"l\foo") == (
        [Column("left")],
        ["unexpected content in a column spec"],
    )


@pytest.mark.parametrize("spec", ["lp", "l@", "l*", "l*{2}", "l*{x}{c}", "l*{}{c}"])
def test_bad_argument_points_at_the_letter(spec):
    with pytest.raises(LatexSyntaxError) as exc:
        columns(spec)
    start = len(r"\begin{tabular}{l")
    assert exc.value.span == Span("<input>", start, start + 1)


def test_multicolumn_spec():
    (cmd,) = parse(r"\multicolumn{2}{|c|}{x}").body
    assert parse_columns(cmd.required[1], Diagnostics()) == [
        Column("center", left_rules=1, right_rules=1)
    ]


def test_hand_built_spec_without_spans():
    spec = latex.Arg("required", [latex.Text("lc")])
    assert parse_columns(spec, Diagnostics()) == [Column("left"), Column("center")]


def test_column_span_is_its_letter():
    result, _ = columns("l| p{3cm}")
    start = len(r"\begin{tabular}{")
    assert [c.span for c in result] == [
        Span("<input>", start, start + 1),
        Span("<input>", start + 3, start + 4),
    ]
