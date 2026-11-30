"""Argument signatures, in pylatexenc notation.

``*`` is an optional star, ``[`` an optional ``[...]`` argument and ``{`` a
required argument. ``"section": "*[{"`` means ``\\section*[short]{Title}``.

A command that is not listed takes no arguments, which is how TeX itself
behaves: ``\\foo{x}`` is ``\\foo`` followed by the group ``{x}``.
"""

from pylatexenc.macrospec import EnvironmentSpec, LatexContextDb, MacroSpec

COMMANDS: dict[str, str] = {
    "section": "*[{",
    "subsection": "*[{",
    "subsubsection": "*[{",
}

ENVIRONMENTS: dict[str, str] = {
    "document": "",
}


def latex_context() -> LatexContextDb:
    """The pylatexenc context built from the tables above.

    It deliberately has no "specials": ``~``, ``--`` and the like stay plain
    characters, as they were before pylatexenc was used.
    """
    db = LatexContextDb()
    db.add_context_category(
        "latex2typst",
        macros=[MacroSpec(name, spec) for name, spec in COMMANDS.items()],
        environments=[
            EnvironmentSpec(name, spec) for name, spec in ENVIRONMENTS.items()
        ],
    )
    db.set_unknown_macro_spec(MacroSpec(""))
    db.set_unknown_environment_spec(EnvironmentSpec(""))
    return db
