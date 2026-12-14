"""Every Typst node made from the IR carries a span back to the LaTeX source."""

import pytest

from latex2typst.diagnostics import Diagnostics
from latex2typst.latex import parse
from latex2typst.to_ir import latex_to_ir
from latex2typst.to_typst import ir_to_typst
from latex2typst.typst import ast as typst

SYNTHETIC = (typst.SetRule, typst.Arg, typst.Str, typst.Int, typst.NoneLit)

SOURCES = [
    "\\section{A}\n\\subsection*{B}\nSome text\non two lines.\n\nNext paragraph.",
    r"before \foo{x} after",
]


def typst_tree(source):
    diags = Diagnostics()
    return ir_to_typst(latex_to_ir(parse(source), source, diags), diags)


@pytest.mark.parametrize("source", SOURCES)
def test_typst_nodes_from_source_have_spans(source):
    doc = typst_tree(source)
    separators = {
        id(node)
        for node in doc.children
        if isinstance(node, (typst.Space, typst.Parbreak))
    }
    missing = [
        node
        for node in typst.walk(doc)
        if not isinstance(node, SYNTHETIC)
        and id(node) not in separators
        and node.span is None
    ]
    assert missing == []
