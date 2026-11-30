from latex2typst import convert

NUMBERING = '#set heading(numbering: "1.")\n\n'


def test_section():
    assert convert(r"\section{Intro}") == NUMBERING + "= Intro"


def test_subsection():
    assert convert(r"\subsection{Details}") == NUMBERING + "== Details"


def test_subsubsection():
    assert convert(r"\subsubsection{More}") == NUMBERING + "=== More"


def test_mixed_headings():
    src = "\\section{A}\n\\subsection{B}\n\\subsubsection{C}\n\\section{D}"
    assert convert(src) == NUMBERING + "= A\n== B\n=== C\n= D"


def test_only_starred_headings_need_no_numbering():
    src = "\\section*{Intro}\n\\subsection*{Details}"
    assert convert(src) == "= Intro\n== Details"


def test_starred_headings_among_numbered_ones():
    src = "\\section*{Preface}\n\\section{A}\n\\subsection*{Aside}"
    assert convert(src) == NUMBERING + (
        "#heading(numbering: none)[Preface]\n"
        "= A\n"
        "#heading(level: 2, numbering: none)[Aside]"
    )


def test_short_title_is_dropped():
    assert convert(r"\section[Short]{Long title}") == NUMBERING + "= Long title"


def test_heading_then_paragraphs():
    src = "\\section{A}\nFirst line\nsecond line.\n\nNext paragraph.\n\\subsection{B}"
    assert convert(src) == NUMBERING + (
        "= A\nFirst line\nsecond line.\n\nNext paragraph.\n\n== B"
    )


def test_multiline_title_stays_on_one_line():
    assert convert("\\section{A\n  long title}") == NUMBERING + "= A long title"


def test_document_environment():
    src = "\\documentclass{article}\n\\begin{document}\n\\section{A}\n\\end{document}"
    assert convert(src) == NUMBERING + "= A"


def test_heading_text_is_escaped():
    assert convert(r"\section{C# and *stars*}") == NUMBERING + r"= C\# and \*stars\*"


def test_text_that_looks_like_a_heading_is_escaped():
    assert convert("\\section{A}\n= not a heading") == NUMBERING + (
        "= A\n\\= not a heading"
    )


def test_plain_text_only():
    assert convert("Just text,\nno headings.") == "Just text,\nno headings."
