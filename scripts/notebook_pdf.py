"""notebook:pdf -- an executed notebook printed to PDF, refused unless it ran top to bottom (A.380).

The PDF is a print of what the notebook recorded, so it is made only from a notebook whose code
cells all ran in one kernel, in order, from the first: execution counts 1, 2, 3 and so on with no
gap. nbconvert's WebPDF exporter renders it in headless Chromium, without LaTeX.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import nbformat

USAGE = "usage: notebook:pdf <notebook.ipynb> <out.pdf>"


def unexecuted(notebook: nbformat.NotebookNode) -> list[str]:
    """Each way the notebook falls short of one top-to-bottom run; empty when it ran so."""
    counts = [cell.get("execution_count") for cell in notebook.cells if cell.cell_type == "code"]
    if not counts:
        return ["the notebook has no code cells"]
    return [
        f"code cell {place} ran as {count!r}, not {place}"
        for place, count in enumerate(counts, start=1)
        if count != place
    ]


def print_pdf(notebook: nbformat.NotebookNode, name: str, out: Path) -> int:
    """Print a notebook to out as it stands, judged by its caller, never by this function."""
    from nbconvert.exporters import WebPDFExporter

    exporter = WebPDFExporter(allow_chromium_download=True)
    body, _ = exporter.from_notebook_node(notebook, resources={"metadata": {"name": name}})
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(body)
    print(f"{out}: {len(body)} bytes, printed from {name}")
    return 0


def export(source: Path, out: Path) -> int:
    """Write the PDF of an executed notebook to out, or refuse before anything is written."""
    notebook = nbformat.read(source, as_version=4)
    problems = unexecuted(notebook)
    if problems:
        raise SystemExit(f"{source} did not run top to bottom: {problems[0]}")
    return print_pdf(notebook, source.stem, out)


def main(argv: Sequence[str] | None = None) -> int:
    """notebook:pdf <notebook> <out>."""
    args = list(sys.argv[1:] if argv is None else argv)
    match args:
        case [source, out]:
            return export(Path(source), Path(out))
        case _:
            raise SystemExit(USAGE)


if __name__ == "__main__":
    sys.exit(main())
