"""Milestone 3 is appended after the Milestone 2 notebook, which it holds whole (A.383)."""

import itertools
import json
import re
from pathlib import Path

from nonvacuous import nonempty

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
ORDER = ("head", "part1", "ms2", "part2", "question", "eda", "ms3")
OPENING = (
    "<img ",
    "# CS1090A Introduction to Data Science",
    "## Original research question",
    "## Table of contents",
)
LINK = re.compile(r"\]\(#([A-Za-z0-9_-]+)\)")


def _cells(name: str) -> list[dict[str, object]]:
    document = json.loads((NOTEBOOKS / name).read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    cells = document["cells"]
    assert isinstance(cells, list)
    return [cell for cell in cells if isinstance(cell, dict)]


def _text(cell: dict[str, object]) -> str:
    source = cell["source"]
    if isinstance(source, str):
        return source
    assert isinstance(source, list)
    return "".join(str(line) for line in source)


def _prefix(cell: dict[str, object]) -> str:
    return str(cell["id"]).rsplit("-", 1)[0]


def test_milestone_2_is_composed_whole_and_unchanged() -> None:
    composed = [cell for cell in _cells("milestone3.ipynb") if _prefix(cell) == "ms2"]
    original = _cells("milestone2.ipynb")
    assert len(composed) == len(original)
    for mine, theirs in nonempty(list(zip(composed, original, strict=True))):
        assert mine["cell_type"] == theirs["cell_type"]
        assert _text(mine) == _text(theirs).strip("\n")


def test_the_notebook_opens_with_its_header_then_milestone_2_then_milestone_3() -> None:
    cells = _cells("milestone3.ipynb")
    runs = tuple(prefix for prefix, _ in itertools.groupby(_prefix(cell) for cell in cells))
    assert runs == ORDER
    head = _text(cells[0])
    marks = [head.index(mark) for mark in OPENING]
    assert marks == sorted(marks)


def test_every_contents_link_names_exactly_one_anchor() -> None:
    cells = _cells("milestone3.ipynb")
    kinds = [cell for cell in cells if cell["cell_type"] == "markdown"]
    markdown = "\n".join(_text(cell) for cell in kinds)
    for target in nonempty(LINK.findall(_text(cells[0]))):
        assert markdown.count(f'<a id="{target}"></a>') == 1, target
