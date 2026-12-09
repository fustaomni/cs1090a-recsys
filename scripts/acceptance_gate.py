# scripts/acceptance_gate.py
"""The acceptance gate decides whether the evidence supports a conclusion (A.285).

Given comparison evidence and the declared evaluation policy, policies/research/acceptance
first refuses evidence it may not judge: a leaking split, evidence never reproduced, evidence
built under another protocol, or a claim that a recommendation changed user behaviour, which
an offline evaluation cannot show. Only then does it reach one of three verdicts by three-sided
testing against the practical threshold: supported when the interval's lower bound exceeds it
and the sign-flip test agrees, not supported when the upper bound falls below it, and
inconclusive otherwise, or the policy's declared verdict when the interval and the test
disagree. Each verdict becomes exactly one action, and the report states a conclusion only
through it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field

from contract_base import Contract
from evaluation_contracts import (
    Action,
    ComparisonEvidence,
    EvaluationPolicy,
    EvaluationResult,
    Verdict,
    digest,
)
from opa import query
from spine import decide, evaluate, reasons

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / "policies" / "research" / "acceptance"
SUBJECT = "acceptance"
DENY = "data.research.acceptance.deny"
VERDICT = "data.research.acceptance.verdict"
SHA256 = r"^[0-9a-f]{64}$"
ACTIONS = {
    Verdict.SUPPORTED: Action.ACCEPT_RESEARCH_FINDING,
    Verdict.NOT_SUPPORTED: Action.REJECT_IMPROVEMENT_CLAIM,
    Verdict.INCONCLUSIVE: Action.RECORD_INSUFFICIENT_EVIDENCE,
}


class RefusedEvidenceError(ValueError):
    """Evidence the gate may not judge, refused before any verdict."""


class AcceptanceEvidence(Contract):
    """acceptance-evidence/v1: one comparison, its policy, and how it was produced."""

    contract: Literal["acceptance-evidence/v1"] = "acceptance-evidence/v1"
    comparison: ComparisonEvidence
    policy: EvaluationPolicy
    protocol_digest: str = Field(pattern=SHA256)
    declared_protocol_digest: str = Field(pattern=SHA256)
    reproduced: bool
    leaking: bool
    claims_behaviour_change: bool


def judge(evidence: AcceptanceEvidence) -> EvaluationResult:
    """The verdict and its one action, or a refusal naming every rule the evidence broke."""
    found = evaluate(evidence, SUBJECT, POLICY, DENY)
    if decide(found).action != "proceed":
        raise RefusedEvidenceError(reasons(found))
    reached = Verdict(str(query(VERDICT, {SUBJECT: evidence.model_dump(mode="json")})))
    return EvaluationResult(
        verdict=reached,
        action=ACTIONS[reached],
        policy_digest=digest(evidence.policy),
        evidence_digest=digest(evidence),
    )
