"""Stage 2: LaTeX AST -> IR. Knows what LaTeX constructs mean, not Typst syntax."""

from latex2typst.to_ir.builder import latex_to_ir

__all__ = ["latex_to_ir"]
