# tests/test_notebook_compose.py
"""notebook:compose joins notebooks and inline cells in order, as data (A.373)."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

import nbformat
import pytest

import notebook_compose
from nonvacuous import nonempty

TITLE = {"kind": "markdown", "source": "# New title"}


def _source(directory: Path) -> None:
    """A 4.4 notebook without cell ids: a title, a code cell with an output, and a note."""
    cells = [
        {"cell_type": "markdown", "metadata": {}, "source": "# Old title\nTable of contents"},
        {
            "cell_type": "code",
            "execution_count": 3,
            "metadata": {},
            "outputs": [{"name": "stdout", "output_type": "stream", "text": "2\n"}],
            "source": "print(1 + 1)",
        },
        {"cell_type": "markdown", "metadata": {}, "source": "## A section\nA note"},
    ]
    document = {"cells": cells, "metadata": {}, "nbformat": 4, "nbformat_minor": 4}
    (directory / "source.ipynb").write_text(json.dumps(document), encoding="utf-8")


def _spec(*parts: dict[str, Any]) -> dict[str, Any]:
    return {"output": "notebooks/out.ipynb", "parts": list(parts)}


def test_parts_are_joined_in_order_with_their_own_ids_and_no_outputs(tmp_path: Path) -> None:
    _source(tmp_path)
    spec = _spec(
        {"prefix": "head", "cells": [TITLE]},
        {"prefix": "old", "notebook": "source.ipynb", "drop_containing": ["Table of contents"]},
        {"prefix": "tail", "cells": [{"kind": "code", "source": "x = 1"}]},
    )
    notebook = nbformat.reads(notebook_compose.compose(spec, tmp_path), as_version=4)
    sources = [cell.source for cell in notebook.cells]
    assert [cell.id for cell in notebook.cells] == ["head-001", "old-001", "old-002", "tail-001"]
    assert sources == ["# New title", "print(1 + 1)", "## A section\nA note", "x = 1"]
    code = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert all(cell.outputs == [] and cell.execution_count is None for cell in nonempty(code))
    assert notebook.nbformat_minor == 5


def test_a_notebook_part_moves_its_headings_down_outside_code_fences(tmp_path: Path) -> None:
    _source(tmp_path)
    part = {"prefix": "old", "notebook": "source.ipynb", "demote_headings": 2}
    notebook = nbformat.reads(notebook_compose.compose(_spec(part), tmp_path), as_version=4)
    assert notebook.cells[0].source == "### Old title\nTable of contents"
    assert notebook.cells[2].source == "#### A section\nA note"
    fence = "`" * 3
    text = f"# Top\n{fence}\n# a comment\n{fence}\n###### Deepest"
    expected = f"## Top\n{fence}\n# a comment\n{fence}\n###### Deepest"
    assert notebook_compose.demoted(text, 1) == expected


def test_the_same_spec_composes_the_same_text(tmp_path: Path) -> None:
    _source(tmp_path)
    head = {"prefix": "head", "cells": [TITLE]}
    spec = _spec(head, {"prefix": "old", "notebook": "source.ipynb"})
    assert notebook_compose.compose(spec, tmp_path) == notebook_compose.compose(spec, tmp_path)


def test_a_drop_that_matches_no_markdown_cell_is_refused(tmp_path: Path) -> None:
    _source(tmp_path)
    spec = _spec({"prefix": "old", "notebook": "source.ipynb", "drop_containing": ["print"]})
    with pytest.raises(ValueError, match="no markdown cell holding 'print'"):
        notebook_compose.compose(spec, tmp_path)


def test_two_parts_with_one_prefix_are_refused() -> None:
    spec = _spec({"prefix": "a", "cells": [TITLE]}, {"prefix": "a", "cells": [TITLE]})
    with pytest.raises(ValueError, match="share a prefix"):
        notebook_compose.compose(spec)


def test_a_part_with_both_a_notebook_and_cells_or_neither_is_refused(tmp_path: Path) -> None:
    both = {"prefix": "a", "notebook": "source.ipynb", "cells": [TITLE]}
    with pytest.raises(ValueError, match="not both or neither"):
        notebook_compose.compose(_spec(both), tmp_path)
    with pytest.raises(ValueError, match="not both or neither"):
        notebook_compose.compose(_spec({"prefix": "a"}), tmp_path)


def test_only_a_notebook_part_moves_headings(tmp_path: Path) -> None:
    inline = {"prefix": "a", "cells": [TITLE], "demote_headings": 1}
    with pytest.raises(ValueError, match="only a notebook part"):
        notebook_compose.compose(_spec(inline), tmp_path)


def test_the_notebook_is_emitted_as_a_spec_that_creates_it(tmp_path: Path) -> None:
    _source(tmp_path)
    spec = tmp_path / "compose.toml"
    text = 'output = "notebooks/out.ipynb"\n\n[[parts]]\n'
    text += 'prefix = "old"\nnotebook = "source.ipynb"\n'
    spec.write_text(text, encoding="utf-8")
    written = notebook_compose.emit(spec, tmp_path / "out" / "create.toml", tmp_path)
    operation = tomllib.loads(written.read_text(encoding="utf-8"))["operations"][0]
    assert (operation["op"], operation["path"]) == ("create", "notebooks/out.ipynb")
    assert operation["content"] == notebook_compose.compose(tomllib.loads(text), tmp_path)
