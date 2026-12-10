"""The notebooks name only the group's current members (A.399).

A member who withdrew from the course is not named in any notebook or the spec it is composed
from, so a recompose cannot bring the name back.
"""

from __future__ import annotations

from pathlib import Path

from nonvacuous import nonempty

ROOT = Path(__file__).resolve().parent.parent
WITHDRAWN = "Myra Puruganan"
NOTEBOOKS = (
    "notebooks/milestone2.ipynb",
    "notebooks/milestone3.compose.toml",
    "notebooks/milestone3.ipynb",
    "notebooks/cs1090a_ms4_main_group34.compose.toml",
    "notebooks/cs1090a_ms4_main_group34.ipynb",
)


def test_no_notebook_names_a_member_who_withdrew() -> None:
    for name in nonempty(NOTEBOOKS):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert WITHDRAWN not in text, f"{name} names a member who withdrew"
