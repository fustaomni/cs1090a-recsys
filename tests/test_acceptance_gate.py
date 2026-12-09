"""The acceptance gate decides whether the evidence supports each conclusion (A.285)."""

from __future__ import annotations

import pytest

from acceptance_gate import AcceptanceEvidence, RefusedEvidenceError, judge
from evaluation_contracts import (
    Action,
    ComparisonEvidence,
    EvaluationPolicy,
    IntervalMethod,
    Verdict,
)
from opa import denials

DIGEST = "a" * 64
POLICY = EvaluationPolicy(
    test_statistic="mean per-user loss difference",
    interval_method=IntervalMethod.USER_BOOTSTRAP,
    significance_level=0.05,
    practical_threshold=0.01,
    disagreement=Verdict.INCONCLUSIVE,
)


def _evidence(low: float, high: float, p_value: float, **flags: bool | str) -> AcceptanceEvidence:
    comparison = ComparisonEvidence(
        model_id="model",
        baseline_id="bias",
        estimate=(low + high) / 2,
        low=low,
        high=high,
        p_value=p_value,
        interval_method=IntervalMethod.USER_BOOTSTRAP,
    )
    fields: dict[str, object] = {
        "comparison": comparison,
        "policy": POLICY,
        "protocol_digest": DIGEST,
        "declared_protocol_digest": DIGEST,
        "reproduced": True,
        "leaking": False,
        "claims_behaviour_change": False,
    }
    fields.update(flags)
    return AcceptanceEvidence.model_validate(fields)


def _refused(evidence: AcceptanceEvidence) -> str:
    with pytest.raises(RefusedEvidenceError) as raised:
        judge(evidence)
    return str(raised.value)


def test_a_clear_improvement_is_supported() -> None:
    """THE CONTROL: a gate refusing everything would pass every refusal proof."""
    result = judge(_evidence(0.02, 0.04, 0.001))
    assert result.verdict is Verdict.SUPPORTED
    assert result.action is Action.ACCEPT_RESEARCH_FINDING


def test_an_improvement_below_the_threshold_is_not_supported() -> None:
    result = judge(_evidence(-0.004, 0.006, 0.2))
    assert result.verdict is Verdict.NOT_SUPPORTED
    assert result.action is Action.REJECT_IMPROVEMENT_CLAIM


def test_a_model_without_reproduced_evidence_supports_no_conclusion() -> None:
    refused = _refused(_evidence(0.02, 0.04, 0.001, reproduced=False))
    assert "ERR_ACCEPTANCE_UNREPRODUCED" in refused


def test_a_model_whose_interval_overlaps_the_baseline_is_not_declared_better() -> None:
    result = judge(_evidence(-0.002, 0.03, 0.04))
    assert result.verdict is not Verdict.SUPPORTED


def test_a_claim_of_changed_user_behaviour_is_refused() -> None:
    refused = _refused(_evidence(0.02, 0.04, 0.001, claims_behaviour_change=True))
    assert "ERR_ACCEPTANCE_BEHAVIOUR_CLAIM" in refused


def test_the_worked_example_is_inconclusive() -> None:
    """An interval straddling the threshold, as the Results page's worked example does."""
    result = judge(_evidence(-0.002, 0.026, 0.08))
    assert result.verdict is Verdict.INCONCLUSIVE
    assert result.action is Action.RECORD_INSUFFICIENT_EVIDENCE


def test_an_interval_and_a_test_that_disagree_are_inconclusive() -> None:
    """The interval clears the threshold but the sign-flip test does not reject."""
    result = judge(_evidence(0.02, 0.04, 0.3))
    assert result.verdict is POLICY.disagreement


def test_a_leaking_comparison_is_refused_not_judged() -> None:
    assert "ERR_ACCEPTANCE_LEAKING" in _refused(_evidence(0.02, 0.04, 0.001, leaking=True))


def test_evidence_under_another_protocol_is_refused() -> None:
    evidence = _evidence(0.02, 0.04, 0.001, protocol_digest="b" * 64)
    assert "ERR_ACCEPTANCE_PROTOCOL_UNDECLARED" in _refused(evidence)


def test_an_absent_input_is_refused() -> None:
    found = denials("data.research.acceptance.deny", {})
    assert any(d.startswith("[ERR_ACCEPTANCE_INPUT_MISSING]") for d in found)


def test_a_result_names_its_policy_and_evidence_digests() -> None:
    result = judge(_evidence(0.02, 0.04, 0.001))
    assert len(result.policy_digest) == len(result.evidence_digest) == len(DIGEST)
