"""Unit tests per stage, on hand-built input trees."""

import pytest

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics
from latex2typst.latex import LatexSyntaxError, parse
from latex2typst.latex import ast as latex
from latex2typst.to_ir import latex_to_ir
from latex2typst.to_typst import ir_to_typst
from latex2typst.typst import ast as typst
from latex2typst.typst import print_typst

# -- 1. Parse ------------------------------------------------------------------


def test_parse_section():
    doc = parse(r"\section{Intro}")
    assert doc.body == [
        latex.Command(
            "section", star=False, args=[latex.Arg("required", [latex.Text("Intro")])]
        )
    ]


def test_parse_starred_section_with_short_title():
    (cmd,) = parse(r"\section*[S]{Long}").body
    assert cmd == latex.Command(
        "section",
        star=True,
        args=[
            latex.Arg("optional", [latex.Text("S")]),
            latex.Arg("required", [latex.Text("Long")]),
        ],
    )


def test_parse_unknown_command_takes_no_arguments():
    assert parse(r"\foo{x}").body == [
        latex.Command("foo"),
        latex.Group([latex.Text("x")]),
    ]


def test_parse_splits_preamble_and_body():
    doc = parse("\\documentclass{article}\n\\begin{document}\nHi\n\\end{document}")
    assert doc.preamble[0] == latex.Command("documentclass")
    assert doc.body == [latex.Text("\n"), latex.Text("Hi"), latex.Text("\n")]


def test_parse_missing_brace_reports_position():
    with pytest.raises(LatexSyntaxError) as exc:
        parse("text \\section{Intro")
    assert exc.value.message == "missing '}'"
    assert exc.value.span.start == 13


# -- 2. To IR ------------------------------------------------------------------


def _to_ir(*body: latex.Node) -> ir.Document:
    return latex_to_ir(latex.Document([], list(body)), "", Diagnostics())


@pytest.mark.parametrize(
    ("name", "level"), [("section", 1), ("subsection", 2), ("subsubsection", 3)]
)
def test_to_ir_heading_levels(name, level):
    doc = _to_ir(latex.Command(name, args=[latex.Arg("required", [latex.Text("T")])]))
    assert doc.blocks == [ir.Heading(level, numbered=True, content=[ir.Text("T")])]


def test_to_ir_starred_heading_is_unnumbered():
    cmd = latex.Command("section", star=True, args=[latex.Arg("required", [])])
    assert _to_ir(cmd).blocks == [ir.Heading(1, numbered=False, content=[])]


def test_to_ir_unknown_command_is_unsupported_with_warning():
    diags = Diagnostics()
    source = r"\foo"
    doc = latex_to_ir(parse(source), source, diags)
    assert doc.blocks == [
        ir.Paragraph([ir.Unsupported(r"\foo", r"unknown command \foo")])
    ]
    assert [d.message for d in diags.items] == [r"command \foo is not supported yet"]


# -- 3. To Typst tree ----------------------------------------------------------


NUMBERING_RULE = typst.SetRule("heading", [typst.Arg("numbering", typst.Str("1."))])


def test_to_typst_numbered_heading_adds_numbering_rule():
    doc = ir.Document([ir.Heading(2, numbered=True, content=[ir.Text("T")])])
    assert ir_to_typst(doc, Diagnostics()).children == [
        NUMBERING_RULE,
        typst.Parbreak(),
        typst.Heading(2, [typst.Text("T")]),
    ]


def test_to_typst_unnumbered_heading_alone_is_short_form():
    doc = ir.Document([ir.Heading(1, numbered=False, content=[ir.Text("T")])])
    assert ir_to_typst(doc, Diagnostics()).children == [
        typst.Heading(1, [typst.Text("T")])
    ]


def test_to_typst_unnumbered_heading_among_numbered_is_function_call():
    doc = ir.Document(
        [
            ir.Heading(1, numbered=True, content=[ir.Text("A")]),
            ir.Heading(2, numbered=False, content=[ir.Text("B")]),
        ]
    )
    assert ir_to_typst(doc, Diagnostics()).children[-1] == typst.FuncCall(
        "heading",
        [
            typst.Arg("level", typst.Int(2)),
            typst.Arg("numbering", typst.NoneLit()),
        ],
        [[typst.Text("B")]],
    )


# -- 4. Print ------------------------------------------------------------------


def test_print_heading():
    doc = typst.Document([typst.Heading(3, [typst.Text("Deep")])])
    assert print_typst(doc) == "=== Deep"


def test_print_escapes_heading_body_start():
    doc = typst.Document([typst.Heading(1, [typst.Text("- not a list")])])
    assert print_typst(doc) == r"= \- not a list"


def test_print_set_rule_escapes_string():
    rule = typst.SetRule("heading", [typst.Arg("numbering", typst.Str('a"b\\'))])
    assert print_typst(typst.Document([rule])) == r'#set heading(numbering: "a\"b\\")'


def test_print_function_call_with_content():
    call = typst.FuncCall(
        "heading",
        [typst.Arg("numbering", typst.NoneLit())],
        [[typst.Text("- x]")]],
    )
    assert print_typst(typst.Document([call])) == r"#heading(numbering: none)[\- x\]]"
