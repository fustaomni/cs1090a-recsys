# scripts/calibration.py
"""The Phase 12 calibration diagnostic (A.243).

Each model's point predictions are regressed on the observed ratings. A calibrated model has
slope one and intercept zero; the joint Wald test of both is chi-square with two degrees of
freedom, whose survival function is exp(-W/2). Calibration-in-the-large is the mean observed
less the mean predicted, and the deciles of the prediction give the observed means against
the predicted ones. Every figure is also computed per user-activity stratum, so a cold-user
miscalibration cannot hide inside the pooled figure.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Literal

import numpy as np
import numpy.typing as npt
from pydantic import Field

from contract_base import Contract

Vector = npt.NDArray[np.float64]
BINS = 10


class Calibration(Contract):
    """calibration/v1: one stratum's slope, intercept, joint test and decile table."""

    contract: Literal["calibration/v1"] = "calibration/v1"
    stratum: str = Field(min_length=1)
    ratings: int = Field(ge=3)
    slope: float
    intercept: float
    p_value: float = Field(ge=0.0, le=1.0)
    in_the_large: float
    deciles: tuple[tuple[float, float], ...]


class CalibrationEvidence(Contract):
    """calibration-evidence/v1: a model's pooled calibration and its calibration by activity."""

    contract: Literal["calibration-evidence/v1"] = "calibration-evidence/v1"
    model_id: str = Field(min_length=1)
    pooled: Calibration
    by_activity: tuple[Calibration, ...]


def stratum(name: str, predicted: Vector, observed: Vector, bins: int = BINS) -> Calibration:
    """One stratum's calibration: the regression, its joint test and its decile table."""
    design = np.column_stack([np.ones(predicted.size), predicted])
    coefficients, *_ = np.linalg.lstsq(design, observed, rcond=None)
    residual = observed - design @ coefficients
    variance = float(residual @ residual) / (predicted.size - 2)
    covariance = variance * np.linalg.inv(design.T @ design)
    gap = coefficients - np.array([0.0, 1.0])
    wald = float(gap @ np.linalg.solve(covariance, gap))
    order = np.argsort(predicted, kind="stable")
    groups = np.array_split(order, min(bins, predicted.size))
    deciles = tuple(
        (float(predicted[group].mean()), float(observed[group].mean())) for group in groups
    )
    return Calibration(
        stratum=name,
        ratings=int(predicted.size),
        slope=float(coefficients[1]),
        intercept=float(coefficients[0]),
        p_value=math.exp(-wald / 2),
        in_the_large=float(observed.mean() - predicted.mean()),
        deciles=deciles,
    )


def calibrate(
    model_id: str,
    predicted: Sequence[float],
    observed: Sequence[float],
    activity: Sequence[str],
    bins: int = BINS,
) -> CalibrationEvidence:
    """The model's calibration pooled and within each user-activity stratum, in sorted order."""
    p = np.asarray(predicted, dtype=np.float64)
    o = np.asarray(observed, dtype=np.float64)
    labels = np.asarray(activity)
    strata = tuple(
        stratum(label, p[labels == label], o[labels == label], bins)
        for label in sorted(set(activity))
    )
    return CalibrationEvidence(
        model_id=model_id, pooled=stratum("all", p, o, bins), by_activity=strata
    )
