"""The Milestone 3 header carries Milestone 2's logo and the site's research question (A.381).

Both are copies, so each is held to its one source: the logo to Milestone 2's header, and the
title, question and summary to the project.json the site's Overview renders.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
LOGO = re.compile(r'<img src="data:image/png;base64,[^"]+"[^>]*>')
COUNT = re.escape("{models}")


def _head() -> str:
    """The Milestone 3 notebook's first cell, as its compose spec states it."""
    text = (ROOT / "notebooks" / "milestone3.compose.toml").read_text(encoding="utf-8")
    spec: dict[str, Any] = tomllib.loads(text)
    head = [part for part in spec["parts"] if part["prefix"] == "head"]
    assert len(head) == 1, [part["prefix"] for part in spec["parts"]]
    return str(head[0]["cells"][0]["source"])


def test_the_header_carries_milestone_2s_logo() -> None:
    ms2 = json.loads((ROOT / "notebooks" / "milestone2.ipynb").read_text(encoding="utf-8"))
    theirs = LOGO.findall("".join(ms2["cells"][0]["source"]))
    ours = LOGO.findall(_head())
    assert ours and ours == theirs, "the Milestone 3 logo is not Milestone 2's"


def test_the_header_states_the_sites_research_question() -> None:
    source = ROOT / "site" / "src" / "data" / "project.json"
    project = json.loads(source.read_text(encoding="utf-8"))
    holders = [
        value
        for value in project.values()
        if isinstance(value, dict) and "question" in value and "summary" in value
    ]
    assert len(holders) == 1, "project.json states the question in one place"
    head = _head()
    assert str(project["title"]) in head, project["title"]
    assert str(holders[0]["question"]) in head, holders[0]["question"]
    summary = re.escape(str(holders[0]["summary"])).replace(COUNT, r"\d+")
    assert re.search(summary, head), holders[0]["summary"]
