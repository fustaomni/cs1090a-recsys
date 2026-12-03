# tests/test_milestone3.py
"""Milestone 3's exploration, baseline and scoring, proven on ratings each test writes (A.370)."""

from __future__ import annotations

import math

import pytest

import milestone3
from nonvacuous import nonempty
from wrangling import Movie, Rating, User

TRAIN = (
    Rating(1, 10, 5, 100),
    Rating(1, 20, 3, 110),
    Rating(2, 10, 4, 120),
    Rating(2, 30, 1, 130),
    Rating(3, 20, 2, 140),
    Rating(3, 30, 2, 150),
    Rating(3, 10, 5, 160),
)


def _gradient(model: milestone3.Biases, train: tuple[Rating, ...]) -> list[float]:
    """Each offset's partial derivative of the ridge objective, zero at its minimiser."""
    residual = {
        r: r.rating - model.mu - model.user[r.user_id] - model.movie[r.movie_id] for r in train
    }
    grads = [
        -2 * sum(e for r, e in residual.items() if r.user_id == u) + 2 * model.lam_user * b
        for u, b in model.user.items()
    ]
    grads += [
        -2 * sum(e for r, e in residual.items() if r.movie_id == m) + 2 * model.lam_movie * b
        for m, b in model.movie.items()
    ]
    return grads


def test_the_bias_fit_reaches_the_ridge_minimiser() -> None:
    model = milestone3.fit_biases(TRAIN, lam_user=1.0, lam_movie=2.0, sweeps=200)
    assert len(_gradient(model, TRAIN)) == 6
    assert max(abs(g) for g in _gradient(model, TRAIN)) < 1e-6


def test_more_sweeps_never_raise_the_penalised_loss() -> None:
    losses = [
        milestone3.penalised_loss(milestone3.fit_biases(TRAIN, 1.0, 1.0, sweeps=n), TRAIN)
        for n in (1, 2, 5, 50)
    ]
    assert losses == sorted(losses, reverse=True)
    assert losses[0] > losses[-1]


def test_a_huge_penalty_shrinks_every_offset_to_the_mean() -> None:
    model = milestone3.fit_biases(TRAIN, lam_user=1e9, lam_movie=1e9)
    mu = sum(r.rating for r in TRAIN) / len(TRAIN)
    assert model.predict(Rating(1, 10, 0, 0)) == pytest.approx(mu, abs=1e-6)


def test_an_unseen_user_is_predicted_by_the_mean_and_the_movie_offset() -> None:
    model = milestone3.fit_biases(TRAIN, 1.0, 1.0)
    expected = milestone3.clip(model.mu + model.movie[10])
    assert model.predict(Rating(99, 10, 0, 0)) == pytest.approx(expected)


def test_a_prediction_stays_on_the_star_scale() -> None:
    model = milestone3.Biases(4.5, {1: 3.0}, {10: 3.0}, 0.0, 0.0)
    assert model.predict(Rating(1, 10, 0, 0)) == 5.0
    assert milestone3.clip(-3.0) == 1.0


def test_a_model_is_never_fitted_on_no_ratings() -> None:
    with pytest.raises(ValueError, match="no ratings"):
        milestone3.fit_biases((), 1.0, 1.0)
    with pytest.raises(ValueError, match="no ratings"):
        milestone3.global_mean(())


def test_a_negative_penalty_is_refused() -> None:
    with pytest.raises(ValueError, match="negative"):
        milestone3.fit_biases(TRAIN, -1.0, 1.0)


def test_the_mean_models_fall_back_to_the_global_mean() -> None:
    mu = sum(r.rating for r in TRAIN) / len(TRAIN)
    assert milestone3.user_mean(TRAIN)(Rating(1, 99, 0, 0)) == pytest.approx(4.0)
    assert milestone3.user_mean(TRAIN)(Rating(99, 10, 0, 0)) == pytest.approx(mu)
    assert milestone3.movie_mean(TRAIN)(Rating(5, 30, 0, 0)) == pytest.approx(1.5)
    assert milestone3.movie_mean(TRAIN)(Rating(5, 99, 0, 0)) == pytest.approx(mu)


def test_each_window_rating_is_scored_in_exactly_one_bucket() -> None:
    window = (
        Rating(1, 10, 4, 200),
        Rating(9, 10, 4, 201),
        Rating(1, 99, 4, 202),
        Rating(9, 99, 4, 203),
    )
    scored = milestone3.score(lambda _r: 3.0, window, TRAIN)
    counts = {name: scored["buckets"][name]["ratings"] for name in milestone3.BUCKETS}
    assert counts == {"warm": 1.0, "new-user": 1.0, "new-movie": 1.0, "both-new": 1.0}
    assert scored["overall"]["rmse"] == pytest.approx(1.0)
    assert scored["overall"]["mae"] == pytest.approx(1.0)


def test_an_empty_bucket_reports_no_error() -> None:
    scored = milestone3.score(lambda _r: 3.0, (Rating(1, 10, 5, 200),), TRAIN)
    assert scored["buckets"]["both-new"] == {"ratings": 0.0, "rmse": None, "mae": None}
    assert scored["overall"]["rmse"] == pytest.approx(2.0)


def test_tuning_keeps_the_penalties_with_the_lowest_validation_error() -> None:
    validation = (Rating(1, 30, 2, 200), Rating(2, 20, 4, 210), Rating(3, 10, 5, 220))
    grid = [(0.0, 0.0), (5.0, 5.0), (1e6, 1e6)]
    best, tried = milestone3.tune_biases(TRAIN, validation, grid)
    assert [(t["lam_user"], t["lam_movie"]) for t in tried] == grid
    lowest = min(tried, key=lambda t: t["rmse"])
    assert (best.lam_user, best.lam_movie) == (lowest["lam_user"], lowest["lam_movie"])


def test_an_empty_grid_or_window_is_refused() -> None:
    with pytest.raises(ValueError, match="grid"):
        milestone3.tune_biases(TRAIN, TRAIN, [])
    with pytest.raises(ValueError, match="window"):
        milestone3.score(lambda _r: 3.0, (), TRAIN)


def test_the_exploration_counts_every_rating() -> None:
    assert milestone3.per_item_counts(TRAIN, "user") == [3, 2, 2]
    assert milestone3.per_item_counts(TRAIN, "movie") == [3, 2, 2]
    assert sum(milestone3.ratings_per_month(TRAIN).values()) == len(TRAIN)
    pairs = milestone3.movie_count_and_mean(TRAIN)
    assert pairs == [(3, pytest.approx(14 / 3)), (2, 2.5), (2, 1.5)]
    with pytest.raises(ValueError, match="key"):
        milestone3.per_item_counts(TRAIN, "genre")


def test_a_movie_with_several_genres_counts_in_each() -> None:
    movies = (Movie(10, "A", ("Drama", "Comedy")), Movie(20, "B", ("Drama",)))
    stats = milestone3.genre_stats(TRAIN, movies)
    assert stats["Drama"]["ratings"] == 5.0
    assert stats["Comedy"]["ratings"] == 3.0
    assert list(stats) == ["Drama", "Comedy"]


def test_group_means_follow_the_user_attribute() -> None:
    users = (
        User(1, "F", 1, 10, "02138"),
        User(2, "M", 25, 3, "02139"),
        User(3, "M", 25, 3, "02140"),
    )
    by_gender = milestone3.group_means(TRAIN, users, "gender")
    assert by_gender["F"] == {"ratings": 2.0, "mean": 4.0}
    assert by_gender["M"]["ratings"] == 5.0
    with pytest.raises(ValueError, match="attribute"):
        milestone3.group_means(TRAIN, users, "zip_code")


def test_the_spread_of_movie_means_is_grouped_by_count() -> None:
    groups = milestone3.mean_spread_by_count([(1, 1.0), (1, 5.0), (10, 3.0)], [1, 5])
    assert groups[0] == {"from": 1.0, "to": 4.0, "movies": 2.0, "sd_of_means": 2.0}
    assert groups[1]["to"] is None
    assert groups[1]["sd_of_means"] == 0.0


def test_error_by_history_groups_users_by_training_ratings() -> None:
    window = (Rating(3, 20, 4, 200), Rating(9, 20, 4, 201))
    rows = milestone3.error_by_history(lambda _r: 3.0, window, TRAIN, [0, 1, 3])
    assert [row["from"] for row in rows] == [0.0, 3.0]
    assert all(math.isclose(row["rmse"], 1.0) for row in nonempty(rows))


def test_the_error_per_star_and_its_macro_averages() -> None:
    window = (Rating(1, 10, 1, 200), Rating(1, 20, 5, 201), Rating(2, 10, 5, 202))
    scored = milestone3.score(lambda _r: 4.0, window, TRAIN)
    assert set(scored["per_star"]) == {"1", "5"}
    assert scored["per_star"]["1"]["rmse"] == pytest.approx(3.0)
    assert scored["per_star"]["5"]["ratings"] == 2.0
    assert scored["macro_star"]["rmse"] == pytest.approx(2.0)
    assert scored["macro_star"]["mae"] == pytest.approx(2.0)
    assert scored["macro_user"]["rmse"] == pytest.approx((math.sqrt(5) + 1) / 2)
    assert scored["overall"]["rmse"] == pytest.approx(math.sqrt(11 / 3))


def test_a_macro_average_of_no_groups_reports_no_error() -> None:
    assert milestone3.macro([]) == {"groups": 0.0, "rmse": None, "mae": None}


def test_the_bootstrap_interval_holds_the_paired_difference() -> None:
    window = tuple(Rating(u, 10, 1 + (u + m) % 5, 200 + m) for u in range(1, 9) for m in range(4))
    found = milestone3.bootstrap_difference(lambda _r: 3.0, lambda _r: 4.0, window, draws=300)
    errors = [(3.0 - r.rating, 4.0 - r.rating) for r in window]
    first = math.sqrt(sum(a * a for a, _ in errors) / len(errors))
    second = math.sqrt(sum(b * b for _, b in errors) / len(errors))
    assert found["difference"] == pytest.approx(first - second)
    assert found["low"] <= found["difference"] <= found["high"]
    assert (found["users"], found["draws"]) == (8.0, 300.0)
    again = milestone3.bootstrap_difference(lambda _r: 3.0, lambda _r: 4.0, window, draws=300)
    assert again == found


def test_a_bootstrap_is_refused_on_no_ratings_or_no_draws() -> None:
    with pytest.raises(ValueError, match="window"):
        milestone3.bootstrap_difference(lambda _r: 3.0, lambda _r: 4.0, ())
    with pytest.raises(ValueError, match="draw"):
        milestone3.bootstrap_difference(lambda _r: 3.0, lambda _r: 4.0, TRAIN, draws=0)
