# scripts/registry_merge.py
"""git's merge driver for the append-only registries (A.391): merge.registry.driver.

git merge-file --union keeps both sides but writes ours first, and the problems audit compares
the registry with origin/develop position by position, so a union-merged refresh reads as a
repurposed code. This driver keeps the base entries in order, then appends theirs' additions
(develop's, in a refresh), then ours'. policies/merge/registry decides whether a merge is clean;
when it is not, git merge-file writes the usual conflict markers and git stops the merge.
Usage, as git calls it: registry_merge.py %O %A %B (the merged result is written to %A).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from contract_base import Contract
from gitenv import git
from spine import decide, evaluate, reasons

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / "policies" / "merge" / "registry"
SUBJECT = "registry_merge"
DENY = "data.merge.registry.deny"
USAGE = "usage: registry_merge.py <base %O> <ours %A> <theirs %B>"


class RegistryMerge(Contract):
    """registry-merge/v1: each side's entries, as text, and whether their headers diverged."""

    contract: Literal["registry-merge/v1"] = "registry-merge/v1"
    base: tuple[str, ...]
    ours: tuple[str, ...]
    theirs: tuple[str, ...]
    head_diverged: bool


def _entries(text: str) -> tuple[str, tuple[str, ...]]:
    """The text before the first [[table]], and each [[table]] entry, stripped."""
    head: list[str] = []
    entries: list[list[str]] = []
    for line in text.splitlines(keepends=True):
        if line.startswith("[["):
            entries.append([line])
        elif entries:
            entries[-1].append(line)
        else:
            head.append(line)
    return "".join(head).strip(), tuple("".join(entry).strip() for entry in entries)


def plan(base: str, ours: str, theirs: str) -> tuple[RegistryMerge, str]:
    """The evidence the policy judges, and the merged text it would allow."""
    base_head, base_entries = _entries(base)
    ours_head, ours_entries = _entries(ours)
    theirs_head, theirs_entries = _entries(theirs)
    diverged = base_head not in (ours_head, theirs_head) and ours_head != theirs_head
    head = ours_head if ours_head != base_head else theirs_head
    merged = list(base_entries)
    for entry in (*theirs_entries, *ours_entries):
        if entry not in merged:
            merged.append(entry)
    text = (f"{head}\n\n" if head else "") + "\n\n".join(merged) + "\n"
    evidence = RegistryMerge(
        base=base_entries, ours=ours_entries, theirs=theirs_entries, head_diverged=diverged
    )
    return evidence, text


def judge(evidence: RegistryMerge) -> str | None:
    """None when the policy allows the merge, otherwise every rule it broke, by code."""
    found = evaluate(evidence, SUBJECT, POLICY, DENY)
    return None if decide(found).action == "proceed" else reasons(found)


def refusal(base: str, ours: str, theirs: str) -> str | None:
    """The policy's judgement of merging these three versions of one registry."""
    return judge(plan(base, ours, theirs)[0])


def merge(base: str, ours: str, theirs: str) -> str | None:
    """The merged registry, or None when the policy refuses it."""
    return None if refusal(base, ours, theirs) is not None else plan(base, ours, theirs)[1]


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3:
        print(USAGE, file=sys.stderr)
        return 2
    base, ours, theirs = (Path(arg) for arg in args)
    texts = [path.read_text(encoding="utf-8") for path in (base, ours, theirs)]
    refused = refusal(*texts)
    if refused is not None:
        print(f"registry_merge: {refused}", file=sys.stderr)
        git("merge-file", str(ours), str(base), str(theirs), cwd=ours.parent)
        return 1
    ours.write_text(plan(*texts)[1], encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
