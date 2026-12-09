"""The statistical evaluation package produces comparison evidence, never a decision (A.303)."""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

import statistical_evaluation as se
from evaluation_contracts import EvaluationPolicy, IntervalMethod, Verdict
from wrangling import Rating

POLICY = EvaluationPolicy(
    test_statistic="mean per-user loss difference",
    interval_method=IntervalMethod.USER_BOOTSTRAP,
    significance_level=0.05,
    practical_threshold=0.01,
    disagreement=Verdict.INCONCLUSIVE,
)


def _rating(user: int, movie: int) -> Rating:
    return Rating(user_id=user, movie_id=movie, rating=1 + movie % 5, timestamp=movie)


def test_the_paired_interval_resamples_users_not_ratings() -> None:
    """One user means one cluster: every draw is that user, so the interval has no width.

    Resampling ratings instead would draw different ratings each time and widen it.
    """
    window = tuple(_rating(1, movie) for movie in range(1, 41))
    table = se.user_losses(lambda r: float(r.rating), lambda _r: 3.0, window)
    assert table.shape == (1, 3)
    estimate, low, high = se.paired_interval(table, 0.95, draws=200, seed=0)
    assert estimate > 0
    assert low == pytest.approx(estimate)
    assert high == pytest.approx(estimate)


def test_exploratory_comparisons_are_holm_adjusted() -> None:
    adjusted = se.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adjusted == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_a_p_value_outside_zero_to_one_is_refused() -> None:
    with pytest.raises(ValueError, match="lies in"):
        se.holm({"a": 1.5})


def test_the_test_window_is_evaluated_once(tmp_path: pathlib.Path) -> None:
    receipt = tmp_path / "test-window-read.json"
    window = (_rating(1, 1),)
    assert se.read_test_window(receipt, window) == window
    with pytest.raises(se.TestWindowReadError):
        se.read_test_window(receipt, window)


def test_symmetric_differences_are_not_significant() -> None:
    differences = np.array([1.0, -1.0] * 10)
    assert se.sign_flip_p_value(differences, draws=999, seed=0) == 1.0


def test_a_model_better_for_every_user_yields_evidence_and_no_verdict() -> None:
    window = tuple(_rating(user, movie) for user in range(1, 21) for movie in range(1, 6))
    names = ("perfect", "constant")
    found = se.compare(names, lambda r: float(r.rating), lambda _r: 3.0, window, POLICY, 999, 0)
    assert found.low <= found.estimate <= found.high
    assert found.estimate > 0
    assert found.p_value < POLICY.significance_level
    assert found.interval_method is IntervalMethod.USER_BOOTSTRAP


def test_a_method_this_package_does_not_compute_is_refused() -> None:
    policy = POLICY.model_copy(update={"interval_method": IntervalMethod.SPLIT_CONFORMAL})
    window = (_rating(1, 1),)
    with pytest.raises(se.UnsupportedMethodError):
        se.compare(("m", "b"), lambda _r: 3.0, lambda _r: 3.0, window, policy, 10, 0)
