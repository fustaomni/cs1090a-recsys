"""The repository's README states the project for a grader, and only the project (A.403)."""

from __future__ import annotations

import re
from pathlib import Path

from nonvacuous import nonempty

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
PHRASES = (
    "Canvas project group 34",
    "Thanh Phong Le and Sandra Palomo",
    "notebooks/cs1090a_ms4_main_group34.ipynb",
    "ridge bias baseline",
    "mise run run ms4:execute",
)
OFF_TOPIC = ("artificial intelligence", "assistant", "generative", "language model", "copilot")


def test_the_readme_names_the_project_and_its_notebook() -> None:
    text = README.read_text(encoding="utf-8")
    for phrase in nonempty(PHRASES):
        assert phrase in text, f"the README does not say: {phrase}"


def test_the_readme_is_about_the_project_only() -> None:
    text = README.read_text(encoding="utf-8")
    assert not re.search(r"\bAI\b", text), "the README mentions AI"
    lowered = text.lower()
    for term in nonempty(OFF_TOPIC):
        assert term not in lowered, f"the README mentions {term}"
