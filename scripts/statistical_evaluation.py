# scripts/statistical_evaluation.py
"""The statistical evaluation package: comparison evidence, never a decision (A.303).

A user's ratings are not independent, so the user is the unit throughout: the paired interval
resamples users, not ratings, and the primary test flips the sign of each user's mean loss
difference, as the evaluation protocol's primary_test declares. Holm's step-down adjustment
controls the family-wise error across the exploratory comparisons. The test window is read
exactly once: its first read writes a receipt by exclusive creation, and a later read is
refused. Practical and statistical significance are reported apart: this module returns the
estimate, its interval and the p-value, and only the acceptance gate (A.285) reaches a verdict.

An improvement is the baseline's RMSE minus the model's, so a positive estimate favours the model.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import Field

from contract_base import Contract
from evaluation_contracts import ComparisonEvidence, EvaluationPolicy, IntervalMethod, admit
from milestone3 import Predictor
from wrangling import Rating

Table = NDArray[np.float64]


class UnsupportedMethodError(ValueError):
    """A policy declares an interval method this package does not compute."""


class TestWindowReadError(ValueError):
    """The test window was already read once."""


class TestWindowReceipt(Contract):
    """test-window-read/v1: the one read of the test window, by its digest and its time."""

    contract: Literal["test-window-read/v1"] = "test-window-read/v1"
    window_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    read_at: str = Field(min_length=1)


def user_losses(model: Predictor, baseline: Predictor, window: Sequence[Rating]) -> Table:
    """One row per user: the baseline's summed squared error, the model's, then the count."""
    if not window:
        raise ValueError("a window holds no rating to score")
    rows: dict[int, list[float]] = {}
    for r in window:
        row = rows.setdefault(r.user_id, [0.0, 0.0, 0.0])
        row[0] += (baseline(r) - r.rating) ** 2
        row[1] += (model(r) - r.rating) ** 2
        row[2] += 1.0
    return np.array(list(rows.values()), dtype=np.float64)


def _improvement(totals: Table) -> Table:
    """The baseline's RMSE minus the model's, from summed errors and counts."""
    return np.sqrt(totals[..., 0] / totals[..., 2]) - np.sqrt(totals[..., 1] / totals[..., 2])


def paired_interval(
    table: Table, level: float, draws: int, seed: int
) -> tuple[float, float, float]:
    """The improvement and its percentile interval, from users drawn with replacement."""
    if not 0 < level < 1:
        raise ValueError(f"an interval level lies in (0, 1), not {level}")
    if draws < 1:
        raise ValueError("a bootstrap makes at least one draw")
    picks = np.random.default_rng(seed).integers(0, len(table), size=(draws, len(table)))
    spread = _improvement(table[picks].sum(axis=1))
    tail = (1 - level) / 2
    low, high = np.quantile(spread, [tail, 1 - tail])
    return float(_improvement(table.sum(axis=0))), float(low), float(high)


def sign_flip_p_value(differences: Table, draws: int, seed: int) -> float:
    """The two-sided p-value of the mean per-user difference, each user's sign flipped."""
    if len(differences) == 0:
        raise ValueError("a sign-flip test needs at least one user")
    if draws < 1:
        raise ValueError("a sign-flip test makes at least one draw")
    observed = abs(float(differences.mean()))
    signs = np.random.default_rng(seed).choice((-1.0, 1.0), size=(draws, len(differences)))
    flipped = np.abs((signs * differences).mean(axis=1))
    return float((1 + np.count_nonzero(flipped >= observed)) / (draws + 1))


def holm(p_values: Mapping[str, float]) -> dict[str, float]:
    """Holm's step-down adjustment of a family of p-values, each kept at most 1."""
    if any(not 0 <= p <= 1 for p in p_values.values()):
        raise ValueError("a p-value lies in [0, 1]")
    ordered = sorted(p_values.items(), key=lambda item: item[1])
    adjusted: dict[str, float] = {}
    running = 0.0
    for rank, (name, p) in enumerate(ordered):
        running = max(running, min(1.0, (len(ordered) - rank) * p))
        adjusted[name] = running
    return adjusted


def compare(
    names: tuple[str, str],
    model: Predictor,
    baseline: Predictor,
    window: Sequence[Rating],
    policy: EvaluationPolicy,
    draws: int,
    seed: int,
) -> ComparisonEvidence:
    """The model against the baseline on a window: estimate, interval and p-value, no verdict."""
    if policy.interval_method is not IntervalMethod.USER_BOOTSTRAP:
        raise UnsupportedMethodError(f"{policy.interval_method.value} is not computed here")
    table = user_losses(model, baseline, window)
    estimate, low, high = paired_interval(table, 1 - policy.significance_level, draws, seed)
    differences = table[:, 0] / table[:, 2] - table[:, 1] / table[:, 2]
    evidence = ComparisonEvidence(
        model_id=names[0],
        baseline_id=names[1],
        estimate=estimate,
        low=low,
        high=high,
        p_value=sign_flip_p_value(differences, draws, seed),
        interval_method=policy.interval_method,
    )
    return admit(policy, evidence)


def read_test_window(receipt: Path, window: Sequence[Rating]) -> tuple[Rating, ...]:
    """The test window, once: the first read writes its receipt, and a later read is refused."""
    rows = [[r.user_id, r.movie_id, r.rating, r.timestamp] for r in window]
    digest = hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()
    record = TestWindowReceipt(window_digest=digest, read_at=datetime.now(UTC).isoformat())
    receipt.parent.mkdir(parents=True, exist_ok=True)
    try:
        with receipt.open("x", encoding="utf-8") as handle:
            handle.write(record.model_dump_json(indent=2) + "\n")
    except FileExistsError as error:
        raise TestWindowReadError(f"the test window was already read: {receipt}") from error
    return tuple(window)
