"""Stage 1 for lists and tables: the arguments of their commands."""

import pytest

from latex2typst.latex import ast as latex
from latex2typst.latex import parse


def required(*children):
    return latex.Arg("required", list(children))


def optional(*children):
    return latex.Arg("optional", list(children))


# -- Lists ---------------------------------------------------------------------


@pytest.mark.parametrize("name", ["itemize", "enumerate", "description"])
def test_list_items(name):
    (env,) = parse(rf"\begin{{{name}}}\item a\item[T] b\end{{{name}}}").body
    assert env == latex.Environment(
        name,
        children=[
            latex.Command("item"),
            latex.Text("a"),
            latex.Command("item", args=[optional(latex.Text("T"))]),
            latex.Text(" b"),
        ],
    )


def test_list_options_are_an_argument():
    (env,) = parse(r"\begin{enumerate}[label=(\alph*)]\item a\end{enumerate}").body
    assert env.args == [
        optional(latex.Text("label=("), latex.Command("alph"), latex.Text("*)"))
    ]


def test_nested_list():
    (outer,) = parse(
        r"\begin{itemize}\item a"
        r"\begin{enumerate}\item b\end{enumerate}\end{itemize}"
    ).body
    inner = latex.Environment(
        "enumerate", children=[latex.Command("item"), latex.Text("b")]
    )
    assert outer.children == [latex.Command("item"), latex.Text("a"), inner]


def test_item_term_with_brackets_and_commands():
    (cmd, _) = parse(r"\item[{[a]} \foo] b").body
    assert cmd.args == [
        optional(
            latex.Group([latex.Text("[a]")]), latex.Text(" "), latex.Command("foo")
        )
    ]


# -- Tables --------------------------------------------------------------------


def test_table_float():
    (env,) = parse(
        r"\begin{table}[ht]\centering\caption[S]{Long}"
        r"\begin{tabular}[t]{lc}\hline a&b\end{tabular}\end{table}"
    ).body
    tabular = latex.Environment(
        "tabular",
        args=[optional(latex.Text("t")), required(latex.Text("lc"))],
        children=[
            latex.Command("hline"),
            latex.Text("a"),
            latex.AlignTab(),
            latex.Text("b"),
        ],
    )
    caption = latex.Command(
        "caption", args=[optional(latex.Text("S")), required(latex.Text("Long"))]
    )
    assert env == latex.Environment(
        "table",
        args=[optional(latex.Text("ht"))],
        children=[latex.Command("centering"), caption, tabular],
    )


def test_starred_caption():
    assert parse(r"\caption*{x}").body == [
        latex.Command("caption", star=True, args=[required(latex.Text("x"))])
    ]


def test_cline():
    assert parse(r"\cline{2-3}").body == [
        latex.Command("cline", args=[required(latex.Text("2-3"))])
    ]


def test_multicolumn():
    (cmd,) = parse(r"\multicolumn{2}{|c|}{a b}").body
    assert cmd.required == [
        required(latex.Text("2")),
        required(latex.Text("|c|")),
        required(latex.Text("a b")),
    ]


@pytest.mark.parametrize(
    "source",
    [
        r"\multirow{2}{*}{x}",
        r"\multirow{2}*{x}",
        r"\multirow[t]{2}{*}[3pt]{x}",
        r"\multirow[t]{2}[1]{*}[3pt]{x}",
    ],
)
def test_multirow_required_arguments_are_rows_width_and_text(source):
    (cmd,) = parse(source).body
    assert cmd.required == [
        required(latex.Text("2")),
        required(latex.Text("*")),
        required(latex.Text("x")),
    ]


# -- Row ends ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "row_end"),
    [
        (r"\\", latex.Command("\\")),
        (r"\\*", latex.Command("\\", star=True)),
        (r"\\[2pt]", latex.Command("\\", args=[optional(latex.Text("2pt"))])),
        (
            r"\\*[2pt]",
            latex.Command("\\", star=True, args=[optional(latex.Text("2pt"))]),
        ),
    ],
)
def test_row_end(source, row_end):
    assert parse(source).body == [row_end]
    assert parse(f"a{source}b").body == [latex.Text("a"), row_end, latex.Text("b")]


@pytest.mark.parametrize("rest", [" [0,1)", "\n[x]", " * b"])
def test_after_a_space_the_next_row_starts(rest):
    assert parse(rf"\\{rest}").body == [latex.Command("\\"), latex.Text(rest)]
    assert latex.Text(rest) in parse(rf"\[a\\{rest}\]").body
