# scripts/calibration_gate.py
"""The calibration gate flags a miscalibrated model, pooled or in any activity stratum (A.243).

A model is flagged when its calibration slope and intercept jointly reject (1, 0) at the
declared level. policies/research/calibration decides; this module is its enforcement point.
A flag is reported beside the model's results rather than refusing them, because a
miscalibrated model can still be compared; its point predictions are not read as probabilities.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field

from calibration import CalibrationEvidence
from contract_base import Contract
from spine import decide, evaluate, findings_of

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / "policies" / "research" / "calibration"
SUBJECT = "calibration"
DENY = "data.research.calibration.deny"


class CalibrationCheck(Contract):
    """calibration-check/v1: a model's calibration evidence and the declared test level."""

    contract: Literal["calibration-check/v1"] = "calibration-check/v1"
    evidence: CalibrationEvidence
    level: float = Field(gt=0.0, lt=1.0)


def flags(check: CalibrationCheck) -> list[str]:
    """Every rule the check breaks, empty for a model calibrated at the declared level."""
    found = evaluate(check, SUBJECT, POLICY, DENY)
    return [] if decide(found).action == "proceed" else findings_of(found)
