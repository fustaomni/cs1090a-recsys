# scripts/sign_flip.py
"""Technique 12, the sign-flip permutation test (A.234).

A user's ratings are not independent: their losses share that user's taste and habits. Under
the null of no difference between two models, each user's mean loss difference is symmetric
about zero, so the test flips whole users and never an individual rating. The symmetry the
test assumes is measured and reported beside the p-value, so a reader can judge it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

import numpy as np
import numpy.typing as npt
from pydantic import Field

from contract_base import Contract

Vector = npt.NDArray[np.float64]
Unit = Literal["user", "rating"]


class SignFlipEvidence(Contract):
    """sign-flip-evidence/v1: one sign-flip test, its unit, its p-value and its symmetry."""

    contract: Literal["sign-flip-evidence/v1"] = "sign-flip-evidence/v1"
    unit: Unit
    units: int = Field(ge=1)
    statistic: float
    p_value: float = Field(ge=0.0, le=1.0)
    draws: int = Field(ge=1)
    seed: int = Field(ge=0)
    skewness: float
    median_minus_mean: float


def units_of(differences: Mapping[int, Sequence[float]], unit: Unit) -> Vector:
    """Each user's mean difference, or every rating's difference when the unit is a rating."""
    if unit == "user":
        means = [float(np.mean(values)) for values in differences.values() if len(values) > 0]
        return np.asarray(means, dtype=np.float64)
    flat = [float(value) for values in differences.values() for value in values]
    return np.asarray(flat, dtype=np.float64)


def p_value(units: Vector, draws: int, seed: int) -> float:
    """Two-sided Monte Carlo p-value of the mean, the observed signs counted once."""
    generator = np.random.default_rng(seed)
    observed = abs(float(units.mean()))
    signs = generator.choice(np.array([-1.0, 1.0]), size=(draws, units.size))
    null = np.abs((signs * units).mean(axis=1))
    return float((1 + np.count_nonzero(null >= observed)) / (draws + 1))


def symmetry(units: Vector) -> tuple[float, float]:
    """The sample skewness and the median less the mean, both near zero for symmetric units."""
    centred = units - units.mean()
    spread = float(np.sqrt(np.mean(centred**2)))
    skewness = float(np.mean(centred**3)) / spread**3 if spread > 0 else 0.0
    return skewness, float(np.median(units) - units.mean())


def sign_flip(
    differences: Mapping[int, Sequence[float]], unit: Unit, draws: int, seed: int
) -> SignFlipEvidence:
    """The test on loss differences (model less baseline) keyed by user, flipping the unit."""
    units = units_of(differences, unit)
    skewness, median_minus_mean = symmetry(units)
    return SignFlipEvidence(
        unit=unit,
        units=int(units.size),
        statistic=float(units.mean()),
        p_value=p_value(units, draws, seed),
        draws=draws,
        seed=seed,
        skewness=skewness,
        median_minus_mean=median_minus_mean,
    )
