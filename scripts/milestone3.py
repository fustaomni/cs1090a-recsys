# scripts/milestone3.py
"""Milestone 3's exploration, baseline and evaluation as pure functions (A.370).

The Milestone 3 notebook only calls these. Every statistic is computed from the ratings it is
given and writes nothing. The baseline is ridge regression on one-hot user and movie indicators:
a rating is predicted as the training mean plus a user offset plus a movie offset, each offset
shrunk toward zero by its own penalty. Its exact minimiser is found by alternating closed-form
ridge updates, since the squared loss with two penalties is a convex quadratic. The penalties are
tuned on the validation window only, and every model is scored overall and in each history
bucket, warm, new user, new movie and both new, as the evaluation protocol declares.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import numpy as np

from wrangling import HIGHEST, LOWEST, Movie, Rating, User

BUCKETS = ("warm", "new-user", "new-movie", "both-new")
Predictor = Callable[[Rating], float]


def clip(value: float) -> float:
    """A prediction kept on the 1 to 5 star scale, since no rating falls outside it."""
    return min(float(HIGHEST), max(float(LOWEST), value))


def month(stamp: int) -> str:
    """A Unix time as its UTC calendar month, YYYY-MM."""
    return datetime.fromtimestamp(stamp, UTC).strftime("%Y-%m")


def ratings_per_month(ratings: Iterable[Rating]) -> dict[str, int]:
    """How many ratings were made in each UTC month, in calendar order."""
    counts = Counter(month(r.timestamp) for r in ratings)
    return dict(sorted(counts.items()))


def per_item_counts(ratings: Iterable[Rating], key: str) -> list[int]:
    """How many ratings each user (key 'user') or each movie (key 'movie') has, largest first."""
    if key not in ("user", "movie"):
        raise ValueError(f"key must be 'user' or 'movie', not {key!r}")
    field = "user_id" if key == "user" else "movie_id"
    counts = Counter(getattr(r, field) for r in ratings)
    return sorted(counts.values(), reverse=True)


def movie_count_and_mean(ratings: Iterable[Rating]) -> list[tuple[int, float]]:
    """Each movie's number of ratings and its mean rating."""
    sums: dict[int, int] = defaultdict(int)
    counts: dict[int, int] = defaultdict(int)
    for r in ratings:
        sums[r.movie_id] += r.rating
        counts[r.movie_id] += 1
    return [(counts[m], sums[m] / counts[m]) for m in sorted(counts)]


def mean_spread_by_count(
    pairs: Sequence[tuple[int, float]], edges: Sequence[int]
) -> list[dict[str, float | None]]:
    """Movies grouped by rating count: per group its movies and the spread of their means.

    A group runs from one edge up to the next; the last group has no upper bound. A wide spread
    among movies with few ratings is the noise a shrinkage penalty is meant to damp.
    """
    groups: list[dict[str, float | None]] = []
    for low, high in zip(edges, [*edges[1:], math.inf], strict=True):
        means = [mean for count, mean in pairs if low <= count < high]
        if not means:
            continue
        centre = sum(means) / len(means)
        spread = math.sqrt(sum((m - centre) ** 2 for m in means) / len(means))
        upper = None if math.isinf(high) else float(high - 1)
        groups.append(
            {"from": float(low), "to": upper, "movies": float(len(means)), "sd_of_means": spread}
        )
    return groups


def genre_stats(ratings: Iterable[Rating], movies: Iterable[Movie]) -> dict[str, dict[str, float]]:
    """Per genre: how many ratings its movies received and their mean, largest genre first.

    A movie with several genres counts once in each, so the counts sum to more than the ratings.
    """
    genres = {m.movie_id: m.genres for m in movies}
    sums: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for r in ratings:
        for genre in genres.get(r.movie_id, ()):
            sums[genre] += r.rating
            counts[genre] += 1
    order = sorted(counts, key=lambda g: (-counts[g], g))
    return {g: {"ratings": float(counts[g]), "mean": sums[g] / counts[g]} for g in order}


def group_means(
    ratings: Iterable[Rating], users: Iterable[User], attribute: str
) -> dict[str, dict[str, float]]:
    """Mean rating and count per value of one user attribute: gender, age or occupation."""
    if attribute not in ("gender", "age", "occupation"):
        raise ValueError(f"attribute must be gender, age or occupation, not {attribute!r}")
    value = {u.user_id: str(getattr(u, attribute)) for u in users}
    sums: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for r in ratings:
        if r.user_id in value:
            sums[value[r.user_id]] += r.rating
            counts[value[r.user_id]] += 1
    return {k: {"ratings": float(counts[k]), "mean": sums[k] / counts[k]} for k in sorted(counts)}


def user_means(ratings: Iterable[Rating]) -> list[float]:
    """Each user's mean rating, the spread a user offset has to capture."""
    sums: dict[int, int] = defaultdict(int)
    counts: dict[int, int] = defaultdict(int)
    for r in ratings:
        sums[r.user_id] += r.rating
        counts[r.user_id] += 1
    return [sums[u] / counts[u] for u in sorted(counts)]


def bucket(rating: Rating, users: set[int], movies: set[int]) -> str:
    """A rating's bucket by whether its user and its movie have any training rating."""
    user_seen, movie_seen = rating.user_id in users, rating.movie_id in movies
    if user_seen and movie_seen:
        return "warm"
    if movie_seen:
        return "new-user"
    if user_seen:
        return "new-movie"
    return "both-new"


def global_mean(train: Sequence[Rating]) -> Predictor:
    """The mean model: every rating predicted as the training ratings' mean."""
    if not train:
        raise ValueError("a model is never fitted on no ratings")
    mu = sum(r.rating for r in train) / len(train)
    return lambda _r: mu


def _key_mean(train: Sequence[Rating], field: str) -> Predictor:
    mu = global_mean(train)(train[0])
    sums: dict[int, int] = defaultdict(int)
    counts: dict[int, int] = defaultdict(int)
    for r in train:
        sums[getattr(r, field)] += r.rating
        counts[getattr(r, field)] += 1
    means = {k: sums[k] / counts[k] for k in counts}
    return lambda r: means.get(getattr(r, field), mu)


def user_mean(train: Sequence[Rating]) -> Predictor:
    """Each user's training mean; a user with no training rating gets the global mean."""
    return _key_mean(train, "user_id")


def movie_mean(train: Sequence[Rating]) -> Predictor:
    """Each movie's training mean; a movie with no training rating gets the global mean."""
    return _key_mean(train, "movie_id")


@dataclass(frozen=True)
class Biases:
    """A fitted ridge bias model: the mean, the user and movie offsets and both penalties."""

    mu: float
    user: dict[int, float]
    movie: dict[int, float]
    lam_user: float
    lam_movie: float

    def predict(self, rating: Rating) -> float:
        """The mean plus the user's and the movie's offsets, zero for one never seen, clipped."""
        user = self.user.get(rating.user_id, 0.0)
        return clip(self.mu + user + self.movie.get(rating.movie_id, 0.0))


def fit_biases(
    train: Sequence[Rating], lam_user: float, lam_movie: float, sweeps: int = 15
) -> Biases:
    """Ridge regression on user and movie indicators, by alternating exact block updates.

    Each sweep sets every movie offset to its closed-form ridge solution given the user
    offsets, then every user offset given the movie offsets. Each update lowers the convex
    penalised squared loss, so the sweeps approach its unique minimiser.
    """
    if not train:
        raise ValueError("a model is never fitted on no ratings")
    if lam_user < 0 or lam_movie < 0:
        raise ValueError("a ridge penalty is never negative")
    mu = sum(r.rating for r in train) / len(train)
    user: dict[int, float] = defaultdict(float)
    movie: dict[int, float] = defaultdict(float)
    for _ in range(sweeps):
        sums: dict[int, float] = defaultdict(float)
        counts: dict[int, int] = defaultdict(int)
        for r in train:
            sums[r.movie_id] += r.rating - mu - user[r.user_id]
            counts[r.movie_id] += 1
        movie = defaultdict(float, {m: sums[m] / (lam_movie + counts[m]) for m in counts})
        sums = defaultdict(float)
        counts = defaultdict(int)
        for r in train:
            sums[r.user_id] += r.rating - mu - movie[r.movie_id]
            counts[r.user_id] += 1
        user = defaultdict(float, {u: sums[u] / (lam_user + counts[u]) for u in counts})
    return Biases(mu, dict(user), dict(movie), lam_user, lam_movie)


def penalised_loss(model: Biases, train: Sequence[Rating]) -> float:
    """The ridge objective the fit minimises, before clipping: squared error plus both penalties."""
    error = sum(
        (r.rating - model.mu - model.user.get(r.user_id, 0.0) - model.movie.get(r.movie_id, 0.0))
        ** 2
        for r in train
    )
    users = sum(v * v for v in model.user.values())
    movies = sum(v * v for v in model.movie.values())
    return error + model.lam_user * users + model.lam_movie * movies


def score(
    predict: Predictor, window: Sequence[Rating], history: Sequence[Rating]
) -> dict[str, Any]:
    """RMSE and MAE of predictions on a window, overall and in each history bucket.

    The bucket is set by the history the model was fitted on, so a rating whose user or movie
    first appears in the window is scored as cold start. An empty bucket reports no error.
    """
    if not window:
        raise ValueError("a window holds no rating to score")
    users = {r.user_id for r in history}
    movies = {r.movie_id for r in history}
    errors: dict[str, list[float]] = {name: [] for name in BUCKETS}
    by_star: dict[int, list[float]] = defaultdict(list)
    by_user: dict[int, list[float]] = defaultdict(list)
    for r in window:
        error = predict(r) - r.rating
        errors[bucket(r, users, movies)].append(error)
        by_star[r.rating].append(error)
        by_user[r.user_id].append(error)
    every = [e for name in BUCKETS for e in errors[name]]

    def summary(values: list[float]) -> dict[str, float | None]:
        if not values:
            return {"ratings": 0.0, "rmse": None, "mae": None}
        return {
            "ratings": float(len(values)),
            "rmse": math.sqrt(sum(e * e for e in values) / len(values)),
            "mae": sum(abs(e) for e in values) / len(values),
        }

    # MILESTONE 2 FIXED THE ERROR PER STAR (A.373): 1-star is 5.6% of ratings, so each star's
    # error and their unweighted mean are reported, and the per-user mean beside them.
    stars = {str(star): summary(by_star[star]) for star in sorted(by_star)}
    return {
        "overall": summary(every),
        "buckets": {name: summary(errors[name]) for name in BUCKETS},
        "per_star": stars,
        "macro_star": macro(list(stars.values())),
        "macro_user": macro([summary(values) for values in by_user.values()]),
    }


def tune_biases(
    train: Sequence[Rating],
    validation: Sequence[Rating],
    grid: Sequence[tuple[float, float]],
) -> tuple[Biases, list[dict[str, float]]]:
    """Fit one bias model per pair of penalties on train; keep the lowest validation RMSE.

    Only the validation window judges the penalties, so the test window stays unread.
    """
    if not grid:
        raise ValueError("a tuning grid holds at least one pair of penalties")
    tried = []
    best: tuple[float, Biases] | None = None
    for lam_user, lam_movie in grid:
        model = fit_biases(train, lam_user, lam_movie)
        rmse = score(model.predict, validation, train)["overall"]["rmse"]
        tried.append({"lam_user": lam_user, "lam_movie": lam_movie, "rmse": rmse})
        if best is None or rmse < best[0]:
            best = (rmse, model)
    if best is None:
        raise ValueError("no penalty pair produced a model")
    return best[1], tried


def error_by_history(
    predict: Predictor, window: Sequence[Rating], history: Sequence[Rating], edges: Sequence[int]
) -> list[dict[str, float]]:
    """RMSE on a window's ratings grouped by how many training ratings their user has.

    A group runs from one edge up to the next, the last without an upper bound; a user with no
    training rating falls in the group starting at zero.
    """
    seen = Counter(r.user_id for r in history)
    rows = []
    for low, high in zip(edges, [*edges[1:], math.inf], strict=True):
        errors = [predict(r) - r.rating for r in window if low <= seen.get(r.user_id, 0) < high]
        if errors:
            rmse = math.sqrt(sum(e * e for e in errors) / len(errors))
            rows.append({"from": float(low), "ratings": float(len(errors)), "rmse": rmse})
    return rows


def macro(rows: Sequence[dict[str, float | None]]) -> dict[str, float | None]:
    """The unweighted mean of each group's RMSE and MAE, so a small group counts as much.

    Macro-averaged over the stars, it is the imbalance-robust error of ordinal evaluation
    (Baccianella et al., 2009); over users, each user counts once however many ratings they have.
    """
    rmse: list[float] = []
    mae: list[float] = []
    for row in rows:
        root, absolute = row["rmse"], row["mae"]
        if root is not None and absolute is not None:
            rmse.append(root)
            mae.append(absolute)
    if not rmse:
        return {"groups": 0.0, "rmse": None, "mae": None}
    count = len(rmse)
    return {"groups": float(count), "rmse": sum(rmse) / count, "mae": sum(mae) / count}


def bootstrap_difference(
    first: Predictor,
    second: Predictor,
    window: Sequence[Rating],
    draws: int = 1000,
    seed: int = 0,
) -> dict[str, float]:
    """RMSE of first minus RMSE of second on a window, with a 95% user-clustered interval.

    A user's ratings are not independent, so users, not ratings, are drawn with replacement, and
    both RMSEs of a draw are computed on the same drawn users: a paired bootstrap. A negative
    difference means the first model's error is lower. The draws are seeded, so a run repeats.
    """
    if not window:
        raise ValueError("a window holds no rating to score")
    if draws < 1:
        raise ValueError("a bootstrap makes at least one draw")
    sums: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in window:
        row = sums[r.user_id]
        row[0] += (first(r) - r.rating) ** 2
        row[1] += (second(r) - r.rating) ** 2
        row[2] += 1.0
    # One row per user: each model's summed squared error, then the user's rating count.
    table = np.array(list(sums.values()))
    picks = np.random.default_rng(seed).integers(0, len(table), size=(draws, len(table)))
    totals = table[picks].sum(axis=1)
    spread = np.sqrt(totals[:, 0] / totals[:, 2]) - np.sqrt(totals[:, 1] / totals[:, 2])
    whole = table.sum(axis=0)
    low, high = np.quantile(spread, [0.025, 0.975])
    return {
        "difference": float(np.sqrt(whole[0] / whole[2]) - np.sqrt(whole[1] / whole[2])),
        "low": float(low),
        "high": float(high),
        "users": float(len(table)),
        "draws": float(draws),
    }
