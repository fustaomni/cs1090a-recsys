# tests/test_registry_union_merge.py
"""Append-only registries merge by registry_merge.py: base, then develop's, then ours (A.391)."""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import spine
from nonvacuous import nonempty
from opa import denials
from problem_codes import ENTRYPOINT, POLICY, SUBJECT, Problem, ProblemInventory
from registry_merge import DENY, ROOT, merge, refusal

IDENTITY = ("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid")
SIGNING = ("-c", "commit.gpgsign=false")
DRIVER = f"{sys.executable} {ROOT / 'scripts' / 'registry_merge.py'} %O %A %B"
HEAD = "# contracts/problems.toml"


def _entry(code: str, title: str) -> str:
    return f'[[problems]]\ncode = "{code}"\ntitle = "{title}"\nseverity = "error"'


def _registry(*entries: str) -> str:
    return HEAD + "\n\n" + "\n\n".join(entries) + "\n"


def _git(where: Path, *args: str) -> subprocess.CompletedProcess[str]:
    command = ["git", "-C", str(where), *IDENTITY, *SIGNING, *args]
    return subprocess.run(command, capture_output=True, text=True, check=False)


def _codes(text: str) -> list[str]:
    return [entry["code"] for entry in tomllib.loads(text)["problems"]]


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with this project's .gitattributes and the driver configured."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "no-global-config"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    where = tmp_path / "repo"
    subprocess.run(["git", "init", "--quiet", "--initial-branch=develop", str(where)], check=True)
    _git(where, "config", "merge.registry.driver", DRIVER)
    (where / ".gitattributes").write_bytes((ROOT / ".gitattributes").read_bytes())
    (where / "contracts").mkdir()
    (where / "contracts" / "problems.toml").write_text(_registry(_entry("ERR_BASE", "base")))
    _git(where, "add", ".")
    _git(where, "commit", "--quiet", "-m", "base")
    return where


def _register(where: Path, branch: str, *entries: str) -> None:
    _git(where, "switch", "--quiet", branch)
    (where / "contracts" / "problems.toml").write_text(_registry(*entries))
    _git(where, "commit", "--quiet", "-am", branch)


def test_two_branches_registering_codes_merge_without_a_conflict(repo: Path) -> None:
    """THE CONTROL: the driver merges two appends cleanly, develop's first."""
    base = _entry("ERR_BASE", "base")
    _git(repo, "branch", "lane")
    _register(repo, "develop", base, _entry("ERR_THEIRS", "theirs"))
    _register(repo, "lane", base, _entry("ERR_OURS", "ours"))
    merged = _git(repo, "merge", "--no-edit", "develop")
    assert merged.returncode == 0, merged.stdout + merged.stderr
    text = (repo / "contracts" / "problems.toml").read_text()
    assert "<<<<<<<" not in text
    assert _codes(text) == ["ERR_BASE", "ERR_THEIRS", "ERR_OURS"]


def test_a_duplicate_code_after_a_union_is_still_refused() -> None:
    base = _registry(_entry("ERR_BASE", "base"))
    ours = _registry(_entry("ERR_BASE", "base"), _entry("ERR_SAME", "one meaning"))
    theirs = _registry(_entry("ERR_BASE", "base"), _entry("ERR_SAME", "another meaning"))
    text = merge(base, ours, theirs)
    assert text is not None
    registry = tuple(Problem(**entry) for entry in tomllib.loads(text)["problems"])
    declared = ("ERR_BASE", "ERR_SAME")
    inventory = ProblemInventory(declared=declared, registry=registry, base=(), prose=())
    found = spine.evaluate(inventory, SUBJECT, POLICY, ENTRYPOINT)
    failing = {rule.code for rule in found.rules if rule.outcome == "fail"}
    assert "ERR_PROBLEMS_DUPLICATE" in failing, found


def test_no_file_carrying_a_digest_is_union_merged() -> None:
    lines = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
    driven = [line.split()[0] for line in lines if "merge=" in line and not line.startswith("#")]
    for path in nonempty(driven):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert not re.search(r"^sha256\s*=", text, re.MULTILINE), path
        assert not path.endswith(".patch"), path
        assert path != "contracts/provenance.toml", path


def test_a_rewritten_base_entry_is_refused() -> None:
    base = _registry(_entry("ERR_BASE", "base"))
    ours = _registry(_entry("ERR_BASE", "repurposed"), _entry("ERR_OURS", "ours"))
    theirs = _registry(_entry("ERR_BASE", "base"), _entry("ERR_THEIRS", "theirs"))
    found = refusal(base, ours, theirs)
    assert found is not None and "ERR_REGISTRY_MERGE_BASE_REWRITTEN" in found, found


def test_diverged_headers_are_refused() -> None:
    entry = _entry("ERR_BASE", "base")
    base = _registry(entry)
    ours = "# ours\n\n" + entry + "\n"
    theirs = "# theirs\n\n" + entry + "\n"
    found = refusal(base, ours, theirs)
    assert found is not None and "ERR_REGISTRY_MERGE_HEAD_DIVERGED" in found, found


def test_setup_installs_the_registry_driver() -> None:
    """The attribute names a driver; setup is what makes git able to run it."""
    setup = tomllib.loads((ROOT / "mise.toml").read_text(encoding="utf-8"))["tasks"]["setup"]
    assert "git config merge.registry.driver" in setup["run"]
    assert "scripts/registry_merge.py %O %A %B" in setup["run"]
    assert (ROOT / "scripts" / "registry_merge.py").is_file()


def test_an_absent_registry_merge_input_is_refused() -> None:
    found = denials(DENY, {})
    assert any(d.startswith("[ERR_REGISTRY_MERGE_INPUT_MISSING]") for d in found), found
