"""Technique 12, the sign-flip permutation test, flips users and never ratings (A.234)."""

from __future__ import annotations

import numpy as np
import pytest

from opa import denials
from sign_flip import Unit, sign_flip
from sign_flip_gate import DENY, RefusedSignFlipError, admit

LEVEL = 0.05
DATASETS = 200
DRAWS = 199


def _null(seed: int, users: int = 40, ratings: int = 20) -> dict[int, list[float]]:
    """Correlated loss differences with no true effect: a shared user shift plus rating noise."""
    generator = np.random.default_rng(seed)
    shifts = generator.normal(0.0, 1.0, users)
    noise = generator.normal(0.0, 1.0, (users, ratings))
    return {user: [float(v) for v in shifts[user] + noise[user]] for user in range(users)}


def _rejection_rate(unit: Unit) -> float:
    """How often the test rejects at LEVEL across seeded null datasets."""
    rejected = sum(sign_flip(_null(s), unit, DRAWS, s).p_value <= LEVEL for s in range(DATASETS))
    return rejected / DATASETS


def test_user_level_flipping_holds_its_nominal_type_one_error() -> None:
    """Under the null, flipping users rejects at about its level and never far above it."""
    assert 0.01 <= _rejection_rate("user") <= 0.10


def test_rating_level_flipping_breaks_its_type_one_error_on_correlated_ratings() -> None:
    """THE REASON FOR THE RULE: treating correlated ratings as exchangeable over-rejects."""
    assert _rejection_rate("rating") >= 0.30


def test_the_symmetry_check_is_reported() -> None:
    """Symmetric per-user differences report a skewness near zero; skewed ones do not."""
    generator = np.random.default_rng(7)
    symmetric = {u: [float(v) for v in generator.normal(0.0, 1.0, 5)] for u in range(400)}
    skewed = {u: [float(v) for v in generator.exponential(1.0, 5) - 1.0] for u in range(400)}
    balanced = sign_flip(symmetric, "user", DRAWS, 7)
    lopsided = sign_flip(skewed, "user", DRAWS, 7)
    assert abs(balanced.skewness) < 0.4
    assert lopsided.skewness > 0.5
    assert lopsided.median_minus_mean < 0.0


def test_user_level_flipping_is_admitted() -> None:
    """THE CONTROL: a gate refusing every test would pass the refusal proof."""
    evidence = sign_flip(_null(0), "user", DRAWS, 0)
    assert admit(evidence) is evidence


def test_rating_level_flipping_is_refused() -> None:
    """The policy refuses a test that treated a user's correlated ratings as exchangeable."""
    with pytest.raises(RefusedSignFlipError) as raised:
        admit(sign_flip(_null(0), "rating", DRAWS, 0))
    assert "ERR_SIGN_FLIP_RATING_LEVEL" in str(raised.value)


def test_an_absent_sign_flip_input_is_refused() -> None:
    found = denials(DENY, {})
    assert any(d.startswith("[ERR_SIGN_FLIP_INPUT_MISSING]") for d in found)
