"""Every commit carries only the trailer keys contracts/commit-trailers.toml allows (A.386).

THE KEYS ARE READ BY GIT, as plan_trailers reads the steps: git log's keyonly trailer
placeholder for saved commits, interpret-trailers --parse for a message the hook holds.
The policy decides; these tests prove it bites.
"""

from __future__ import annotations

import pathlib

from pydantic import JsonValue

from contract_base import from_document
from gitenv import git
from opa import denials
from plan_models import BranchCommits
from plan_trailers import allowed_keys, log_commits, observe_message

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "plan"
UNLISTED = "[ERR_TRAILER_UNLISTED]"
MESSAGE = "feat(x): subject\n\nbody.\n\nPlan-Step: G.4\nReviewed-by: A Reviewer <r@example.com>\n"


def _denied(branch: BranchCommits) -> list[str]:
    payload: dict[str, JsonValue] = {"branch_commits": branch.model_dump(mode="json")}
    return [d for d in denials("data.plan.deny", payload) if d.startswith("[ERR_TRAILER_")]


def _branch(keys: list[str]) -> BranchCommits:
    commit = {"sha": "c0", "subject": "s", "merge": False, "steps": ["G.4"], "keys": keys}
    document = {
        "base": "origin/develop",
        "commits": [commit],
        "issued": ["G.1", "G.4"],
        "retired": [],
        "allowed": list(allowed_keys()),
    }
    return from_document(BranchCommits, document)


def test_a_commit_carrying_only_allowed_keys_is_allowed() -> None:
    """THE CONTROL: a policy refusing every key would pass the rest."""
    assert _denied(_branch(["Plan-Step"])) == []


def test_a_trailer_key_is_matched_without_regard_to_case() -> None:
    """git matches trailer keys case-insensitively, and so does the policy."""
    assert _denied(_branch(["plan-step"])) == []


def test_the_policy_denies_a_message_with_an_unlisted_trailer() -> None:
    assert any(d.startswith(UNLISTED) for d in _denied(_branch(["Plan-Step", "Reviewed-by"])))


def test_a_trailer_the_contract_does_not_allow_is_refused(tmp_path: pathlib.Path) -> None:
    """The hook's path: an unsaved message, its keys parsed by interpret-trailers."""
    message = tmp_path / "MSG"
    message.write_text(MESSAGE.replace("G.4", "D.22"), encoding="utf-8")
    observed = observe_message(FIXTURE, message)
    assert [c.keys for c in observed.commits] == [("Plan-Step", "Reviewed-by")]
    assert any(d.startswith(UNLISTED) for d in _denied(observed))


def test_the_gate_refuses_a_pull_request_commit_with_an_unlisted_trailer(
    tmp_path: pathlib.Path,
) -> None:
    """CI's path: a saved commit, its keys read by git log's keyonly placeholder."""
    made = git("init", "-q", cwd=tmp_path)
    assert made.returncode == 0, made.stderr
    committed = git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "core.hooksPath=/dev/null",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        MESSAGE,
        cwd=tmp_path,
    )
    assert committed.returncode == 0, committed.stderr
    commits = log_commits(tmp_path, "HEAD")
    assert [c.keys for c in commits] == [("Plan-Step", "Reviewed-by")]
    document = {
        "base": "origin/develop",
        "commits": [c.model_dump(mode="json") for c in commits],
        "issued": ["G.4"],
        "retired": [],
        "allowed": list(allowed_keys()),
    }
    assert any(d.startswith(UNLISTED) for d in _denied(from_document(BranchCommits, document)))
