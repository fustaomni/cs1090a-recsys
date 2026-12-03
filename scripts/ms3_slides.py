# scripts/ms3_slides.py
"""ms3:slides -- the Milestone 3 presentation, rendered from one notebook run (A.372).

Every number on a slide is read from the results.json that ms3:execute wrote, and every chart is
a figure that run saved, so the slides cannot disagree with the notebook. Each slide makes one
point, carries its number and its presenter, and is a 16:9 page of one PDF.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol, cast

import matplotlib

import evaluation_protocol

matplotlib.use("Agg")

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

MEMBERS = ("Thanh Phong Le", "Myra Puruganan", "Sandra Palomo")
TITLE = "Predicting later movie ratings from earlier ones"
SIZE = (13.333, 7.5)
INK = "#1F2A44"
ACCENT = "#A51C30"


def _page(number: int, title: str, presenter: str) -> Figure:
    """A blank numbered slide with its title and presenter."""
    fig = plt.figure(figsize=SIZE)
    fig.text(0.04, 0.92, title, fontsize=28, weight="bold", color=INK)
    fig.add_artist(Line2D([0.04, 0.96], [0.895, 0.895], color=ACCENT, linewidth=2))
    fig.text(0.96, 0.03, str(number), fontsize=16, ha="right", color=INK)
    fig.text(0.04, 0.03, f"Presenter: {presenter}", fontsize=13, color="#555555")
    return fig


def _bullets(fig: Figure, lines: Sequence[str], left: float, top: float, size: int = 19) -> None:
    """One line per entry; an entry starting with spaces continues the bullet above it."""
    for i, line in enumerate(lines):
        text = f"   {line.strip()}" if line.startswith(" ") else f"• {line}"
        fig.text(left, top - i * 0.075, text, fontsize=size, color=INK)


def _image(fig: Figure, path: Path, box: tuple[float, float, float, float]) -> None:
    ax = fig.add_axes(box)
    ax.imshow(mpimg.imread(path))
    ax.axis("off")


def _split() -> str:
    """The evaluation protocol's two quantile cuts, as the slides state them."""
    split = evaluation_protocol.load(evaluation_protocol.PROTOCOL).split
    return f"{split.validation_quantile} / {split.test_quantile}"


class _Pages(Protocol):
    """The one PdfPages method this module calls, typed, since backend_pdf ships no annotations."""

    def savefig(self, figure: Figure) -> None: ...


def _emit(pdf: PdfPages, fig: Figure) -> None:
    cast("_Pages", pdf).savefig(fig)
    plt.close(fig)


def render(run: Path, out: Path) -> Path:
    """Render the slides from a run folder holding results.json and figures/ into out."""
    results: dict[str, Any] = json.loads((run / "results.json").read_text(encoding="utf-8"))
    figures = run / "figures"
    missing = [
        f["name"] for f in results["figures"] if not (figures / f"{f['name']}.png").is_file()
    ]
    if missing:
        raise SystemExit(f"ms3:slides: {figures} lacks {', '.join(missing)}; run ms3:execute")
    win = results["windows"]
    scores = results["scores"]
    base = scores["ridge bias baseline"]["overall"]
    mean = scores["global mean"]["overall"]
    chosen = results["chosen"]
    shares = {int(k): v for k, v in results["rating_shares"].items()}
    top = max(shares, key=lambda star: shares[star])
    bottom = min(shares, key=lambda star: shares[star])
    buckets = results["validation_buckets"]
    total = sum(buckets.values())
    gain = results["baseline_gain_over_mean_percent"]
    first, second, third = MEMBERS
    out.mkdir(parents=True, exist_ok=True)
    target = out / "milestone3-slides.pdf"
    with PdfPages(target) as pdf:
        fig = plt.figure(figsize=SIZE)
        fig.text(0.5, 0.62, TITLE, fontsize=32, weight="bold", ha="center", color=INK)
        fig.text(
            0.5,
            0.52,
            "CS1090A Milestone 3: EDA, baseline and pipeline",
            fontsize=22,
            ha="center",
            color=ACCENT,
        )
        fig.text(
            0.5,
            0.40,
            "Canvas project group 34: " + ", ".join(MEMBERS),
            fontsize=18,
            ha="center",
            color=INK,
        )
        fig.text(0.5, 0.33, "TF mentor: Sukanya Krishna", fontsize=18, ha="center", color=INK)
        fig.text(0.96, 0.03, "1", fontsize=16, ha="right", color=INK)
        _emit(pdf, fig)

        fig = _page(2, "Recap: question, data and split", first)
        _bullets(
            fig,
            [
                "Question: predict each later star rating from earlier ratings only,",
                "   more accurately (RMSE) than a regularised user-and-movie bias model",
                f"Data: MovieLens 1M, verified by digest; {sum(win.values()):,} ratings",
                "Cleaning (Milestone 2): quality contract passed, raw files never changed",
                f"Global time split: train {win['train']:,} / validation {win['validation']:,}"
                f" / test {win['test']:,}",
                "Test window stays unread until the final models of Milestone 4",
            ],
            0.06,
            0.78,
        )
        _emit(pdf, fig)

        fig = _page(3, "EDA: ratings sit high on the scale", first)
        _image(fig, figures / "rating_distribution.png", (0.03, 0.1, 0.5, 0.75))
        _bullets(
            fig,
            [
                f"Training mean {results['train_mean']:.2f} stars",
                f"Most common: {top} stars ({100 * shares[top]:.0f}%)",
                f"Least common: {bottom} stars ({100 * shares[bottom]:.0f}%)",
                "Stars are ordered, so we score",
                "   RMSE (primary) and MAE",
                "Predictions clipped to 1 to 5",
            ],
            0.56,
            0.74,
            18,
        )
        _emit(pdf, fig)

        fig = _page(4, "EDA: sparse movies have noisy means", second)
        _image(fig, figures / "ratings_per_item.png", (0.02, 0.12, 0.47, 0.72))
        _image(fig, figures / "movie_mean_vs_count.png", (0.5, 0.12, 0.47, 0.72))
        fig.text(
            0.5,
            0.1,
            f"{results['per_movie']['under_20']:,} movies have fewer than 20 "
            "training ratings, so each offset is shrunk by a ridge penalty",
            fontsize=17,
            ha="center",
            color=ACCENT,
        )
        _emit(pdf, fig)

        fig = _page(5, "EDA: activity is front-loaded in time", second)
        _image(fig, figures / "ratings_per_month.png", (0.02, 0.1, 0.6, 0.76))
        _bullets(
            fig,
            [
                "No later rating informs",
                "   an earlier prediction",
                "Validation ratings by history:",
                *[f"   {name}: {100 * count / total:.1f}%" for name, count in buckets.items()],
                "Every result is reported",
                "   per bucket",
            ],
            0.64,
            0.76,
            17,
        )
        _emit(pdf, fig)

        fig = _page(6, "EDA: genres and demographics for cold start", second)
        _image(fig, figures / "genre_means.png", (0.02, 0.1, 0.46, 0.76))
        _image(fig, figures / "demographic_means.png", (0.5, 0.25, 0.48, 0.55))
        fig.text(
            0.74,
            0.15,
            "Offsets absorb these for known users and movies;\n"
            "they become features for new users and new movies",
            fontsize=15,
            ha="center",
            color=ACCENT,
        )
        _emit(pdf, fig)

        fig = _page(7, "Baseline: ridge regression on user and movie indicators", third)
        fig.text(
            0.06,
            0.76,
            r"$\hat r_{um} = \mathrm{clip}(\mu + b_u + b_m)$,  minimising "
            r"$\sum (r - \mu - b_u - b_m)^2 + \lambda_u \sum b_u^2 + \lambda_m \sum b_m^2$",
            fontsize=21,
            color=INK,
        )
        _bullets(
            fig,
            [
                "Interpretable: how far a user rates, and a movie is rated, above average",
                "Fitted on all training ratings, solved exactly by alternating ridge updates",
                "Penalties tuned on a 5 x 5 grid by validation RMSE: "
                f"lambda_user = {chosen['lam_user']:g}, lambda_movie = {chosen['lam_movie']:g}",
                "Compared with the global, user and movie means and the unpenalised fit",
            ],
            0.06,
            0.62,
            18,
        )
        _emit(pdf, fig)

        fig = _page(8, "Results on the validation window", third)
        _image(fig, figures / "rmse_by_bucket.png", (0.02, 0.1, 0.6, 0.76))
        _bullets(
            fig,
            [
                f"Baseline RMSE {base['rmse']:.3f}, MAE {base['mae']:.3f}",
                f"Mean model RMSE {mean['rmse']:.3f}",
                f"   baseline is {gain:.1f}% lower",
                "Weakest for a new user or movie:",
                "   it falls back to the other",
                "   offset or the mean",
            ],
            0.64,
            0.74,
            17,
        )
        _emit(pdf, fig)

        fig = _page(9, "The modeling pipeline", first)
        steps = [
            "1  Verified ml-1m files, judged by the quality contract",
            f"2  Global time split from the evaluation protocol ({_split()})",
            "3  Features from the training window only, as of each rating's time",
            "4  Models: ridge / elastic net, kNN, matrix factorisation, gated mixture of experts",
            "5  Tune each on validation RMSE, at most 20 configurations per model",
            "6  RMSE and MAE per bucket with user-bootstrap intervals; test read once",
        ]
        for i, step in enumerate(steps):
            fig.text(
                0.08,
                0.78 - i * 0.1,
                step,
                fontsize=19,
                color=INK,
                bbox={"facecolor": "#F2F4F8", "edgecolor": INK, "boxstyle": "round"},
            )
        _emit(pdf, fig)

        fig = _page(10, "Next steps and questions for our TF", third)
        _bullets(
            fig,
            [
                f"{first}: evaluation harness, gated mixture of experts",
                f"{second}: kNN and matrix factorisation models",
                f"{third}: genre and demographic features for cold start, elastic net",
                "Question: is per-bucket RMSE the right primary report, or pooled RMSE?",
                "Question: should the test window also be judged per bucket at Milestone 4?",
            ],
            0.06,
            0.78,
        )
        _emit(pdf, fig)
    return target


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        raise SystemExit("usage: mise run run ms3:slides <run folder> <out folder>")
    target = render(Path(args[0]), Path(args[1]))
    print(f"ms3:slides: the slides were rendered to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
