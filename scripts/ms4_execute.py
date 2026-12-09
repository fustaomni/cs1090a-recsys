# scripts/ms4_execute.py
"""ms4:execute -- the Milestone 4 main notebook, run in a fresh kernel on verified data (A.387).

The notebook appends the Milestone 3 notebook whole, so it is run exactly as ms3:execute runs
Milestone 3: in batch, in a fresh python3 kernel over IPC, on the MovieLens 1M folder data:fetch
verified, its markdown placeholders filled from the run's own results.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import ms3_execute

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK = ROOT / "notebooks" / "cs1090a_ms4_main_group34.ipynb"


def execute(data: Path, out: Path, *, strict: bool = True) -> Path:
    """Run the Milestone 4 notebook on data; save its executed copy and results into out."""
    return ms3_execute.execute(NOTEBOOK, data, out, strict=strict)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        raise SystemExit("usage: mise run run ms4:execute <ml-1m folder> <out folder>")
    executed = execute(Path(args[0]), Path(args[1]))
    print(f"ms4:execute: the notebook ran in a fresh kernel and was saved to {executed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
