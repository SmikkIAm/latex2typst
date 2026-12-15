"""Compile tests: the converter's output must be valid Typst."""

from pathlib import Path

import pytest

from latex2typst import convert
from tests.typst_compile import assert_compiles

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.tex"))

# Short inputs that cover what the converter supports today.
SNIPPETS = [
    r"\section{Intro}",
    "\\section{A}\n\\subsection{B}\n\\subsubsection{C}\n\\section{D}",
    "\\section{A}\n\\section*{Preface}\n\\subsection*{Aside}",
    r"\section{Price: #1 [draft] *now* _here_ @me <tag> `code`}",
    "- not a list\n\n+ not a list\n\n= not a heading\n\n1. not a list\n\n/ not a term",
    r"before \foo{x} after",
    "\\begin{document}\nHello\n\n\\begin{weird}x\\end{weird}\n\\end{document}",
]


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_example_compiles(path):
    assert_compiles(convert(path.read_text()))


@pytest.mark.parametrize("source", SNIPPETS)
def test_snippet_compiles(source):
    assert_compiles(convert(source))


def test_broken_typst_fails():
    with pytest.raises(AssertionError, match="could not compile"):
        assert_compiles("#foo(")
