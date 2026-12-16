"""Every node made from the source has a span, in all three trees.

Runs over the golden corpus, so a new feature is covered by its golden file.
"""

import pytest

from latex2typst import ir
from latex2typst.diagnostics import Diagnostics
from latex2typst.latex import ast as latex
from latex2typst.latex import parse
from latex2typst.to_ir import latex_to_ir
from latex2typst.to_typst import ir_to_typst
from latex2typst.typst import ast as typst
from tests import golden_corpus
from tests.test_typst_spans import SYNTHETIC

FILE = "corpus.tex"

# Syntax the corpus cannot hold, or does not have a feature for yet.
SNIPPETS = {
    "empty": "",
    "math": r"$x$ \(y\) \[a & b\]",
    "single-token-argument": r"\section\foo",
    "list": "\\begin{itemize}[nosep]\\item a\\item[b] c\\end{itemize}",
    "table": (
        "\\begin{table}[ht]\\caption[S]{Long}\\begin{tabular}{l|p{3cm}}"
        "\\hline a & b \\\\[2pt] \\multicolumn{2}{c}{x} \\\\"
        "\\end{tabular}\\end{table}"
    ),
}

CASES = [
    pytest.param(path.read_text(encoding="utf-8"), id=path.stem)
    for path in golden_corpus.sources()
] + [pytest.param(source, id=name) for name, source in SNIPPETS.items()]


def trees(source):
    diags = Diagnostics()
    latex_doc = parse(source, FILE)
    ir_doc = latex_to_ir(latex_doc, source, diags)
    return latex_doc, ir_doc, ir_to_typst(ir_doc, diags)


def assert_spans(nodes, source):
    nodes = list(nodes)
    assert [node for node in nodes if node.span is None] == []
    outside = [
        (node, node.span)
        for node in nodes
        if node.span.file != FILE
        or not 0 <= node.span.start <= node.span.end <= len(source)
    ]
    assert outside == []


@pytest.mark.parametrize("source", CASES)
def test_latex_spans(source):
    doc, _, _ = trees(source)
    assert_spans(latex.walk(doc), source)


@pytest.mark.parametrize("source", CASES)
def test_latex_text_spans_match_the_source(source):
    doc, _, _ = trees(source)
    for node in latex.walk(doc):
        if isinstance(node, latex.Text):
            assert source[node.span.start : node.span.end] == node.value


@pytest.mark.parametrize("source", CASES)
def test_ir_spans(source):
    _, doc, _ = trees(source)
    assert_spans(ir.walk(doc), source)


@pytest.mark.parametrize("source", CASES)
def test_typst_spans(source):
    _, _, doc = trees(source)
    # Separators between blocks and set rules are made by stage 3, not the source.
    separators = {
        id(node)
        for node in doc.children
        if isinstance(node, (typst.Space, typst.Parbreak)) and node.span is None
    }
    from_source = (
        node
        for node in typst.walk(doc)
        if not isinstance(node, SYNTHETIC) and id(node) not in separators
    )
    assert_spans(from_source, source)
