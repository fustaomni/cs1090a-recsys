"""The Milestone 4 video deck is rendered from the run for a six-minute talk (A.389)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

import ms4_deck

ROOT = Path(__file__).resolve().parent.parent


def _scores(global_rmse: float) -> dict[str, object]:
    return {"scores": {"global mean": {"overall": {"rmse": global_rmse}}}}


def _shown(slides: list[ms4_deck.Slide]) -> str:
    return "\n".join("\n".join((slide.title, *slide.points)) for slide in slides)


def test_every_member_presents_a_slide() -> None:
    presenters = {slide.presenter for slide in ms4_deck.SLIDES}
    assert presenters == set(ms4_deck.MEMBERS), presenters
    with pytest.raises(ValidationError, match="every member presents a slide"):
        ms4_deck.Deck(presenters=(ms4_deck.MEMBERS[0],), seconds=300, unfilled=())


def test_every_number_on_a_slide_is_read_from_the_run() -> None:
    assert ms4_deck.typed_numbers() == [], ms4_deck.typed_numbers()
    first, gaps = ms4_deck.fill(_scores(1.1171))
    second, _ = ms4_deck.fill(_scores(1.2049))
    assert "1.117" in _shown(first) and "1.117" not in _shown(second), "not the run's RMSE"
    assert "1.205" in _shown(second), "a second run's RMSE is not what the slide shows"
    assert gaps, "a run missing most results still filled every slide"
    with pytest.raises(ValidationError, match="unfilled"):
        ms4_deck.judge(first, gaps)


def test_the_deck_fits_a_six_minute_talk() -> None:
    seconds = sum(slide.seconds for slide in ms4_deck.SLIDES)
    assert 0 < seconds <= ms4_deck.TALK_SECONDS, seconds
    with pytest.raises(ValidationError, match="seconds"):
        ms4_deck.Deck(presenters=ms4_deck.MEMBERS, seconds=ms4_deck.TALK_SECONDS + 1, unfilled=())


def test_ms4_deck_runs_the_deck_script() -> None:
    tasks = tomllib.loads((ROOT / "mise.toml").read_text(encoding="utf-8"))["tasks"]
    assert "scripts/ms4_deck.py" in str(tasks["ms4:deck"]["run"]), tasks["ms4:deck"]
