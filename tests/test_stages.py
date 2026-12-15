"""Unit tests per stage, on hand-built input trees."""

import pytest

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics, Span
from latex2typst.latex import LatexSyntaxError, parse
from latex2typst.latex import ast as latex
from latex2typst.to_ir import builder as ir_builder
from latex2typst.to_ir import latex_to_ir
from latex2typst.to_ir import text as ir_text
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
    assert doc.body == [latex.Text("\nHi\n")]


def test_parse_missing_brace_points_at_what_was_left_open():
    with pytest.raises(LatexSyntaxError) as exc:
        parse("text \\section{Intro")
    assert "expecting '}'" in exc.value.message
    assert exc.value.span.start == 5  # the \section whose argument is unclosed


def test_parse_mismatched_end_points_at_end():
    with pytest.raises(LatexSyntaxError) as exc:
        parse(r"\begin{a}x\end{b}")
    assert exc.value.span.start == 10


def test_parse_blank_line_is_par_break():
    assert parse("A\n  \nB").body == [
        latex.Text("A"),
        latex.ParBreak(),
        latex.Text("B"),
    ]


def test_parse_comment_eats_line_end_and_indentation():
    doc = parse("A %c\n   B")
    assert doc.body == [latex.Text("A "), latex.Comment("c"), latex.Text("B")]
    assert doc.body[1].span.end == 4


@pytest.mark.parametrize("source", ["A %c\n\nB", "A %c\n  \n  B"])
def test_parse_blank_line_after_comment_is_par_break(source):
    assert parse(source).body == [
        latex.Text("A "),
        latex.Comment("c"),
        latex.ParBreak(),
        latex.Text("B"),
    ]


def test_parse_command_span_excludes_skipped_spaces():
    (cmd, text) = parse(r"\foo  bar").body
    assert (cmd, text) == (latex.Command("foo"), latex.Text("bar"))
    assert (cmd.span.start, cmd.span.end) == (0, 4)


def test_parse_single_token_argument():
    (cmd,) = parse(r"\section\foo").body
    assert cmd.required == [latex.Arg("required", [latex.Command("foo")])]


def test_parse_math_keeps_delimiters():
    assert parse(r"$x$ \(y\)").body == [
        latex.Text("$"),
        latex.Text("x"),
        latex.Text("$"),
        latex.Text(" "),
        latex.Command("("),
        latex.Text("y"),
        latex.Command(")"),
    ]


def test_parse_ampersand_is_align_tab():
    doc = parse("a & b&&c")
    assert doc.body == [
        latex.Text("a "),
        latex.AlignTab(),
        latex.Text(" b"),
        latex.AlignTab(),
        latex.AlignTab(),
        latex.Text("c"),
    ]
    assert doc.body[1].span == Span("<input>", 2, 3)


def test_parse_align_tab_inside_environment_and_math():
    (env,) = parse(r"\begin{tabular}a&b\end{tabular}").body
    assert env.children == [latex.Text("a"), latex.AlignTab(), latex.Text("b")]
    assert latex.AlignTab() in parse(r"\[a&b\]").body


def test_parse_escaped_ampersand_is_a_command():
    assert parse(r"\&").body == [latex.Command("&")]


def test_parse_ampersand_in_comment_stays_in_comment():
    assert parse("%a & b").body == [latex.Comment("a & b")]


def test_latex_walk_yields_every_node_in_tree():
    title = latex.Text("T")
    arg = latex.Arg("required", [title])
    command = latex.Command("section", args=[arg])
    cell = latex.AlignTab()
    env = latex.Environment("tabular", children=[cell])
    preamble = latex.Command("documentclass")
    doc = latex.Document([preamble], [command, env])

    expected = [doc, preamble, command, arg, title, env, cell]
    assert [id(n) for n in latex.walk(doc)] == [id(n) for n in expected]


def test_latex_walk_yields_math_nodes():
    base, sub, sup = latex.Text("x"), latex.Text("i"), latex.Text("2")
    script = latex.Script(base, sub=[sub], sup=[sup])
    left, right, inner = latex.Text("("), latex.Text(")"), latex.Text("a")
    fenced = latex.Fenced(left, right, [inner])
    first, second = latex.MathCell([script]), latex.MathCell([fenced])
    row = latex.MathRow([first, second])
    env = latex.MathEnvironment("align", rows=[row])
    math = latex.Math(True, [env])

    expected = [
        *(math, env, row),
        *(first, script, base, sub, sup),
        *(second, fenced, left, right, inner),
    ]
    assert [id(n) for n in latex.walk(math)] == [id(n) for n in expected]


def test_line_break_command_has_no_signature():
    # pylatexenc would read "[0,1)" as an unclosed optional argument.
    (env,) = parse(r"\begin{align}a \\ [0,1)\end{align}").body
    assert env.children == [
        latex.Text("a "),
        latex.Command("\\"),
        latex.Text(" [0,1)"),
    ]


@pytest.mark.parametrize("name", ["text", "mbox", "tag"])
def test_parse_text_commands_used_in_math(name):
    assert parse(rf"\{name}{{if x}}").body == [
        latex.Command(name, args=[latex.Arg("required", [latex.Text("if x")])])
    ]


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


def test_ir_heading_label_is_keyword_only_and_participates_in_equality():
    heading = ir.Heading(1, numbered=True, content=[], label="intro")
    unlabelled = ir.Heading(1, numbered=True, content=[])

    with pytest.raises(TypeError):
        ir.Heading(1, True, [], "intro")

    assert heading.label == "intro"
    assert unlabelled.label is None
    assert heading != unlabelled


def test_to_ir_unknown_command_is_unsupported_with_warning():
    diags = Diagnostics()
    source = r"\foo"
    doc = latex_to_ir(parse(source), source, diags)
    assert doc.blocks == [
        ir.Paragraph([ir.Unsupported(r"\foo", r"unknown command \foo")])
    ]
    assert [d.message for d in diags.items] == [r"command \foo is not supported yet"]


def test_to_ir_stray_align_tab_stays_text():
    source = "a & b&c"
    doc = latex_to_ir(parse(source), source, Diagnostics())

    (paragraph,) = doc.blocks
    assert paragraph.content == [
        ir.Text("a"),
        ir.Space(),
        ir.Text("&"),
        ir.Space(),
        ir.Text("b&c"),
    ]
    assert paragraph.content[-1].span == Span("<input>", 4, 7)


def test_to_ir_registered_environment_handler(monkeypatch):
    seen = []

    def handler(env, builder):
        seen.append(env.name)
        builder.add_block(ir.Heading(1, numbered=False, content=[]))

    monkeypatch.setitem(ir_builder.ENVIRONMENTS, "dummy", handler)
    doc = _to_ir(latex.Environment("dummy"))

    assert seen == ["dummy"]
    assert doc.blocks == [ir.Heading(1, numbered=False, content=[])]


def test_to_ir_unknown_environment_is_unsupported_with_warning():
    diags = Diagnostics()
    doc = latex_to_ir(latex.Document([], [latex.Environment("unknown")]), "", diags)

    assert doc.blocks == [ir.Unsupported("", "unknown environment 'unknown'")]
    assert [d.message for d in diags.items] == [
        "environment 'unknown' is not supported yet"
    ]


def test_to_ir_blocks_returns_separate_paragraphs():
    builder = ir_builder.IRBuilder(ir_builder.BuildContext("", Diagnostics()))

    blocks = builder.blocks([latex.Text("A"), latex.ParBreak(), latex.Text("B")])

    assert blocks == [ir.Paragraph([ir.Text("A")]), ir.Paragraph([ir.Text("B")])]


@pytest.mark.parametrize("method_name", ["blocks", "inlines"])
def test_to_ir_child_builders_share_diagnostics(method_name):
    diags = Diagnostics()
    builder = ir_builder.IRBuilder(ir_builder.BuildContext("", diags))

    getattr(builder, method_name)([latex.Command("foo")])

    assert builder.diags is diags
    assert [d.message for d in diags.items] == [r"command \foo is not supported yet"]


def test_to_ir_blocks_leave_parent_paragraph_open():
    builder = ir_builder.IRBuilder(ir_builder.BuildContext("", Diagnostics()))

    builder.add_inline(ir.Text("A "))
    builder.blocks([latex.Text("child")])
    builder.add_inline(ir.Text("B"))

    assert builder.finish() == [ir.Paragraph([ir.Text("A B")])]


def test_to_ir_text_spans_cover_words_and_spaces():
    source = "ab  cd"
    doc = latex_to_ir(parse(source), source, Diagnostics())

    (paragraph,) = doc.blocks
    assert [(node.span.start, node.span.end) for node in paragraph.content] == [
        (0, 2),
        (2, 4),
        (4, 6),
    ]


def test_to_ir_line_end_has_its_own_span():
    source = "ab\ncd"
    doc = latex_to_ir(parse(source), source, Diagnostics())

    (paragraph,) = doc.blocks
    assert isinstance(paragraph.content[1], ir.SoftBreak)
    assert paragraph.content[1].span == Span("<input>", 2, 3)


def test_to_ir_text_spans_stay_none_without_source_span():
    assert [node.span for node in ir_text.split_text("ab cd")] == [None, None, None]


def test_to_ir_merged_text_span_covers_comment_gap():
    source = "a%x\nb"
    doc = latex_to_ir(parse(source), source, Diagnostics())

    (paragraph,) = doc.blocks
    (inline,) = paragraph.content
    assert inline == ir.Text("ab")
    assert inline.span == Span("<input>", 0, len(source))


def test_to_ir_softbreak_runs_cover_all_collapsed_whitespace():
    source = "a{}\n{}\nb"
    doc = latex_to_ir(parse(source), source, Diagnostics())

    (paragraph,) = doc.blocks
    assert isinstance(paragraph.content[1], ir.SoftBreak)
    assert paragraph.content[1].span == Span("<input>", 3, 7)


@pytest.mark.parametrize("spanned_first", [True, False])
def test_to_ir_merged_text_keeps_available_span(spanned_first):
    span = Span("<input>", 0, 1)
    builder = ir_builder.IRBuilder(ir_builder.BuildContext("", Diagnostics()))

    builder.add_inline(ir.Text("a", span=span if spanned_first else None))
    builder.add_inline(ir.Text("b", span=None if spanned_first else span))

    (paragraph,) = builder.finish()
    assert paragraph.content[0].span == span


def test_to_ir_paragraph_span_covers_first_word_through_last():
    source = "ab cd"
    doc = latex_to_ir(parse(source), source, Diagnostics())

    (paragraph,) = doc.blocks
    assert paragraph.span == Span("<input>", 0, len(source))


def test_to_ir_synthetic_space_between_blocks_has_no_span():
    blocks = [
        ir.Paragraph([ir.Text("A", span=Span("<input>", 0, 1))]),
        ir.Paragraph([ir.Text("B", span=Span("<input>", 2, 3))]),
    ]

    inlines = ir_text.blocks_to_inlines(blocks, Diagnostics())

    assert inlines[1] == ir.Space()
    assert inlines[1].span is None


def test_ir_walk_yields_every_node_in_tree():
    title = ir.Text("Title")
    heading = ir.Heading(1, True, [title])
    body = ir.Text("Body")
    space = ir.Space()
    unsupported = ir.Unsupported("?", "unknown")
    paragraph = ir.Paragraph([body, space, unsupported])
    document = ir.Document([heading, paragraph])

    expected_nodes = [
        document,
        heading,
        title,
        paragraph,
        body,
        space,
        unsupported,
    ]
    assert [id(node) for node in ir.walk(document)] == [
        id(node) for node in expected_nodes
    ]


@pytest.mark.parametrize(
    ("first_type", "second_type", "result_type"),
    [
        (ir.Space, ir.Space, ir.Space),
        (ir.Space, ir.SoftBreak, ir.SoftBreak),
        (ir.SoftBreak, ir.Space, ir.SoftBreak),
        (ir.SoftBreak, ir.SoftBreak, ir.SoftBreak),
    ],
)
def test_to_ir_whitespace_merge_covers_both_spans(first_type, second_type, result_type):
    builder = ir_builder.IRBuilder(ir_builder.BuildContext("", Diagnostics()))

    builder.add_inline(ir.Text("a", span=Span("<input>", 0, 1)))
    builder.add_inline(first_type(span=Span("<input>", 1, 2)))
    builder.add_inline(second_type(span=Span("<input>", 2, 3)))
    builder.add_inline(ir.Text("b", span=Span("<input>", 3, 4)))

    (paragraph,) = builder.finish()
    whitespace = paragraph.content[1]
    assert isinstance(whitespace, result_type)
    assert whitespace.span == Span("<input>", 1, 3)


def test_to_ir_environment_in_paragraph_splits_it(monkeypatch):
    def handler(env, builder):
        builder.add_block(ir.Unsupported("", "dummy"))

    monkeypatch.setitem(ir_builder.ENVIRONMENTS, "dummy", handler)
    doc = _to_ir(
        latex.Text("A"),
        latex.Environment("dummy"),
        latex.Text("B"),
    )

    assert doc.blocks == [
        ir.Paragraph([ir.Text("A")]),
        ir.Unsupported("", "dummy"),
        ir.Paragraph([ir.Text("B")]),
    ]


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
