# scripts/notebook_compose.py
"""notebook:compose -- one notebook joined from notebooks and inline cells, as data (A.373).

A compose spec names its output and lists parts in order. A part is a notebook of this
repository, taken whole except the markdown cells holding a text the part names to drop, its
headings optionally moved down a number of levels; or cells written in the spec itself. Every
cell comes out without outputs or execution counts, and its id is its part's prefix and its
position, so the same spec always composes the same text and no two cells share an id, as
nbformat 4.5 requires. A drop that matches no cell, two parts with one prefix, and a part that
both names a notebook and holds cells are each refused by name. The notebook is not written
into the tree: it is emitted as a source-apply/v1 spec that creates it, so the write is judged
like every other.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import nbformat

ROOT = Path(__file__).resolve().parent.parent
PREFIX = re.compile(r"[a-z][a-z0-9]{0,15}")
HEADING = re.compile(r"(#{1,6}) ")
KINDS = ("markdown", "code")
# A TOML literal string cannot hold its own delimiter, three single quotes.
LITERAL = "'" * 3
FENCE = "`" * 3
METADATA = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}


@dataclass(frozen=True)
class Part:
    """One part of a composed notebook, in the order its spec lists it."""

    prefix: str
    notebook: str | None
    drop: tuple[str, ...]
    demote: int
    cells: tuple[tuple[str, str], ...]


def _cell(prefix: str, cell: object) -> tuple[str, str]:
    if not isinstance(cell, dict):
        raise ValueError(f"part {prefix}: each cell is a table")
    kind, source = cell.get("kind"), cell.get("source")
    if kind not in KINDS or not isinstance(source, str):
        raise ValueError(f"part {prefix}: a cell has a kind, markdown or code, and a source")
    return str(kind), source


def _part(entry: object) -> Part:
    if not isinstance(entry, dict):
        raise ValueError("each part is a table")
    prefix = entry.get("prefix")
    if not isinstance(prefix, str) or not PREFIX.fullmatch(prefix):
        raise ValueError(f"a part's prefix is lowercase letters and digits, not {prefix!r}")
    notebook = entry.get("notebook")
    cells = entry.get("cells", [])
    drop = entry.get("drop_containing", [])
    demote = entry.get("demote_headings", 0)
    if not isinstance(cells, list) or not isinstance(drop, list):
        raise ValueError(f"part {prefix}: cells and drop_containing are lists")
    if (notebook is None) == (not cells):
        raise ValueError(f"part {prefix} names a notebook or holds cells, not both or neither")
    if notebook is not None and not isinstance(notebook, str):
        raise ValueError(f"part {prefix}: a notebook is named by its path")
    if not isinstance(demote, int) or not 0 <= demote <= 5:
        raise ValueError(f"part {prefix}: demote_headings is a whole number from 0 to 5")
    if (drop or demote) and notebook is None:
        raise ValueError(f"part {prefix}: only a notebook part drops cells or moves headings")
    return Part(
        prefix,
        notebook,
        tuple(str(text) for text in drop),
        demote,
        tuple(_cell(prefix, cell) for cell in cells),
    )


def parts(spec: dict[str, Any]) -> list[Part]:
    """The spec's parts, each checked; no two share a prefix, so no two cells share an id."""
    raw = spec.get("parts")
    if not isinstance(raw, list) or not raw:
        raise ValueError("a compose spec lists at least one part")
    found = [_part(entry) for entry in raw]
    prefixes = [part.prefix for part in found]
    if len(set(prefixes)) != len(prefixes):
        raise ValueError("two parts share a prefix, so two cells would share an id")
    return found


def demoted(text: str, levels: int) -> str:
    """Markdown with each heading outside a code fence moved down, never past level six."""
    out: list[str] = []
    fenced = False
    for line in text.split("\n"):
        fence = line.startswith(FENCE)
        fenced = fenced != fence
        match = HEADING.match(line)
        if match and not fenced and not fence:
            depth = min(6, len(match.group(1)) + levels)
            out.append("#" * depth + line[len(match.group(1)) :])
        else:
            out.append(line)
    return "\n".join(out)


def _taken(path: Path, drop: tuple[str, ...], demote: int) -> list[tuple[str, str]]:
    """A notebook's cells less each markdown cell holding a text to drop; each text must match."""
    if not path.is_file():
        raise ValueError(f"{path.name} does not exist")
    source = nbformat.read(path, as_version=4)
    kept: list[tuple[str, str]] = []
    used: set[str] = set()
    for cell in source.cells:
        kind, text = str(cell.cell_type), str(cell.source)
        if kind not in KINDS:
            raise ValueError(f"{path.name} holds a {kind} cell, which is never composed")
        hits = {wanted for wanted in drop if wanted in text}
        if hits and kind == "markdown":
            used |= hits
            continue
        kept.append((kind, demoted(text, demote) if kind == "markdown" else text))
    missing = [wanted for wanted in drop if wanted not in used]
    if missing:
        named = ", ".join(repr(wanted) for wanted in missing)
        raise ValueError(f"{path.name} has no markdown cell holding {named}")
    return kept


def formatted(text: str, root: Path, name: str) -> str:
    """The notebook as fmt leaves it: ruff's fixes, then ruff's format, under root's settings.

    A generator emits what the formatter would write, so formatting the tree never changes a
    composed notebook, and the proof that the notebook is its spec's output holds after fmt.
    """
    for command in (("check", "--fix-only", "--exit-zero"), ("format",)):
        done = subprocess.run(
            [sys.executable, "-m", "ruff", *command, "--stdin-filename", name, "-"],
            input=text,
            capture_output=True,
            text=True,
            cwd=root,
            check=False,
        )
        if done.returncode != 0:
            raise ValueError(f"ruff {command[0]} refused the notebook: {done.stderr.strip()}")
        text = done.stdout
    return text


def compose(spec: dict[str, Any], root: Path = ROOT) -> str:
    """The notebook the spec composes, as the JSON text nbformat writes, ending in a newline."""
    cells: list[dict[str, Any]] = []
    for part in parts(spec):
        taken: Sequence[tuple[str, str]] = part.cells
        if part.notebook is not None:
            taken = _taken(root / part.notebook, part.drop, part.demote)
        for number, (kind, source) in enumerate(taken, start=1):
            cell: dict[str, Any] = {
                "cell_type": kind,
                "id": f"{part.prefix}-{number:03d}",
                "metadata": {},
                "source": source.strip("\n").splitlines(keepends=True),
            }
            if kind == "code":
                cell |= {"execution_count": None, "outputs": []}
            cells.append(cell)
    notebook = {"cells": cells, "metadata": METADATA, "nbformat": 4, "nbformat_minor": 5}
    text = json.dumps(notebook, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    output = spec.get("output")
    text = formatted(text, root, output if isinstance(output, str) else "composed.ipynb")
    nbformat.validate(nbformat.reads(text, as_version=4))
    return text


def emit(spec_path: Path, out: Path, root: Path = ROOT) -> Path:
    """Write the source-apply/v1 spec that creates the notebook at the compose spec's output."""
    spec = tomllib.loads(spec_path.read_text(encoding="utf-8"))
    output = spec.get("output")
    if not isinstance(output, str) or not output.endswith(".ipynb"):
        raise ValueError("a compose spec names its output, a .ipynb path")
    text = compose(spec, root)
    if LITERAL in text:
        raise ValueError("the notebook holds three single quotes, which a TOML literal cannot")
    out.parent.mkdir(parents=True, exist_ok=True)
    target = root / output
    if target.exists():
        # RE-COMPOSED, NOT RE-CREATED: the notebook on disk is the anchor of one whole-file
        # replace, so source:apply's refusal to create over an existing path still holds.
        old = target.read_text(encoding="utf-8")
        if LITERAL in old:
            raise ValueError(f"{output} holds three single quotes, which a TOML literal cannot")
        head = (
            f'contract = "source-apply/v1"\n\n[[operations]]\nop = "replace"\npath = "{output}"\n'
        )
        body = f"anchor = {LITERAL}\n{old}{LITERAL}\nreplacement = {LITERAL}\n{text}{LITERAL}\n"
        out.write_text(head + body, encoding="utf-8")
        return out
    head = f'contract = "source-apply/v1"\n\n[[operations]]\nop = "create"\npath = "{output}"\n'
    out.write_text(f"{head}content = {LITERAL}\n{text}{LITERAL}\n", encoding="utf-8")
    return out


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        raise SystemExit("usage: mise run run notebook:compose <spec> <out>")
    try:
        written = emit(Path(args[0]), Path(args[1]))
    except ValueError as error:
        raise SystemExit(f"notebook:compose: {error}") from error
    print(f"notebook:compose: the source-apply spec that creates the notebook is {written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
