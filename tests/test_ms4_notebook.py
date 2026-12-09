# tests/test_ms4_notebook.py
"""The Milestone 4 main notebook: group 34 first, Milestone 3 whole, relative paths, and a run
top to bottom in a fresh kernel (A.387)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import nbformat
import pytest
from ms2_fixture import MOVIES, RATINGS, USERS

import ms4_execute
from nonvacuous import nonempty

MS3 = ms4_execute.ROOT / "notebooks" / "milestone3.ipynb"
# A path literal that starts at a filesystem root, a home or a drive is not relative.
ABSOLUTE = re.compile(r"""["'](?:/(?:Users|home|tmp|var|private|mnt)/|~/|[A-Za-z]:[\\/])""")


def _cells(path: Path) -> list[Any]:
    return list(nbformat.read(path, as_version=4).cells)


def _data(directory: Path) -> Path:
    folder = directory / "ml-1m"
    folder.mkdir()
    for name, rows in (("ratings.dat", RATINGS), ("users.dat", USERS), ("movies.dat", MOVIES)):
        (folder / name).write_bytes(("\n".join(rows) + "\n").encode("latin-1"))
    return folder


def test_the_notebook_opens_with_group_34_and_its_members() -> None:
    first = _cells(ms4_execute.NOTEBOOK)[0]
    assert first.cell_type == "markdown"
    assert "Canvas project group 34" in first.source
    assert "Thanh Phong Le" in first.source and "Sandra Palomo" in first.source
    assert "Table of contents" in first.source


def test_milestone_3_is_appended_whole_and_unchanged() -> None:
    whole = [(cell.cell_type, cell.source) for cell in nonempty(_cells(MS3))]
    composed = [(cell.cell_type, cell.source) for cell in _cells(ms4_execute.NOTEBOOK)]
    starts = [i for i, cell in enumerate(composed) if cell == whole[0]]
    assert any(composed[i : i + len(whole)] == whole for i in nonempty(starts)), "MS3 not whole"


def test_every_path_the_notebook_reads_is_relative() -> None:
    code = [cell.source for cell in _cells(ms4_execute.NOTEBOOK) if cell.cell_type == "code"]
    found = [line for source in nonempty(code) for line in source.splitlines()]
    assert not [line for line in found if ABSOLUTE.search(line)]


def test_the_notebook_runs_top_to_bottom_in_a_fresh_kernel(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    directory = tmp_path_factory.mktemp("ms4")
    out = directory / "run"
    executed = ms4_execute.execute(_data(directory), out, strict=False)
    cells = [cell for cell in _cells(executed) if cell.cell_type == "code"]
    counts = [cell.execution_count for cell in nonempty(cells)]
    assert counts == list(range(1, len(counts) + 1)), counts
    errors = [o for cell in cells for o in cell.get("outputs", []) if o.output_type == "error"]
    assert not errors, errors
