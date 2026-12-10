"""Milestone 4's model ladder answers the TF's two questions from leakage-safe features."""

from __future__ import annotations

import numpy as np
import pytest

import ms4_models
from nonvacuous import nonempty
from wrangling import LeakageError, Movie, Rating, User


def _data() -> tuple[list[Rating], list[Rating], list[User], list[Movie]]:
    rng = np.random.default_rng(0)
    users = [User(u, "F" if u % 2 else "M", 25, u % 21, "02138") for u in range(40)]
    movies = [Movie(m, f"Movie {m}", ("Drama",) if m % 2 else ("Comedy",)) for m in range(30)]
    user_bias = rng.normal(0, 0.5, 40)
    movie_bias = rng.normal(0, 0.5, 30)
    ratings = []
    stamp = 0
    for u in range(40):
        for m in rng.choice(30, size=12, replace=False):
            stamp += 1
            value = 3.5 + user_bias[u] + movie_bias[m] + rng.normal(0, 0.7)
            ratings.append(Rating(u, int(m), int(np.clip(np.rint(value), 1, 5)), stamp))
    ratings.sort(key=lambda r: (r.user_id * 7 + r.movie_id * 13) % 101)
    ratings = [Rating(r.user_id, r.movie_id, r.rating, i) for i, r in enumerate(ratings)]
    cut = int(len(ratings) * 0.7)
    return ratings[:cut], ratings[cut:], users, movies


def _mean(train: list[Rating]) -> float:
    return sum(r.rating for r in train) / len(train)


def test_features_read_only_the_training_window() -> None:
    train, rows, users, movies = _data()
    mean = _mean(train)
    built = ms4_models.build_features(train, rows, users, movies, lambda r: mean)
    assert built.matrix.shape == (len(rows), len(built.names)), built.matrix.shape
    assert built.names[0] == "baseline prediction", built.names[:3]
    with pytest.raises(LeakageError, match="training rating"):
        ms4_models.build_features(train + rows[:1], rows, users, movies, lambda r: mean)


def test_crossed_random_effects_estimate_positive_penalties() -> None:
    train, _, _, _ = _data()
    lam_user, lam_movie = ms4_models.variance_components(train)
    assert lam_user > 0 and lam_movie > 0, (lam_user, lam_movie)


def test_every_candidate_states_why_it_was_chosen() -> None:
    chosen = ms4_models.candidates()
    numbers = sorted(c.number for c in chosen)
    assert numbers == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14], numbers
    assert all(c.why and c.targets for c in nonempty(chosen)), "a candidate does not say why"


def test_the_ladder_fits_and_stacks_on_the_blend_half_only() -> None:
    train, rows, users, movies = _data()
    mean = _mean(train)
    half = len(rows) // 2
    blend = ms4_models.build_features(train, rows[:half], users, movies, lambda r: mean)
    held = ms4_models.build_features(train, rows[half:], users, movies, lambda r: mean)
    fitted = [
        ms4_models.fit_candidate(c, blend, held)
        for c in ms4_models.candidates()
        if c.number in (1, 4, 9, 11, 14)
    ]
    stacked = ms4_models.stack(fitted, blend, held)
    for each in [*fitted, stacked]:
        assert each.held.shape == (len(rows) - half,), each.name
        assert each.held.min() >= 1 and each.held.max() <= 5, each.name
    assert all(w >= 0 for w in nonempty(stacked.setting["weights"].values())), stacked.setting


def test_the_clues_decompose_the_gap_and_read_as_sentences() -> None:
    y = np.array([1.0, 2.0, 4.0, 5.0, 3.0, 4.0])
    base = np.full(6, 3.5)
    pred = np.array([2.0, 2.5, 4.0, 4.5, 3.0, 4.0])
    buckets = ["warm", "warm", "new-user", "new-user", "warm", "new-user"]
    found = ms4_models.clues(pred, base, y, buckets, 0.05, 0.01)
    total = sum(p["mse_change"] for p in found["bucket_contributions"].values())
    assert abs(total - found["mse_change"]) < 1e-9, (total, found["mse_change"])
    text = ms4_models.explain("a model", found)
    assert "lower" in text and "overfits" in text, text
