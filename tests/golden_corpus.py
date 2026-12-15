"""The golden corpus: ``golden/*.tex`` inputs, each with a reviewed ``.typ``."""

from __future__ import annotations

from pathlib import Path

from latex2typst import convert

GOLDEN_DIR = Path(__file__).parent / "golden"


def sources() -> list[Path]:
    return sorted(GOLDEN_DIR.glob("*.tex"))


def expected_path(source: Path) -> Path:
    return source.with_suffix(".typ")


def render(source: Path) -> str:
    """Convert a corpus file to exactly what the CLI would write."""
    return convert(source.read_text(encoding="utf-8")) + "\n"
