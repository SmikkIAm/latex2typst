"""Argument signatures, in pylatexenc notation.

``*`` is an optional star, ``[`` an optional ``[...]`` argument and ``{`` a
required argument. ``"section": "*[{"`` means ``\\section*[short]{Title}``.

A command that is not listed takes no arguments, which is how TeX itself
behaves: ``\\foo{x}`` is ``\\foo`` followed by the group ``{x}``.
"""

from pylatexenc.macrospec import (
    EnvironmentSpec,
    LatexContextDb,
    MacroSpec,
    MacroStandardArgsParser,
    ParsedMacroArgs,
    SpecialsSpec,
)

COMMANDS: dict[str, str] = {
    "section": "*[{",
    "subsection": "*[{",
    "subsubsection": "*[{",
}

LIST_AND_TABLE_COMMANDS: dict[str, str] = {
    # Lists.
    "item": "[",
    # Tables. ``\hline`` takes no arguments; ``\\`` is in ``latex_context``.
    "multicolumn": "{{{",
    "multirow": "[{[{[{",
    "cline": "{",
    "caption": "*[{",
}

ENVIRONMENTS: dict[str, str] = {
    "document": "",
    # Lists. The optional argument is enumitem's, e.g. ``[label=(\alph*)]``.
    "itemize": "[",
    "enumerate": "[",
    "description": "[",
    # Tables.
    "tabular": "[{",
    "table": "[",
}


class _RowEndArgsParser(MacroStandardArgsParser):
    """The arguments of ``\\\\``: a star and a length, as in ``\\\\*[2pt]``.

    Both must follow directly. After a space, ``[`` and ``*`` belong to the next
    row, as in the formula ``a \\\\ [0,1)``.
    """

    def __init__(self) -> None:
        super().__init__("*[", optional_arg_no_space=True)

    def parse_args(self, w, pos, parsing_state=None):
        if not w.s.startswith(("*", "["), pos):
            return ParsedMacroArgs(argspec="*[", argnlist=[None, None]), pos, 0
        return super().parse_args(w, pos, parsing_state)


def latex_context() -> LatexContextDb:
    """The pylatexenc context built from the tables above.

    ``&`` is the only "special", so that it gets its own node. ``~``, ``--`` and
    the like deliberately stay plain characters.
    """
    db = LatexContextDb()
    db.add_context_category(
        "latex2typst",
        macros=[
            *(MacroSpec(name, spec) for name, spec in COMMANDS.items()),
            *(MacroSpec(n, spec) for n, spec in LIST_AND_TABLE_COMMANDS.items()),
            MacroSpec("\\", _RowEndArgsParser()),
        ],
        environments=[
            EnvironmentSpec(name, spec) for name, spec in ENVIRONMENTS.items()
        ],
        specials=[SpecialsSpec("&")],
    )
    db.set_unknown_macro_spec(MacroSpec(""))
    db.set_unknown_environment_spec(EnvironmentSpec(""))
    return db
