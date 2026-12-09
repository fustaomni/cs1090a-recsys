# scripts/sign_flip_gate.py
"""The sign-flip gate admits only a test that flipped whole users (A.234).

Ratings within one user share that user's taste, so they are not exchangeable, and flipping
them one by one over-rejects, as tests/test_sign_flip.py measures. policies/research/sign_flip
decides; this module is its enforcement point, and a refused test never reaches a verdict.
"""

from __future__ import annotations

from pathlib import Path

from sign_flip import SignFlipEvidence
from spine import decide, evaluate, reasons

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / "policies" / "research" / "sign_flip"
SUBJECT = "sign_flip"
DENY = "data.research.sign_flip.deny"


class RefusedSignFlipError(ValueError):
    """A sign-flip test the policy refuses, named by every rule it broke."""


def admit(evidence: SignFlipEvidence) -> SignFlipEvidence:
    """The evidence unchanged when the policy admits it, or a refusal naming each broken rule."""
    found = evaluate(evidence, SUBJECT, POLICY, DENY)
    if decide(found).action != "proceed":
        raise RefusedSignFlipError(reasons(found))
    return evidence
