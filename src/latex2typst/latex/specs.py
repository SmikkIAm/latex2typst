"""Argument signatures, in pylatexenc notation.

``*`` is an optional star, ``[`` an optional ``[...]`` argument and ``{`` a
required argument. ``"section": "*[{"`` means ``\\section*[short]{Title}``.

A command that is not listed takes no arguments, which is how TeX itself
behaves: ``\\foo{x}`` is ``\\foo`` followed by the group ``{x}``.

pylatexenc reads ``COMMANDS`` and ``ENVIRONMENTS``, whose arguments are text.
The other tables are only for our own math parser.
"""

from pylatexenc.macrospec import (
    EnvironmentSpec,
    LatexContextDb,
    MacroSpec,
    SpecialsSpec,
)

# Do not add ``\\`` here. pylatexenc applies these signatures inside math too, where
# the ``[`` in ``a \\ [0,1)`` would be taken for an optional argument.
COMMANDS: dict[str, str] = {
    # Text inside math.
    "text": "{",
    "mbox": "{",
    "tag": "*{",
    # Sections.
    "section": "*[{",
    "subsection": "*[{",
    "subsubsection": "*[{",
}

ENVIRONMENTS: dict[str, str] = {
    "document": "",
}

# Commands whose arguments are math. Inside math this table comes before
# ``COMMANDS``, so ``\underline`` can be in both. ``\left`` and ``\right`` are not
# listed: they are part of the math grammar.
MATH_COMMANDS: dict[str, str] = {
    # Fractions, binomials and roots.
    "frac": "{{",
    "dfrac": "{{",
    "tfrac": "{{",
    "cfrac": "[{{",
    "binom": "{{",
    "dbinom": "{{",
    "tbinom": "{{",
    "sqrt": "[{",
    # Accents, and lines or braces over and under.
    "hat": "{",
    "widehat": "{",
    "check": "{",
    "tilde": "{",
    "widetilde": "{",
    "acute": "{",
    "grave": "{",
    "dot": "{",
    "ddot": "{",
    "dddot": "{",
    "breve": "{",
    "bar": "{",
    "vec": "{",
    "mathring": "{",
    "overline": "{",
    "underline": "{",
    "overbrace": "{",
    "underbrace": "{",
    "overrightarrow": "{",
    "overleftarrow": "{",
    # Stacked symbols.
    "overset": "{{",
    "underset": "{{",
    "stackrel": "{{",
    "substack": "{",
    "xrightarrow": "[{",
    "xleftarrow": "[{",
    # Math alphabets.
    "mathbb": "{",
    "mathbf": "{",
    "mathcal": "{",
    "mathfrak": "{",
    "mathit": "{",
    "mathrm": "{",
    "mathscr": "{",
    "mathsf": "{",
    "mathtt": "{",
    "boldsymbol": "{",
    "bm": "{",
    # Operators and modifiers.
    "operatorname": "*{",
    "pmod": "{",
    "not": "{",
    "boxed": "{",
    "phantom": "{",
    # Delimiters with a fixed size; the argument is the delimiter.
    "middle": "{",
    "big": "{",
    "Big": "{",
    "bigg": "{",
    "Bigg": "{",
    "bigl": "{",
    "Bigl": "{",
    "biggl": "{",
    "Biggl": "{",
    "bigm": "{",
    "Bigm": "{",
    "biggm": "{",
    "Biggm": "{",
    "bigr": "{",
    "Bigr": "{",
    "biggr": "{",
    "Biggr": "{",
}

# Environments that start math mode when they appear in text.
DISPLAY_MATH_ENVIRONMENTS: dict[str, str] = {
    "equation": "",
    "equation*": "",
    "align": "",
    "align*": "",
    "gather": "",
    "gather*": "",
}

# All math environments; the rest may only appear inside math. Their arguments, such
# as the column spec of ``array``, are text.
MATH_ENVIRONMENTS: dict[str, str] = {
    **DISPLAY_MATH_ENVIRONMENTS,
    "aligned": "[",
    "split": "",
    "cases": "",
    "array": "[{",
    "matrix": "",
    "pmatrix": "",
    "bmatrix": "",
    "Bmatrix": "",
    "vmatrix": "",
    "Vmatrix": "",
    "smallmatrix": "",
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
