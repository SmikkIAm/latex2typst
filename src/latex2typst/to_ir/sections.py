"""Sectioning: \\section, \\subsection, \\subsubsection (starred or numbered)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from latex2typst import ir
from latex2typst.latex import ast as latex

if TYPE_CHECKING:
    from latex2typst.to_ir.builder import IRBuilder

LEVELS = {
    "section": 1,
    "subsection": 2,
    "subsubsection": 3,
}


def heading(cmd: latex.Command, builder: IRBuilder) -> None:
    # The optional [short title] is only for the table of contents; it is dropped.
    title = cmd.required[0]
    builder.add_block(
        ir.Heading(
            level=LEVELS[cmd.name],
            numbered=not cmd.star,
            content=builder.inlines(title.children),
            span=cmd.span,
        )
    )


COMMANDS = {name: heading for name in LEVELS}
