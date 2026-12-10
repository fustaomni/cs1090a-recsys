"""The Milestone 4 notebook ends with the course's Wrap-up, and its print shows whole lines (A.400).

The PDF is printed from the notebook's HTML, where code and output sit in <pre> blocks that do
not wrap by default, so a long line was cut at the page edge. The Wrap-up carries a style that
wraps them (white-space: pre-wrap, overflow-wrap: anywhere): the line breaks on the page only,
and the code itself is unchanged.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "notebooks" / "cs1090a_ms4_main_group34.compose.toml"


def _cells() -> list[dict[str, Any]]:
    spec: dict[str, Any] = tomllib.loads(SPEC.read_text(encoding="utf-8"))
    cells = [cell for part in spec["parts"] for cell in part.get("cells", [])]
    assert cells, "the compose spec has no cells"
    return cells


def test_the_notebook_ends_with_the_wrap_up() -> None:
    heading, hours, response = _cells()[-3:]
    assert heading["kind"] == "markdown" and "## Wrap-up" in heading["source"], heading
    assert hours["kind"] == "code", hours
    assert hours["source"].strip() == "hours_spent_on_hw = 144", hours["source"]
    text = response["source"]
    for topic in ("How we used AI assistance", "How we checked", "Most challenging"):
        assert topic in text, f"the Wrap-up does not answer: {topic}"


def test_long_code_lines_wrap_in_print() -> None:
    styles = "".join(c["source"] for c in _cells() if c["kind"] == "markdown")
    assert "white-space: pre-wrap" in styles, "code lines are not wrapped in print"
    assert "overflow-wrap: anywhere" in styles, "a long unbroken token can still overflow"


def test_the_contents_list_the_wrap_up() -> None:
    text = "".join(c["source"] for c in _cells() if c["kind"] == "markdown")
    assert "4. [Wrap-up](#wrap-up)" in text, "the contents do not list the Wrap-up"
    assert '<a id="wrap-up"></a>' in text, "the Wrap-up has no anchor to link to"


def test_the_wrap_up_asks_about_the_project() -> None:
    heading = _cells()[-3]["source"]
    for phrase in ("spend on this project", "worked in a team", "aspect of the project"):
        assert phrase in heading, f"the Wrap-up does not say: {phrase}"
    assert "assignment" not in heading and "pair" not in heading, heading
