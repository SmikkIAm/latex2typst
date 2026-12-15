"""Rewrite the expected ``.typ`` files from the converter's current output.

    uv run python -m tests.update_golden             # every corpus file
    uv run python -m tests.update_golden sections    # only sections.tex

Prints a diff of every change. Review it before committing: the new output
becomes what the golden tests expect.
"""

from __future__ import annotations

import argparse
import difflib
from pathlib import Path

from tests.golden_corpus import expected_path, render, sources


def update(source: Path) -> str:
    """Rewrite one expected file; return the diff, empty if nothing changed."""
    path = expected_path(source)
    new = render(source)
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if new == old:
        return ""
    path.write_text(new, encoding="utf-8")
    return "".join(
        difflib.unified_diff(
            (old or "").splitlines(keepends=True),
            new.splitlines(keepends=True),
            f"{path.name} (old)",
            f"{path.name} (new)",
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Rewrite expected golden files")
    parser.add_argument("names", nargs="*", help="corpus names (default: all)")
    names = parser.parse_args().names

    corpus = {source.stem: source for source in sources()}
    if unknown := [name for name in names if name not in corpus]:
        parser.error(f"not in the corpus: {', '.join(unknown)}")

    changed = 0
    for name in names or corpus:
        if diff := update(corpus[name]):
            changed += 1
            print(diff)
    print(f"{changed} file(s) changed")


if __name__ == "__main__":
    main()
