"""Stage 1: LaTeX source -> LaTeX AST. Knows LaTeX syntax, nothing about meaning."""

from latex2typst.latex.errors import LatexSyntaxError
from latex2typst.latex.parser import parse

__all__ = ["LatexSyntaxError", "parse"]
