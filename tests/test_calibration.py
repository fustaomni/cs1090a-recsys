"""The Phase 12 calibration diagnostic is proven before it is used (A.243)."""

from __future__ import annotations

import numpy as np

from calibration import calibrate
from calibration_gate import DENY, CalibrationCheck, flags
from opa import denials

RATINGS = 20_000
LEVEL = 0.01


def test_a_well_calibrated_synthetic_model_has_slope_one_and_intercept_zero() -> None:
    """THE CONTROL: predictions equal to the truth plus noise read as calibrated."""
    generator = np.random.default_rng(11)
    predicted = generator.uniform(1.0, 5.0, RATINGS)
    observed = predicted + generator.normal(0.0, 0.9, RATINGS)
    evidence = calibrate("truth", list(predicted), list(observed), ["all"] * RATINGS)
    assert abs(evidence.pooled.slope - 1.0) < 0.03
    assert abs(evidence.pooled.intercept) < 0.10
    assert abs(evidence.pooled.in_the_large) < 0.03
    assert len(evidence.pooled.deciles) == 10
    assert flags(CalibrationCheck(evidence=evidence, level=LEVEL)) == []


def test_calibration_is_reported_by_user_activity() -> None:
    """A cold-user shift shows in its own stratum even where the pooled figure dilutes it."""
    generator = np.random.default_rng(13)
    predicted = generator.uniform(1.0, 5.0, RATINGS)
    activity = np.where(np.arange(RATINGS) % 4 == 0, "cold", "heavy")
    shift = np.where(activity == "cold", -0.8, 0.0)
    observed = predicted + shift + generator.normal(0.0, 0.9, RATINGS)
    evidence = calibrate("model", list(predicted), list(observed), [str(a) for a in activity])
    strata = {c.stratum: c for c in evidence.by_activity}
    assert set(strata) == {"cold", "heavy"}
    assert strata["cold"].in_the_large < -0.7
    assert abs(strata["heavy"].in_the_large) < 0.05
    assert evidence.pooled.in_the_large > strata["cold"].in_the_large


def test_a_miscalibrated_synthetic_model_is_flagged() -> None:
    """Over-confident predictions, slope 0.6 against the truth, are flagged at the level."""
    generator = np.random.default_rng(17)
    predicted = generator.uniform(1.0, 5.0, RATINGS)
    observed = 1.5 + 0.6 * predicted + generator.normal(0.0, 0.9, RATINGS)
    evidence = calibrate("overconfident", list(predicted), list(observed), ["all"] * RATINGS)
    found = flags(CalibrationCheck(evidence=evidence, level=LEVEL))
    assert any("ERR_CALIBRATION_MISCALIBRATED" in finding for finding in found)


def test_an_absent_calibration_input_is_refused() -> None:
    found = denials(DENY, {})
    assert any(d.startswith("[ERR_CALIBRATION_INPUT_MISSING]") for d in found)
