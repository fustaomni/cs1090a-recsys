# scripts/ms3_execute.py
"""ms3:execute -- the Milestone 3 notebook, run in a fresh kernel on verified data (A.371).

The committed notebook carries no outputs. This runs it in batch in a fresh python3 kernel, the
way nbclient executes a notebook, on the MovieLens 1M folder data:fetch verified and published,
and saves the executed copy with its outputs beside the results file and the figures the notebook
writes, which ms3:slides turns into the presentation.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import nbformat
from jupyter_client.manager import KernelManager
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK = ROOT / "notebooks" / "milestone3.ipynb"
TABLES = ("ratings.dat", "users.dat", "movies.dat")
# EACH CELL HAS ITS OWN DEADLINE: the 25-pair penalty grid on 800,000 ratings takes minutes.
CELL_SECONDS = 1800
# A NUMBER IN THE PROSE IS NEVER TYPED (A.375). A markdown cell writes {{/json/pointer|format}},
# or two pointers joined by " over " or " plus ", and the run fills it from its own results.
# The format is a format() spec, or "date" for a Unix time; a list is entered by key=value.
PLACEHOLDER = re.compile(r"\{\{([^{}|]+?)(?: (over|plus) ([^{}|]+?))?(?:\|([^{}]*))?\}\}")
# A group the data does not hold reads as not measured, never invented. On MovieLens 1M every
# group exists, so ms3:execute runs strict and refuses any placeholder it cannot fill.
ABSENT = "(not measured)"


class _AbsentError(LookupError):
    """The results hold no value for a group the data did not contain."""


def _field(results: Any, pointer: str) -> Any:
    value = results
    for token in pointer.strip().split("/")[1:]:
        if isinstance(value, list):
            key, _, wanted = token.partition("=")
            chosen = [item for item in value if float(item[key]) == float(wanted)]
            if not chosen:
                raise _AbsentError(pointer)
            value = chosen[0]
        elif token in value:
            value = value[token]
        else:
            raise _AbsentError(pointer)
    if value is None:
        raise _AbsentError(pointer)
    return value


def _value(match: re.Match[str], results: Any) -> str:
    value = _field(results, match[1])
    if match[2] == "over":
        value = value / _field(results, match[3])
    elif match[2] == "plus":
        value = value + _field(results, match[3])
    spec = match[4] or ""
    if spec == "date":
        return datetime.fromtimestamp(int(value), UTC).date().isoformat()
    return format(value, spec)


def fill(notebook: Any, results: Any, *, strict: bool) -> list[str]:
    """Fill each markdown placeholder from results; return those it cannot fill.

    Strict, a placeholder naming no value is refused; lenient, one naming a group the data
    lacks reads as not measured. A malformed placeholder is refused either way.
    """
    wrong: list[str] = []

    def one(match: re.Match[str]) -> str:
        try:
            return _value(match, results)
        except _AbsentError:
            if not strict:
                return ABSENT
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            wrong.append(match[0])
            return match[0]
        wrong.append(match[0])
        return match[0]

    for cell in notebook.cells:
        if cell.cell_type == "markdown":
            cell.source = PLACEHOLDER.sub(one, cell.source)
    return wrong


def execute(notebook: Path, data: Path, out: Path, *, strict: bool = True) -> Path:
    """Run the notebook on data in a fresh kernel; save its executed copy and results into out."""
    missing = [name for name in TABLES if not (data / name).is_file()]
    if missing:
        raise SystemExit(f"ms3:execute: {data} lacks {', '.join(missing)}; run data:fetch first")
    out.mkdir(parents=True, exist_ok=True)
    env = {
        **os.environ,
        "MS3_DATA": str(data.resolve()),
        "MS3_RESULTS": str((out / "results.json").resolve()),
        # THE EDA OPENS WITH THE MILESTONE 2 NOTEBOOK (A.373): it reads the same verified data
        # and writes its own results file beside this one, so neither overwrites the other's.
        "MS2_DATA": str(data.resolve()),
        "MS2_RESULTS": str((out / "ms2-results.json").resolve()),
    }
    source = nbformat.read(notebook, as_version=4)
    where = {"metadata": {"path": str(notebook.parent)}}
    # IPC, NEVER UNENCRYPTED TCP (A.334): the sockets live in a private temporary directory,
    # guarded by the filesystem's permissions, as jupyter_client documents for IPC transport.
    with tempfile.TemporaryDirectory() as sockets:
        manager = KernelManager(
            kernel_name="python3",
            transport="ipc",
            ip=str(Path(sockets) / "kernel"),
        )
        client = NotebookClient(source, km=manager, timeout=CELL_SECONDS, resources=where)
        # NBCLIENT KEEPS ALIVE A KERNEL IT WAS GIVEN (A.335): this one is shut down however the
        # run ends, so no kernel outlives ms3:execute.
        try:
            client.execute(env=env)
        finally:
            if manager.has_kernel:
                manager.shutdown_kernel()
    results = json.loads((out / "results.json").read_text(encoding="utf-8"))
    wrong = fill(source, results, strict=strict)
    if wrong:
        raise SystemExit(f"ms3:execute: placeholders that name no results field: {wrong}")
    executed = out / notebook.name
    nbformat.write(source, executed)
    return executed


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        raise SystemExit("usage: mise run run ms3:execute <ml-1m folder> <out folder>")
    executed = execute(NOTEBOOK, Path(args[0]), Path(args[1]))
    print(f"ms3:execute: the notebook ran in a fresh kernel and was saved to {executed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
