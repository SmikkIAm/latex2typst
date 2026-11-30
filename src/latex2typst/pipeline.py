"""Wire the four stages together: parse -> to IR -> to Typst tree -> print."""

from __future__ import annotations

from dataclasses import dataclass

from latex2typst.diagnostics import Diagnostics
from latex2typst.latex import parse
from latex2typst.to_ir import latex_to_ir
from latex2typst.to_typst import ir_to_typst
from latex2typst.typst import print_typst


@dataclass
class Result:
    output: str
    diagnostics: Diagnostics


def transpile(source: str, file: str = "<input>") -> Result:
    """Convert LaTeX source to Typst and collect diagnostics.

    Raises ``LatexSyntaxError`` if the input cannot be parsed.
    """
    diags = Diagnostics()
    latex_doc = parse(source, file)
    ir_doc = latex_to_ir(latex_doc, source, diags)
    typst_doc = ir_to_typst(ir_doc, diags)
    return Result(print_typst(typst_doc), diags)


def convert(source: str) -> str:
    """Convert LaTeX source to Typst markup."""
    return transpile(source).output
