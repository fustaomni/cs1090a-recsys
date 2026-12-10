"""The Milestone 4 final report is rendered from the run, never typed (A.388)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

import ms3_execute
import ms4_report
import notebook_pdf

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ms4_report.TEMPLATE.read_text(encoding="utf-8")
# EACH PLACEHOLDER STANDS FOR ONE NUMBER, so the template's word count is the report's.
AS_RENDERED = ms3_execute.PLACEHOLDER.sub("0", TEMPLATE)


def _scores(global_rmse: float) -> dict[str, object]:
    return {"scores": {"global mean": {"overall": {"rmse": global_rmse, "mae": 0.9341}}}}


def test_the_sections_are_present_in_the_required_order() -> None:
    assert ms4_report.sections(TEMPLATE) == ms4_report.SECTIONS, ms4_report.sections(TEMPLATE)
    reordered = tuple(reversed(ms4_report.SECTIONS))
    with pytest.raises(ValidationError, match="in that order"):
        ms4_report.Report(sections=reordered, body_words=2200, unfilled=())


def test_the_body_is_between_2000_and_2500_words() -> None:
    words = ms4_report.body_words(AS_RENDERED)
    assert ms4_report.LEAST_WORDS <= words <= ms4_report.MOST_WORDS, words
    for outside in (ms4_report.LEAST_WORDS - 1, ms4_report.MOST_WORDS + 1):
        with pytest.raises(ValidationError, match="body_words"):
            ms4_report.Report(sections=ms4_report.SECTIONS, body_words=outside, unfilled=())


def test_every_number_in_the_report_is_read_from_the_run() -> None:
    assert ms4_report.typed_numbers(TEMPLATE) == [], ms4_report.typed_numbers(TEMPLATE)
    first, gaps = ms4_report.fill(TEMPLATE, _scores(1.1171))
    second, _ = ms4_report.fill(TEMPLATE, _scores(1.2049))
    assert "1.117" in first and "1.117" not in second, "the global mean's RMSE is not the run's"
    assert "1.205" in second, "a second run's RMSE is not what the report shows"
    assert gaps, "a run missing most results still filled every placeholder"
    with pytest.raises(ValidationError, match="unfilled"):
        ms4_report.judge(first, gaps)


def test_the_judged_report_is_printed_without_the_executed_notebook_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    printed: list[tuple[str, Path]] = []

    def _print(notebook: object, name: str, out: Path) -> int:
        printed.append((name, out))
        return 0

    def _judge(markdown: str, unfilled: tuple[str, ...]) -> ms4_report.Report:
        return ms4_report.Report(sections=ms4_report.SECTIONS, body_words=2200, unfilled=())

    def _export(source: Path, out: Path) -> int:
        raise AssertionError("the report went through the executed-notebook guard")

    monkeypatch.setattr(ms4_report, "judge", _judge)
    monkeypatch.setattr(notebook_pdf, "print_pdf", _print)
    monkeypatch.setattr(notebook_pdf, "export", _export)
    (tmp_path / "results.json").write_text("{}", encoding="utf-8")
    pdf = ms4_report.write(tmp_path, tmp_path / "out")
    assert printed == [("ms4_report", pdf)], printed


def test_ms4_report_runs_the_report_script() -> None:
    tasks = tomllib.loads((ROOT / "mise.toml").read_text(encoding="utf-8"))["tasks"]
    assert "scripts/ms4_report.py" in str(tasks["ms4:report"]["run"]), tasks["ms4:report"]
