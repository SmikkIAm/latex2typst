"""Argument signatures, in pylatexenc notation.

``*`` is an optional star, ``[`` an optional ``[...]`` argument and ``{`` a
required argument. ``"section": "*[{"`` means ``\\section*[short]{Title}``.

A command that is not listed takes no arguments, which is how TeX itself
behaves: ``\\foo{x}`` is ``\\foo`` followed by the group ``{x}``.
"""

COMMANDS: dict[str, str] = {
    "section": "*[{",
    "subsection": "*[{",
    "subsubsection": "*[{",
}

ENVIRONMENTS: dict[str, str] = {
    "document": "",
}


def command_spec(name: str) -> str:
    return COMMANDS.get(name, "")


def environment_spec(name: str) -> str:
    return ENVIRONMENTS.get(name, "")
