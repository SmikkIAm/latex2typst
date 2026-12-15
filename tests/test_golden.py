"""Golden tests: each corpus file converts to its reviewed ``.typ`` and compiles.

After an intended change of the output, see ``update_golden.py``.
"""

import pytest

from tests import golden_corpus, update_golden
from tests.typst_compile import assert_compiles

SOURCES = golden_corpus.sources()


def test_corpus_is_found():
    assert SOURCES


@pytest.mark.parametrize("source", SOURCES, ids=lambda p: p.stem)
def test_golden_output(source):
    expected = golden_corpus.expected_path(source)
    assert expected.exists(), (
        f"no {expected.name}: run `uv run python -m tests.update_golden {source.stem}`"
    )
    assert golden_corpus.render(source) == expected.read_text(encoding="utf-8")


@pytest.mark.parametrize("source", SOURCES, ids=lambda p: p.stem)
def test_golden_output_compiles(source):
    assert_compiles(golden_corpus.render(source))


def test_every_expected_file_has_a_source():
    expected = {golden_corpus.expected_path(source) for source in SOURCES}
    assert set(golden_corpus.GOLDEN_DIR.glob("*.typ")) == expected


def test_update_writes_the_output_and_reports_the_diff(tmp_path):
    source = tmp_path / "a.tex"
    source.write_text(r"\section*{New}", encoding="utf-8")
    expected = tmp_path / "a.typ"
    expected.write_text("= Old\n", encoding="utf-8")

    diff = update_golden.update(source)

    assert expected.read_text(encoding="utf-8") == "= New\n"
    assert "-= Old" in diff
    assert "+= New" in diff
    assert update_golden.update(source) == ""
