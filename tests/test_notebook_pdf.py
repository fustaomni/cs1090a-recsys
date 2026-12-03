"""notebook:pdf prints only a notebook that ran top to bottom in one kernel (A.380)."""

from __future__ import annotations

import nbformat
import pytest

import notebook_pdf


def _notebook(*counts: int | None) -> nbformat.NotebookNode:
    """A notebook of one markdown cell and a code cell per execution count."""
    notebook: nbformat.NotebookNode = nbformat.v4.new_notebook()
    code = [nbformat.v4.new_code_cell("x = 1", execution_count=count) for count in counts]
    notebook.cells = [nbformat.v4.new_markdown_cell("# Title"), *code]
    return notebook


def test_a_notebook_run_top_to_bottom_is_accepted() -> None:
    assert notebook_pdf.unexecuted(_notebook(1, 2, 3)) == []


@pytest.mark.parametrize("counts", [(None, None), (1, 3), (2, 1), (1, None), ()])
def test_a_notebook_not_run_top_to_bottom_is_refused(counts: tuple[int | None, ...]) -> None:
    assert notebook_pdf.unexecuted(_notebook(*counts)) != [], counts
