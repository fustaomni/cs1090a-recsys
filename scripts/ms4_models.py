"""Milestone 4's model ladder: every challenger to the ridge bias baseline, fitted at once.

Every model reads the same leakage-safe features, computed from the training window only. Each is
tuned on a time-ordered split of the earlier half of the validation window (the blend half),
refitted on the whole blend half and scored on the later half (the held half), which no model
saw. Each model carries why it was chosen against the baseline, the Milestone 3 failure it
targets, and the clues that explain its error: where the gap to the baseline comes from, whether
it overfits, whether it pulls predictions to the middle, its calibration and the features it uses.
"""

from __future__ import annotations

import importlib
import itertools
import math
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from wrangling import LeakageError, Movie, Rating, User

AGES = (1, 18, 25, 35, 45, 50, 56)
OCCUPATIONS = tuple(range(21))
GENRES = (
    "Action",
    "Adventure",
    "Animation",
    "Children's",
    "Comedy",
    "Crime",
    "Documentary",
    "Drama",
    "Fantasy",
    "Film-Noir",
    "Horror",
    "Musical",
    "Mystery",
    "Romance",
    "Sci-Fi",
    "Thriller",
    "War",
    "Western",
)
NUMERIC = (
    "baseline prediction",
    "user mean",
    "movie mean",
    "log user count",
    "log movie count",
    "new user",
)
# Pseudo-ratings that pull a sparse user's or movie's mean toward the global mean.
PRIOR = 5.0
Array = npt.NDArray[np.float64]
SEED = 0
TUNE_SHARE = 0.75


def _sk(module: str, name: str) -> Any:
    """A scikit-learn or SciPy object by name: they ship no complete types, so none cross here."""
    return getattr(importlib.import_module(module), name)


@dataclass(frozen=True)
class Features:
    """The design matrix for some ratings, every column read from the training window only."""

    names: tuple[str, ...]
    matrix: Array
    targets: Array


def build_features(
    train: Sequence[Rating],
    rows: Sequence[Rating],
    users: Sequence[User],
    movies: Sequence[Movie],
    baseline: Callable[[Rating], float],
) -> Features:
    """Leakage-safe features (T14): a training rating at or after any row is refused."""
    if not rows or not train:
        raise ValueError("features need training ratings and at least one row")
    start = min(r.timestamp for r in rows)
    late = sum(r.timestamp >= start for r in train)
    if late:
        raise LeakageError(f"{late} training rating(s) at or after the first row's time")
    mean = math.fsum(r.rating for r in train) / len(train)
    user_n: Counter[int] = Counter()
    movie_n: Counter[int] = Counter()
    user_sum: defaultdict[int, float] = defaultdict(float)
    movie_sum: defaultdict[int, float] = defaultdict(float)
    for r in train:
        user_n[r.user_id] += 1
        movie_n[r.movie_id] += 1
        user_sum[r.user_id] += r.rating
        movie_sum[r.movie_id] += r.rating
    by_user = {u.user_id: u for u in users}
    by_movie = {m.movie_id: m for m in movies}
    names = (
        *NUMERIC,
        "female",
        *(f"age {a}" for a in AGES),
        *(f"occupation {o}" for o in OCCUPATIONS),
        *(f"genre {g}" for g in GENRES),
    )
    matrix = np.zeros((len(rows), len(names)))
    for i, r in enumerate(rows):
        un, mn = user_n[r.user_id], movie_n[r.movie_id]
        user, movie = by_user.get(r.user_id), by_movie.get(r.movie_id)
        genres = set(movie.genres) if movie is not None else set()
        matrix[i] = [
            baseline(r),
            (user_sum[r.user_id] + PRIOR * mean) / (un + PRIOR),
            (movie_sum[r.movie_id] + PRIOR * mean) / (mn + PRIOR),
            math.log1p(un),
            math.log1p(mn),
            float(un == 0),
            float(user is not None and user.gender == "F"),
            *(float(user is not None and user.age == a) for a in AGES),
            *(float(user is not None and user.occupation == o) for o in OCCUPATIONS),
            *(float(g in genres) for g in GENRES),
        ]
    targets = np.array([float(r.rating) for r in rows])
    return Features(names=names, matrix=matrix, targets=targets)


def variance_components(train: Sequence[Rating]) -> tuple[float, float]:
    """Model 13's penalties from moment estimates of the crossed random-effects variances.

    In a crossed random-effects model the best linear unbiased predictor of each user and movie
    effect is the ridge solution with penalty sigma_e^2 / sigma_u^2 and sigma_e^2 / sigma_m^2, so
    the penalties are estimated from the data instead of tuned on validation.
    """
    ratings = np.array([float(r.rating) for r in train])
    total = float(ratings.var())

    def between(key: Callable[[Rating], int]) -> float:
        groups: defaultdict[int, list[float]] = defaultdict(list)
        for r in train:
            groups[key(r)].append(float(r.rating))
        means = np.array([np.mean(v) for v in groups.values()])
        within = np.array([np.var(v, ddof=1) / len(v) for v in groups.values() if len(v) > 1])
        return max(float(means.var()) - float(within.mean()), 1e-6)

    user_var = between(lambda r: r.user_id)
    movie_var = between(lambda r: r.movie_id)
    error_var = max(total - user_var - movie_var, 1e-6)
    return error_var / user_var, error_var / movie_var


class CumulativeLogit:
    """Model 14: an ordinal regression with a cumulative logit link, read as its expected star."""

    def __init__(self, penalty: float = 1.0) -> None:
        self.penalty = penalty
        self.centre = np.zeros(0)
        self.scale = np.ones(0)
        self.beta = np.zeros(0)
        self.cuts = np.zeros(4)

    @staticmethod
    def _cuts(raw: Array) -> Array:
        return np.cumsum(np.concatenate([raw[:1], np.exp(raw[1:])]))

    def _cdf(self, z: Array, beta: Array, cuts: Array) -> Array:
        eta = z @ beta
        inner = 1.0 / (1.0 + np.exp(-(cuts[None, :] - eta[:, None])))
        ones = np.ones((len(eta), 1))
        return np.hstack([np.zeros((len(eta), 1)), inner, ones])

    def fit(self, x: Array, y: Array) -> CumulativeLogit:
        self.centre, self.scale = x.mean(axis=0), x.std(axis=0) + 1e-9
        z = (x - self.centre) / self.scale
        stars = np.clip(np.rint(y).astype(int), 1, 5) - 1
        rows = np.arange(len(stars))
        width = z.shape[1]

        def loss(theta: Array) -> float:
            cdf = self._cdf(z, theta[:width], self._cuts(theta[width:]))
            prob = cdf[rows, stars + 1] - cdf[rows, stars]
            fit = -float(np.log(np.clip(prob, 1e-12, None)).sum()) / len(stars)
            return fit + self.penalty * float(theta[:width] @ theta[:width]) / len(stars)

        start = np.concatenate([np.zeros(width), [-2.0, 0.0, 0.0, 0.0]])
        found = _sk("scipy.optimize", "minimize")(loss, start, method="L-BFGS-B")
        self.beta, self.cuts = found.x[:width], self._cuts(found.x[width:])
        return self

    def predict(self, x: Array) -> Array:
        cdf = self._cdf((x - self.centre) / self.scale, self.beta, self.cuts)
        probs = np.diff(cdf, axis=1)
        return probs @ np.arange(1.0, 6.0)


@dataclass(frozen=True)
class Candidate:
    """One challenger: how to build it, which columns it reads, and why it was chosen."""

    number: int
    name: str
    why: str
    targets: str
    grid: tuple[dict[str, Any], ...]
    make: Callable[[dict[str, Any]], Any]
    columns: tuple[str, ...] | None = None


def _scaled(estimator: Any) -> Any:
    pipe = _sk("sklearn.pipeline", "make_pipeline")
    return pipe(_sk("sklearn.preprocessing", "StandardScaler")(), estimator)


def _tree(depth: int, leaf: int = 50) -> Any:
    tree = _sk("sklearn.tree", "DecisionTreeRegressor")
    return tree(max_depth=depth, min_samples_leaf=leaf, random_state=SEED)


def candidates() -> tuple[Candidate, ...]:
    """Every challenger, simplest first, each tied to the Milestone 3 failure it targets."""
    linear = _sk("sklearn.linear_model", "LinearRegression")
    ridge = _sk("sklearn.linear_model", "Ridge")
    elastic = _sk("sklearn.linear_model", "ElasticNet")
    poly = _sk("sklearn.preprocessing", "PolynomialFeatures")
    pca = _sk("sklearn.decomposition", "PCA")
    knn = _sk("sklearn.neighbors", "KNeighborsRegressor")
    bagging = _sk("sklearn.ensemble", "BaggingRegressor")
    forest = _sk("sklearn.ensemble", "RandomForestRegressor")
    ada = _sk("sklearn.ensemble", "AdaBoostRegressor")
    boost = _sk("sklearn.ensemble", "HistGradientBoostingRegressor")
    pipe = _sk("sklearn.pipeline", "make_pipeline")
    scaler = _sk("sklearn.preprocessing", "StandardScaler")
    new_user = "new users: the baseline is no better than the movie mean"
    warm = "warm users: additive offsets cannot express taste"
    stars = "rare stars: predictions pulled to the middle"
    return (
        Candidate(
            1,
            "simple linear regression",
            "One strong signal, the movie's shrunk mean, as a floor: is movie quality enough?",
            new_user,
            ({},),
            lambda s: linear(),
            columns=("movie mean",),
        ),
        Candidate(
            2,
            "multiple linear regression",
            "Adds the user signal, history counts, demographics and genres the baseline ignores.",
            new_user,
            ({},),
            lambda s: _scaled(linear()),
        ),
        Candidate(
            3,
            "polynomial regression with interactions",
            "Lets a user's mean matter more as their history grows, an interaction the baseline "
            "cannot express.",
            "light users: early ratings move the bias the wrong way",
            ({},),
            lambda s: pipe(scaler(), poly(degree=2, include_bias=False), linear()),
            columns=NUMERIC,
        ),
        Candidate(
            4,
            "ridge regression",
            "The multiple regression shrunk, so many weak demographic and genre columns cannot "
            "overfit.",
            new_user,
            tuple({"alpha": a} for a in (1.0, 30.0, 300.0)),
            lambda s: _scaled(ridge(alpha=s["alpha"])),
        ),
        Candidate(
            5,
            "lasso and elastic net",
            "Selects the few columns that carry signal and drops the rest.",
            new_user,
            tuple({"alpha": a, "l1_ratio": r} for a in (0.001, 0.01) for r in (1.0, 0.5)),
            lambda s: _scaled(elastic(alpha=s["alpha"], l1_ratio=s["l1_ratio"], random_state=SEED)),
        ),
        Candidate(
            6,
            "k nearest neighbours after PCA",
            "Predicts from similar ratings in a compressed feature space (T4), a local model "
            "with no additive form.",
            warm,
            tuple({"k": k} for k in (50, 200)),
            lambda s: pipe(scaler(), pca(n_components=10, random_state=SEED), knn(s["k"])),
        ),
        Candidate(
            7,
            "decision tree, pruned",
            "Splits users and movies into groups with their own level, capturing thresholds "
            "and interactions.",
            warm,
            tuple({"depth": d} for d in (6, 10)),
            lambda s: _tree(s["depth"]),
        ),
        Candidate(
            8,
            "bagging",
            "Averages trees on resampled data to cut the single tree's variance.",
            warm,
            ({},),
            lambda s: bagging(_tree(10), n_estimators=30, random_state=SEED, n_jobs=-1),
        ),
        Candidate(
            9,
            "random forest",
            "Decorrelates the bagged trees and reports its out-of-bag error (T7).",
            warm,
            ({},),
            lambda s: forest(
                n_estimators=100,
                min_samples_leaf=20,
                max_features=0.33,
                oob_score=True,
                random_state=SEED,
                n_jobs=-1,
            ),
        ),
        Candidate(
            10,
            "AdaBoost",
            "Reweights the ratings earlier trees missed, the rare low stars among them.",
            stars,
            ({},),
            lambda s: ada(_tree(4), n_estimators=50, learning_rate=0.05, random_state=SEED),
        ),
        Candidate(
            11,
            "gradient boosting",
            "Fits each tree to the remaining error, the strongest tabular learner we can tune.",
            warm,
            tuple({"rate": r} for r in (0.05, 0.1)),
            lambda s: boost(learning_rate=s["rate"], max_iter=300, random_state=SEED),
        ),
        Candidate(
            13,
            "crossed random effects",
            "The baseline's penalties estimated from user and movie variances instead of tuned, "
            "a principled shrinkage for sparse users.",
            "light users: early ratings move the bias the wrong way",
            ({},),
            lambda s: None,
        ),
        Candidate(
            14,
            "ordinal regression, cumulative logit",
            "Treats stars as ordered categories, a sensitivity check on reading them as numbers.",
            stars,
            ({},),
            lambda s: CumulativeLogit(),
            columns=(*NUMERIC, "female"),
        ),
    )


def _rmse(pred: Array, y: Array) -> float:
    return float(np.sqrt(np.mean((pred - y) ** 2)))


def _select(features: Features, x: Array, columns: tuple[str, ...] | None) -> Array:
    if columns is None:
        return x
    return x[:, [features.names.index(c) for c in columns]]


@dataclass(frozen=True)
class Fitted:
    """A fitted challenger's predictions on both halves, its setting and its fit time."""

    number: int
    name: str
    setting: dict[str, Any]
    blend: Array
    held: Array
    seconds: float
    model: Any


def fit_candidate(c: Candidate, blend: Features, held: Features) -> Fitted:
    """Tune on a time-ordered split of the blend half (T5), refit on all of it, predict both."""
    started = time.perf_counter()
    xb = _select(blend, blend.matrix, c.columns)
    xh = _select(blend, held.matrix, c.columns)
    yb = blend.targets
    setting = c.grid[0]
    if len(c.grid) > 1:
        cut = int(len(yb) * TUNE_SHARE)
        tried: list[tuple[float, dict[str, Any]]] = []
        for each in c.grid:
            model = c.make(each).fit(xb[:cut], yb[:cut])
            tried.append((_rmse(np.clip(model.predict(xb[cut:]), 1, 5), yb[cut:]), each))
        setting = min(tried, key=lambda t: t[0])[1]
    model = c.make(setting).fit(xb, yb)
    return Fitted(
        number=c.number,
        name=c.name,
        setting=setting,
        blend=np.clip(model.predict(xb), 1, 5),
        held=np.clip(model.predict(xh), 1, 5),
        seconds=time.perf_counter() - started,
        model=model,
    )


def stack(fitted: Sequence[Fitted], blend: Features, held: Features, folds: int = 4) -> Fitted:
    """Model 12: a non-negative linear blend of forward-chained out-of-fold predictions.

    FOLDS RUN FORWARD IN TIME: each fold is predicted by bases fitted only on earlier folds, so
    no base model sees the future of the ratings the blend learns from; the first fold, which
    has no past, is left out of the blend's fit.
    """
    started = time.perf_counter()
    by_name = {f.name: f for f in fitted}
    bases = [c for c in candidates() if c.name in by_name and c.number in (4, 6, 9, 11)]
    n = len(blend.targets)
    edges = np.linspace(0, n, folds + 1).astype(int)
    oof = np.zeros((n, len(bases) + 1))
    oof[:, -1] = blend.matrix[:, 0]
    for j, c in enumerate(bases):
        x = _select(blend, blend.matrix, c.columns)
        for lo, hi in itertools.pairwise(edges[1:]):
            model = c.make(by_name[c.name].setting).fit(x[:lo], blend.targets[:lo])
            oof[lo:hi, j] = model.predict(x[lo:hi])
    meta = _sk("sklearn.linear_model", "LinearRegression")(positive=True)
    meta.fit(oof[edges[1] :], blend.targets[edges[1] :])
    held_in = np.column_stack([*(by_name[c.name].held for c in bases), held.matrix[:, 0]])
    blend_in = np.column_stack([*(by_name[c.name].blend for c in bases), blend.matrix[:, 0]])
    weights = {c.name: float(w) for c, w in zip(bases, meta.coef_[:-1], strict=True)}
    weights["ridge bias baseline"] = float(meta.coef_[-1])
    return Fitted(
        number=12,
        name="stacking",
        setting={"weights": weights},
        blend=np.clip(meta.predict(blend_in), 1, 5),
        held=np.clip(meta.predict(held_in), 1, 5),
        seconds=time.perf_counter() - started,
        model=meta,
    )


def clues(
    pred: Array,
    base: Array,
    y: Array,
    buckets: Sequence[str],
    blend_gap: float,
    base_blend_gap: float,
) -> dict[str, Any]:
    """Why a model's error differs from the baseline's, as numbers (TF question 2)."""
    labels = np.array(buckets)
    contributions: dict[str, dict[str, float]] = {}
    for b in sorted(set(buckets)):
        mask = labels == b
        share = float(mask.mean())
        model_mse = np.mean((pred[mask] - y[mask]) ** 2)
        delta = float(model_mse - np.mean((base[mask] - y[mask]) ** 2))
        contributions[b] = {"share": share, "mse_change": share * delta}
    per_star: dict[str, float] = {}
    for star in range(1, 6):
        mask = y == star
        if mask.any():
            per_star[str(star)] = _rmse(pred[mask], y[mask]) - _rmse(base[mask], y[mask])
    return {
        "rmse": _rmse(pred, y),
        "mae": float(np.mean(np.abs(pred - y))),
        "baseline_rmse": _rmse(base, y),
        "baseline_mae": float(np.mean(np.abs(base - y))),
        "mse_change": float(np.mean((pred - y) ** 2) - np.mean((base - y) ** 2)),
        "bucket_contributions": contributions,
        "star_rmse_change": per_star,
        "overfit_gap": blend_gap,
        "baseline_overfit_gap": base_blend_gap,
        "spread": float(np.std(pred) / np.std(y)),
        "baseline_spread": float(np.std(base) / np.std(y)),
        "calibration_slope": float(np.polyfit(pred, y, 1)[0]),
        "mean_signed_error": float(np.mean(pred - y)),
        "baseline_mean_signed_error": float(np.mean(base - y)),
    }


def explain(name: str, c: dict[str, Any]) -> str:
    """The clues read out as sentences: lower or higher, where, and the likely reasons."""
    d_rmse = c["rmse"] - c["baseline_rmse"]
    d_mae = c["mae"] - c["baseline_mae"]
    word = "lower" if d_rmse < 0 else "higher"
    out = [
        f"{name}: RMSE {c['rmse']:.4f} against the baseline's {c['baseline_rmse']:.4f} "
        f"({d_rmse:+.4f}, {word}); MAE {c['mae']:.4f} against {c['baseline_mae']:.4f} "
        f"({d_mae:+.4f})."
    ]
    parts = c["bucket_contributions"]
    if parts:
        where = max(parts, key=lambda b: abs(parts[b]["mse_change"]))
        out.append(
            f"Most of the change comes from {where} ratings ({parts[where]['share']:.0%} of the "
            f"window), which move the mean squared error by {parts[where]['mse_change']:+.4f}."
        )
    if c["overfit_gap"] - c["baseline_overfit_gap"] > 0.01:
        out.append(
            f"It fits its training half better than the held half by {c['overfit_gap']:.4f} "
            f"RMSE against the baseline's {c['baseline_overfit_gap']:.4f}: it overfits."
        )
    if c["spread"] < c["baseline_spread"] - 0.02:
        out.append(
            f"Its predictions are pulled further to the middle (spread {c['spread']:.2f} of the "
            f"ratings' against the baseline's {c['baseline_spread']:.2f}), costing the rare stars."
        )
    elif c["spread"] > c["baseline_spread"] + 0.02:
        out.append(
            f"It spreads its predictions wider than the baseline ({c['spread']:.2f} against "
            f"{c['baseline_spread']:.2f}), which pays off only if the extremes are right."
        )
    slope = c["calibration_slope"]
    if slope < 0.9:
        out.append(f"Calibration slope {slope:.2f} below one: its predictions are too extreme.")
    elif slope > 1.1:
        out.append(f"Calibration slope {slope:.2f} above one: its predictions are too timid.")
    out.append(
        f"Mean signed error {c['mean_signed_error']:+.3f} against the baseline's "
        f"{c['baseline_mean_signed_error']:+.3f} stars (above zero over-predicts, below "
        "under-predicts; paired with RMSE and MAE, since errors of both signs cancel)."
    )
    stars = c["star_rmse_change"]
    if stars:
        worst = max(stars, key=lambda s: stars[s])
        out.append(f"Its worst star relative to the baseline is {worst} ({stars[worst]:+.3f}).")
    return " ".join(out)


def correlated_groups(
    matrix: Array, names: Sequence[str], threshold: float = 0.3
) -> tuple[tuple[int, ...], ...]:
    """Columns clustered on their Spearman correlations, so near-duplicates are permuted together.

    The distance between two columns is 1 - |rho|; average-linkage clustering cut at the
    threshold joins columns whose average |rho| is at least 1 - threshold (0.7 by default). A
    constant column correlates with nothing and stays alone.
    """
    stats = importlib.import_module("scipy.stats")
    hierarchy = importlib.import_module("scipy.cluster.hierarchy")
    distance = importlib.import_module("scipy.spatial.distance")
    if matrix.shape[1] != len(names):
        raise ValueError(f"{matrix.shape[1]} columns but {len(names)} names")
    varying = [j for j in range(matrix.shape[1]) if np.ptp(matrix[:, j]) > 0]
    alone = [(j,) for j in range(matrix.shape[1]) if j not in varying]
    if len(varying) < 2:
        return tuple(sorted([*alone, *((j,) for j in varying)]))
    rho = np.atleast_2d(stats.spearmanr(matrix[:, varying]).statistic)
    rho = (rho + rho.T) / 2
    np.fill_diagonal(rho, 1.0)
    condensed = distance.squareform(1 - np.abs(rho), checks=False)
    labels = hierarchy.fcluster(
        hierarchy.linkage(condensed, "average"), threshold, criterion="distance"
    )
    groups: dict[int, list[int]] = defaultdict(list)
    for position, label in enumerate(labels):
        groups[int(label)].append(varying[position])
    return tuple(sorted([*(tuple(g) for g in groups.values()), *alone]))


def grouped_importance(
    model: Any,
    matrix: Array,
    y: Array,
    names: Sequence[str],
    groups: Sequence[Sequence[int]],
    repeats: int = 3,
    seed: int = SEED,
) -> list[dict[str, Any]]:
    """Each group's rise in held RMSE when its columns are shuffled together, largest first."""
    rng = np.random.default_rng(seed)
    reference = _rmse(np.clip(model.predict(matrix), 1, 5), y)
    found: list[dict[str, Any]] = []
    for group in groups:
        columns = list(group)
        rises = []
        for _ in range(repeats):
            shuffled = matrix.copy()
            shuffled[:, columns] = matrix[rng.permutation(len(y))][:, columns]
            rises.append(_rmse(np.clip(model.predict(shuffled), 1, 5), y) - reference)
        found.append({"features": [names[j] for j in columns], "rmse_rise": float(np.mean(rises))})
    return sorted(found, key=lambda d: -d["rmse_rise"])


class ReadOnce:
    """The test window, handed out once: Milestone 3 promised it is read a single time."""

    def __init__(self, rows: Sequence[Rating]) -> None:
        self._rows = tuple(rows)
        self._read = False

    def read(self) -> tuple[Rating, ...]:
        """The test ratings; a second read is refused."""
        if self._read:
            raise RuntimeError("the test window was already read once")
        self._read = True
        return self._rows


def freeze_history(
    train: Sequence[Rating], validation: Sequence[Rating], test_start: int
) -> tuple[Rating, ...]:
    """Every rating before the test cut, training and validation together, for the final refit.

    A rating at or after the test cut is refused (LeakageError): the refit may not see the test.
    """
    history = (*train, *validation)
    late = sum(r.timestamp >= test_start for r in history)
    if late:
        raise LeakageError(f"{late} rating(s) at or after the test cut in the refit history")
    return history
