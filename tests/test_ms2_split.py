# tests/test_ms2_split.py
"""Milestone 2's split is three global temporal windows, each reported as data (A.350).

Training is every rating before the validation quantile, validation runs from it to the test
cut, and test starts at the delivered 0.8 cut, so the test window shown to the TF is unchanged.
Each window reports its ratings, users, movies and time span; validation and test report their
cold-start counts against everything before them; and the leakage verdict fails when a training
or validation rating reaches past its window. Ten ratings, one per second, each its own movie.
"""

from __future__ import annotations

import importlib
import importlib.util
import re
import tomllib
from pathlib import Path
from types import ModuleType
from typing import Any

VALIDATION = 0.7
TEST = 0.8
ROOT = Path(__file__).resolve().parents[1]
# A literal fraction handed to a cut function is a second owner of the split (A.374).
LITERAL = re.compile(r"\b(?:time_cutoff|split_three)\([^)]*\d*\.\d")


def _subject() -> ModuleType:
    found = importlib.util.find_spec("wrangling")
    assert found is not None, "scripts/wrangling.py does not exist"
    return importlib.import_module("wrangling")


def _ratings(wrangling: ModuleType) -> tuple[Any, ...]:
    """Ten ratings at seconds 0 to 9, users 1 to 3 in turn, each a movie of its own."""
    return tuple(wrangling.Rating(t % 3 + 1, 100 + t, 4, t) for t in range(10))


def test_the_windows_are_cut_at_the_declared_quantiles() -> None:
    wrangling = _subject()
    assert hasattr(wrangling, "split_three"), "wrangling has no three-way split yet"
    ratings = _ratings(wrangling)
    split = wrangling.split_three(ratings, VALIDATION, TEST)
    assert (split.validation_cutoff, split.test_cutoff) == (7, 8), split
    assert [r.timestamp for r in split.train] == list(range(7)), split.train
    assert [r.timestamp for r in split.validation] == [7], split.validation
    delivered = wrangling.split_at(ratings, wrangling.time_cutoff(ratings, TEST))
    assert split.test == delivered.test, (split.test, delivered.test)


def test_each_window_reports_its_rows_users_movies_and_span() -> None:
    wrangling = _subject()
    assert hasattr(wrangling, "split_audit"), "wrangling has no split audit yet"
    split = wrangling.split_three(_ratings(wrangling), VALIDATION, TEST)
    audit = wrangling.split_audit(split)
    train = {"ratings": 7, "users": 3, "movies": 7, "first": 0, "last": 6}
    later = {"user-unseen": 0}
    assert audit["windows"] == {
        "train": train,
        "validation": {
            **{"ratings": 1, "users": 1, "movies": 1, "first": 7, "last": 7},
            **later,
            "movie-unseen": 1,
        },
        "test": {
            **{"ratings": 2, "users": 2, "movies": 2, "first": 8, "last": 9},
            **later,
            "movie-unseen": 2,
        },
    }, audit


def test_no_training_or_validation_rating_reaches_past_its_window() -> None:
    wrangling = _subject()
    assert hasattr(wrangling, "split_audit"), "wrangling has no split audit yet"
    ratings = _ratings(wrangling)
    split = wrangling.split_three(ratings, VALIDATION, TEST)
    assert wrangling.split_audit(split)["leakage"] == "pass"
    late = wrangling.ThreeWaySplit(
        validation_cutoff=7,
        test_cutoff=8,
        train=(*split.train, ratings[9]),
        validation=split.validation,
        test=split.test,
    )
    assert wrangling.split_audit(late)["leakage"] == "fail"


def _protocol_split() -> Any:
    protocol = importlib.import_module("evaluation_protocol")
    return protocol.load(protocol.PROTOCOL).split


def test_the_evaluation_protocol_declares_milestone_2s_cuts() -> None:
    """A.374: the protocol owns the split, and it is the one Milestone 2 delivered."""
    split = _protocol_split()
    assert (split.validation_quantile, split.test_quantile) == (VALIDATION, TEST), split
    notebook = (ROOT / "notebooks" / "milestone2.ipynb").read_text(encoding="utf-8")
    for name, value in (("VALIDATION_FRACTION", VALIDATION), ("TRAINING_FRACTION", TEST)):
        assert re.search(rf"{name} = {re.escape(str(value))}\b", notebook), name


def test_the_project_split_is_the_protocols_three_windows() -> None:
    """A.374: every stage after Milestone 2 takes its windows from project_split."""
    wrangling = _subject()
    protocol = importlib.import_module("evaluation_protocol")
    ratings = _ratings(wrangling)
    assert protocol.project_split(ratings) == wrangling.split_three(ratings, VALIDATION, TEST)


def test_every_model_run_declares_the_protocols_split() -> None:
    """A.374: a model-run declaration cuts where the protocol does."""
    split = _protocol_split()
    runs = sorted((ROOT / "contracts" / "model-runs").glob("*.toml"))
    assert runs, "no model-run declaration"
    declared = (split.validation_quantile, split.test_quantile)
    found = {path.name: tomllib.loads(path.read_text(encoding="utf-8"))["cutoffs"] for path in runs}
    wrong = [name for name, cut in found.items() if (cut["validation"], cut["test"]) != declared]
    assert wrong == [], found


def test_no_script_or_milestone_3_cell_states_a_split_fraction() -> None:
    """A.374: no script and no Milestone 3 cell hands a cut function a fraction of its own."""
    paths = sorted((ROOT / "scripts").glob("*.py"))
    paths.append(ROOT / "notebooks" / "milestone3.compose.toml")
    assert len(paths) > 1, paths
    found = [
        f"{path.name}:{number}"
        for path in paths
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if LITERAL.search(line)
    ]
    assert found == [], found
