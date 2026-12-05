"""Milestone 3's second-half slides read every number from one notebook run (A.384, A.385)."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pytest
from matplotlib.patches import FancyBboxPatch

import ms3_slides
from nonvacuous import nonempty

MODELS = ("global mean", "user mean", "movie mean", "bias, no penalty", ms3_slides.BASELINE)
BUCKETS = ("warm", "new-user", "new-movie", "both-new")
INTERVALS = (
    ms3_slides.ALL_VS_MEAN,
    ms3_slides.NEW_VS_MOVIE,
    "all validation ratings: baseline minus movie mean",
)


def _model(rmse: float) -> dict[str, object]:
    measured = {"rmse": rmse, "mae": rmse / 2}
    return {
        "overall": measured,
        "macro_star": {"rmse": rmse * 2, "mae": rmse},
        "buckets": {name: measured for name in BUCKETS},
        "per_star": {str(star): {"rmse": rmse + star, "mae": rmse} for star in range(1, 6)},
    }


def _results(baseline: float, low: float, high: float) -> dict[str, object]:
    found = {"difference": (low + high) / 2, "low": low, "high": high, "users": 945.0}
    scores = {name: _model(1.5) for name in MODELS}
    scores[ms3_slides.BASELINE] = _model(baseline)
    return {
        "figures": [{"name": "rmse_by_bucket"}],
        "windows": {"train": 7000, "validation": 1000, "test": 2000},
        "scores": scores,
        "chosen": {"lam_user": 25.0, "lam_movie": 5.0},
        "tuning": [{"lam_user": 1.0, "lam_movie": 1.0}] * 25,
        "baseline_gain_over_mean_percent": 12.3,
        "validation_buckets": {"warm": 263, "new-user": 737, "new-movie": 0, "both-new": 0},
        "intervals": {name: found for name in INTERVALS},
        "rating_shares": {"1": 0.05, "2": 0.1, "3": 0.26, "4": 0.35, "5": 0.24},
        "per_movie": {"under_20": 831},
    }


def _texts(results: dict[str, object]) -> list[str]:
    shown = ms3_slides.pages(json.loads(json.dumps(results)))
    texts = ["\n".join(text.get_text() for text in figure.texts) for figure in shown]
    plt.close("all")
    return texts


def test_the_slides_continue_the_first_half_after_its_last_slide() -> None:
    texts = _texts(_results(0.9817, -0.0513, -0.0311))
    total = ms3_slides.FIRST_HALF + ms3_slides.SLIDES
    numbers = range(ms3_slides.FIRST_HALF + 1, total + 1)
    assert len(texts) == ms3_slides.SLIDES
    for number, text in nonempty(list(zip(numbers, texts, strict=True))):
        assert f"{number:02d} / {total:02d}" in text
        assert ms3_slides.BREADCRUMB in text
        assert ms3_slides.PRESENTER in text


def test_every_number_on_a_slide_is_read_from_the_run() -> None:
    for baseline in nonempty((0.9817, 0.8765)):
        texts = _texts(_results(baseline, -0.0513, -0.0311))
        assert f"{baseline:.3f}" in texts[0]
        assert "12.3%" in texts[0]
        assert f"{baseline * 2:.3f} vs {baseline:.3f}" in texts[0]


def test_the_weakness_slide_says_whether_the_interval_includes_zero() -> None:
    clear = _texts(_results(0.9817, -0.0513, -0.0311))
    spans = _texts(_results(0.9817, -0.0213, 0.0111))
    assert "excludes" in clear[0]
    assert "includes" in spans[0]


def test_the_second_half_is_a_results_slide_and_a_plan_slide() -> None:
    texts = _texts(_results(0.9817, -0.0513, -0.0311))
    assert len(texts) == ms3_slides.SLIDES
    assert ms3_slides.RESULTS_SECTION.upper() in texts[0]
    assert ms3_slides.PLAN_SECTION.upper() in texts[1]
    for name in nonempty(MODELS):
        assert name[:1].upper() + name[1:] in texts[0], name
    for member in nonempty(ms3_slides.MEMBERS):
        assert member in texts[1], member


def test_no_chart_is_hidden_behind_a_card() -> None:
    shown = ms3_slides.pages(json.loads(json.dumps(_results(0.9817, -0.0513, -0.0311))))
    charted = [figure for figure in shown if figure.axes]
    for figure in nonempty(charted):
        cards = [a.get_zorder() for a in figure.artists if isinstance(a, FancyBboxPatch)]
        axes = [ax.get_zorder() for ax in figure.axes]
        assert max(nonempty(cards)) < min(nonempty(axes))
    plt.close("all")


def test_a_run_missing_a_figure_is_refused(tmp_path: Path) -> None:
    run = tmp_path / "run"
    (run / "figures").mkdir(parents=True)
    results = _results(0.9817, -0.0513, -0.0311)
    (run / "results.json").write_text(json.dumps(results), encoding="utf-8")
    with pytest.raises(SystemExit, match="rmse_by_bucket"):
        ms3_slides.render(run, tmp_path / "out")
