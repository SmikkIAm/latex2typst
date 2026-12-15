"""Stage 1 for text styles, labels, references and citations."""

import pytest

from latex2typst.diagnostics import Span
from latex2typst.latex import LatexSyntaxError, parse
from latex2typst.latex import ast as latex

STYLES = [
    "textbf",
    "textit",
    "emph",
    "underline",
    "texttt",
    "textsc",
    "sout",
    "textsuperscript",
    "textsubscript",
]


def required(*children):
    return latex.Arg("required", list(children))


def optional(*children):
    return latex.Arg("optional", list(children))


# -- Styles --------------------------------------------------------------------


@pytest.mark.parametrize("name", STYLES)
def test_style_takes_its_argument(name):
    assert parse(rf"\{name}{{x}} y").body == [
        latex.Command(name, args=[required(latex.Text("x"))]),
        latex.Text(" y"),
    ]


def test_nested_styles():
    (cmd,) = parse(r"\textbf{a \emph{b} c}").body
    emph = latex.Command("emph", args=[required(latex.Text("b"))])
    assert cmd == latex.Command(
        "textbf", args=[required(latex.Text("a "), emph, latex.Text(" c"))]
    )


def test_style_in_the_middle_of_a_word():
    assert parse(r"un\emph{believ}able").body == [
        latex.Text("un"),
        latex.Command("emph", args=[required(latex.Text("believ"))]),
        latex.Text("able"),
    ]


def test_style_inside_a_section_title():
    (cmd,) = parse(r"\section{A \textbf{b}}").body
    bold = latex.Command("textbf", args=[required(latex.Text("b"))])
    assert cmd.required == [required(latex.Text("A "), bold)]


def test_style_without_braces_takes_one_character():
    assert parse(r"\textbf xy").body == [
        latex.Command("textbf", args=[required(latex.Text("x"))]),
        latex.Text("y"),
    ]


@pytest.mark.parametrize("name", ["bf", "itshape", "em"])
def test_declaration_takes_no_argument(name):
    assert parse(rf"{{\{name} x}}").body == [
        latex.Group([latex.Command(name), latex.Text("x")])
    ]


def test_style_spans():
    source = r"a \textbf{bc}"
    (_, cmd) = parse(source).body
    (arg,) = cmd.args
    assert cmd.span == Span("<input>", 2, len(source))
    assert arg.span == Span("<input>", 9, len(source))
    assert arg.children[0].span == Span("<input>", 10, 12)


def test_unclosed_style_points_at_the_command():
    with pytest.raises(LatexSyntaxError) as exc:
        parse(r"text \textbf{bold")
    assert exc.value.span.start == 5


# -- Labels and references -----------------------------------------------------


@pytest.mark.parametrize("name", ["label", "ref", "eqref"])
@pytest.mark.parametrize("key", ["sec:intro", "eq:a_b-1", "fig.2", "my key"])
def test_key_stays_one_text(name, key):
    assert parse(rf"\{name}{{{key}}}").body == [
        latex.Command(name, args=[required(latex.Text(key))])
    ]


def test_starred_ref():
    assert parse(r"\ref*{a}").body == [
        latex.Command("ref", star=True, args=[required(latex.Text("a"))])
    ]


def test_label_after_a_section_is_a_separate_command():
    assert parse("\\section{A}\n\\label{sec:a}").body == [
        latex.Command("section", args=[required(latex.Text("A"))]),
        latex.Text("\n"),
        latex.Command("label", args=[required(latex.Text("sec:a"))]),
    ]


def test_label_inside_an_environment():
    (env,) = parse(r"\begin{equation}x\label{eq:1}\end{equation}").body
    assert env.children == [
        latex.Text("x"),
        latex.Command("label", args=[required(latex.Text("eq:1"))]),
    ]


# -- Citations -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "args"),
    [
        (r"\cite{k}", [required(latex.Text("k"))]),
        # Splitting the keys is stage 2's job.
        (r"\cite{a, b}", [required(latex.Text("a, b"))]),
        (
            r"\cite[p. 5]{k}",
            [optional(latex.Text("p. 5")), required(latex.Text("k"))],
        ),
        (
            r"\cite[see][p. 5]{k}",
            [
                optional(latex.Text("see")),
                optional(latex.Text("p. 5")),
                required(latex.Text("k")),
            ],
        ),
    ],
)
def test_cite(source, args):
    assert parse(source).body == [latex.Command("cite", args=args)]
