"""A re-composed notebook replaces the one on disk whole; a new one is created (A.387)."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import notebook_compose

SPEC = """output = "nb.ipynb"

[[parts]]
prefix = "only"

[[parts.cells]]
kind = "markdown"
source = "# A heading"
"""


def _operation(spec: Path, out: Path, root: Path) -> dict[str, Any]:
    written = notebook_compose.emit(spec, out, root)
    operations: list[dict[str, Any]] = tomllib.loads(written.read_text(encoding="utf-8"))[
        "operations"
    ]
    assert len(operations) == 1, operations
    return operations[0]


def test_an_existing_notebook_is_replaced_whole_and_a_new_one_created(tmp_path: Path) -> None:
    spec = tmp_path / "nb.compose.toml"
    spec.write_text(SPEC, encoding="utf-8")
    first = _operation(spec, tmp_path / "first.toml", tmp_path)
    assert first["op"] == "create", first
    composed = first["content"]
    stale = composed.replace("A heading", "An old heading")
    assert stale != composed, "the stale notebook does not differ from the composed one"
    (tmp_path / "nb.ipynb").write_text(stale, encoding="utf-8")
    second = _operation(spec, tmp_path / "second.toml", tmp_path)
    assert second["op"] == "replace", second
    assert second["anchor"] == stale, "the anchor is not the notebook on disk"
    assert second["replacement"] == composed, "the replacement is not the composed notebook"
