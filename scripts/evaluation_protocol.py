# scripts/evaluation_protocol.py
"""Every offline evaluation follows one research policy fixed before any result (A.284).

contracts/evaluation-protocol.toml is that policy, validated here as evaluation-protocol/v1.
The SHA-256 of its bytes is the digest every evaluation-evidence/v1 record must name, so a
record made under any other policy is refused before it is used. The split audit refuses a
training rating dated at or after the test boundary, and counts the users and movies it leaves
cold.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from contract_base import Contract, from_document
from evaluation_evidence import EvaluationEvidence
from wrangling import Rating, ThreeWaySplit, split_three

# THE ONE OWNER OF THE SPLIT (A.374): every stage after Milestone 2 cuts where this file says.
PROTOCOL = Path(__file__).resolve().parents[1] / "contracts" / "evaluation-protocol.toml"


class Split(Contract):
    """The declared split: its protocol and the two quantile cuts, validation before test."""

    protocol: str = Field(min_length=1)
    validation_quantile: float = Field(gt=0, lt=1)
    test_quantile: float = Field(gt=0, lt=1)
    sensitivity: tuple[tuple[float, float], ...] = ()

    @model_validator(mode="after")
    def _validation_first(self) -> Self:
        if not self.validation_quantile < self.test_quantile:
            raise ValueError("the validation cut must come before the test cut")
        return self

    @model_validator(mode="after")
    def _sensitivity_pairs(self) -> Self:
        if any(not 0 < low < high < 1 for low, high in self.sensitivity):
            raise ValueError("a sensitivity split must cut validation before test, inside (0, 1)")
        return self


class EvaluationProtocol(Contract):
    """evaluation-protocol/v1: the research policy, declared before any result."""

    contract: Literal["evaluation-protocol/v1"] = "evaluation-protocol/v1"
    hypotheses: tuple[str, ...] = Field(min_length=1)
    baselines: tuple[str, ...] = Field(min_length=1)
    metrics: tuple[str, ...] = Field(min_length=1)
    tuning_budget: int = Field(ge=0)
    primary_test: str = Field(min_length=1)
    practical_threshold: str = Field(min_length=1)
    split: Split


class UndeclaredProtocolError(ValueError):
    """An evidence record names a protocol digest other than the declared one."""


class LeakingSplitError(ValueError):
    """A training rating is dated at or after the test boundary."""


@dataclass(frozen=True)
class SplitAudit:
    """The users and movies the test window holds that training never saw."""

    cold_users: int
    cold_movies: int


def load(path: Path) -> EvaluationProtocol:
    """The declared protocol, validated."""
    return from_document(EvaluationProtocol, tomllib.loads(path.read_text(encoding="utf-8")))


def digest(path: Path) -> str:
    """The protocol's identity: the SHA-256 of its file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def admit(evidence: EvaluationEvidence, path: Path) -> EvaluationEvidence:
    """The evidence, only when it names the declared protocol's digest."""
    load(path)
    declared = digest(path)
    if evidence.protocol_digest != declared:
        raise UndeclaredProtocolError(
            f"evidence names protocol {evidence.protocol_digest}, not the declared {declared}"
        )
    return evidence


def audit_split(train: tuple[Rating, ...], test: tuple[Rating, ...], boundary: int) -> SplitAudit:
    """Refuse a training rating at or after the boundary; count what the split leaves cold."""
    late = [r for r in train if r.timestamp >= boundary]
    if late:
        raise LeakingSplitError(
            f"{len(late)} training rating(s) at or after the test boundary {boundary}"
        )
    users = {r.user_id for r in train}
    movies = {r.movie_id for r in train}
    return SplitAudit(
        cold_users=len({r.user_id for r in test} - users),
        cold_movies=len({r.movie_id for r in test} - movies),
    )


def project_split(ratings: tuple[Rating, ...]) -> ThreeWaySplit:
    """The project's three windows: split_three at the declared protocol's two quantiles."""
    split = load(PROTOCOL).split
    return split_three(ratings, split.validation_quantile, split.test_quantile)


def main() -> int:
    """Print the declared splits as JSON for the site's build (A.376): the project's first."""
    split = load(PROTOCOL).split
    project = [split.validation_quantile, split.test_quantile]
    print(json.dumps({"project": project, "sensitivity": [list(p) for p in split.sensitivity]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
