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
    SpecialsSpec,
)

COMMANDS: dict[str, str] = {
    "section": "*[{",
    "subsection": "*[{",
    "subsubsection": "*[{",
    # Text styles. Declarations (\bf, \itshape, \em) take no arguments.
    "textbf": "{",
    "textit": "{",
    "emph": "{",
    "underline": "{",
    "texttt": "{",
    "textsc": "{",
    "sout": "{",
    "textsuperscript": "{",
    "textsubscript": "{",
    # Labels, references and citations.
    "label": "{",
    "ref": "*{",
    "eqref": "{",
    "cite": "[[{",
}

ENVIRONMENTS: dict[str, str] = {
    "document": "",
}


def latex_context() -> LatexContextDb:
    """The pylatexenc context built from the tables above.

    ``&`` is the only "special", so that it gets its own node. ``~``, ``--`` and
    the like deliberately stay plain characters.
    """
    db = LatexContextDb()
    db.add_context_category(
        "latex2typst",
        macros=[MacroSpec(name, spec) for name, spec in COMMANDS.items()],
        environments=[
            EnvironmentSpec(name, spec) for name, spec in ENVIRONMENTS.items()
        ],
        specials=[SpecialsSpec("&")],
    )
    db.set_unknown_macro_spec(MacroSpec(""))
    db.set_unknown_environment_spec(EnvironmentSpec(""))
    return db
