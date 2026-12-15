from __future__ import annotations

import typst


def assert_compiles(source: str) -> None:
    """Fail the test if ``source`` does not compile, showing Typst's own message."""
    try:
        _, warnings = typst.compile_with_warnings(source.encode(), format="pdf")
    except typst.TypstError as err:
        raise AssertionError(
            f"Typst could not compile the output:\n{err.diagnostic}\n--- source ---\n{source}"
        ) from None
    assert not warnings, [w.message for w in warnings]
