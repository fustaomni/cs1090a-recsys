"""Milestone 3's slides 6 to 10 read every number from one notebook run (A.384)."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pytest
from matplotlib.image import imsave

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
    }


def _run(root: Path, results: dict[str, object]) -> Path:
    run = root / "run"
    (run / "figures").mkdir(parents=True)
    imsave(run / "figures" / "rmse_by_bucket.png", [[0.0, 1.0], [1.0, 0.0]])
    (run / "results.json").write_text(json.dumps(results), encoding="utf-8")
    return run


def _texts(run: Path) -> list[str]:
    results = json.loads((run / "results.json").read_text(encoding="utf-8"))
    shown = ms3_slides.pages(results, run / "figures")
    texts = ["\n".join(text.get_text() for text in figure.texts) for figure in shown]
    plt.close("all")
    return texts


def test_the_slides_continue_the_first_half_as_slides_six_to_ten(tmp_path: Path) -> None:
    texts = _texts(_run(tmp_path, _results(0.9817, -0.0513, -0.0311)))
    total = ms3_slides.FIRST_HALF + ms3_slides.SLIDES
    numbers = range(ms3_slides.FIRST_HALF + 1, total + 1)
    assert len(texts) == ms3_slides.SLIDES
    for number, text in nonempty(list(zip(numbers, texts, strict=True))):
        assert f"{number:02d} / {total:02d}" in text
        assert ms3_slides.BREADCRUMB in text
        assert ms3_slides.PRESENTER in text


def test_every_number_on_a_slide_is_read_from_the_run(tmp_path: Path) -> None:
    for baseline in nonempty((0.9817, 0.8765)):
        run = _run(tmp_path / f"{baseline}", _results(baseline, -0.0513, -0.0311))
        texts = _texts(run)
        assert f"{baseline:.3f}" in texts[1]
        assert "12.3%" in texts[1]
        assert f"{baseline * 2:.3f} vs {baseline:.3f}" in texts[2]


def test_the_weakness_slide_says_whether_the_interval_includes_zero(tmp_path: Path) -> None:
    clear = _texts(_run(tmp_path / "clear", _results(0.9817, -0.0513, -0.0311)))
    spans = _texts(_run(tmp_path / "spans", _results(0.9817, -0.0213, 0.0111)))
    assert "excludes" in clear[2]
    assert "includes" in spans[2]


def test_a_run_missing_a_figure_is_refused(tmp_path: Path) -> None:
    run = _run(tmp_path, _results(0.9817, -0.0513, -0.0311))
    (run / "figures" / "rmse_by_bucket.png").unlink()
    with pytest.raises(SystemExit, match="rmse_by_bucket"):
        ms3_slides.render(run, tmp_path / "out")
