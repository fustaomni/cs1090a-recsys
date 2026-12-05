# scripts/ms3_slides.py
"""ms3:slides -- the second half of the Milestone 3 presentation, from one run (A.372, A.384).

Every number on a slide is read from the results.json that ms3:execute wrote, and every chart is
a figure that run saved, so the slides cannot disagree with the notebook. These slides continue
the group's first half, five slides on the data and its EDA, in that deck's design: a light page
under an orange rule, a breadcrumb and a section tag, a navy headline, white cards for figures and
counts, a dark card for the headline number, mint for what a finding changes and peach for risks.
"""

from __future__ import annotations

import json
import sys
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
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
from matplotlib.patches import FancyBboxPatch, Rectangle

PRESENTER = "Thanh Phong Le"
MEMBERS = ("Thanh Phong Le", "Myra Puruganan", "Sandra Palomo")
# THE FIRST HALF IS FIVE SLIDES ON THE DATA AND ITS EDA: this half continues its numbering.
FIRST_HALF = 5
SLIDES = 5
# THE PIPELINE'S SIX STEPS SIT IN TWO ROWS OF THREE CARDS.
COLUMNS = 3
SIZE = (13.333, 7.5)
PAGE = "#F6F8F8"
NAVY = "#14263A"
ORANGE = "#D95B35"
TEAL = "#0E7C6F"
MINT = "#DDEFEA"
PEACH = "#FDEEE8"
MUTED = "#6B7480"
PALE = "#C9D3DD"
EDGE = "#E1E5E8"
WHITE = "#FFFFFF"
# THE MIDDLE DOT BY ITS CODE POINT, so no ambiguous character sits in the source.
DOT = chr(0xB7)
BASELINE = "ridge bias baseline"
SOURCE = f"Source: MovieLens 1M {DOT} milestone3.ipynb"
BREADCRUMB = "CS1090A  /  GROUP 34  /  MS3"
ALL_VS_MEAN = "all validation ratings: baseline minus global mean"
NEW_VS_MOVIE = "new users: baseline minus movie mean"

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Style:
    """How one piece of slide text is set; wrap is a line width in characters, 0 for none."""

    size: float
    color: str = NAVY
    weight: str = "normal"
    ha: str = "left"
    va: str = "baseline"
    wrap: int = 0


def _write(fig: Figure, at: tuple[float, float], text: str, style: Style) -> None:
    shown = textwrap.fill(text, style.wrap) if style.wrap else text
    fig.text(
        at[0],
        at[1],
        shown,
        fontsize=style.size,
        color=style.color,
        weight=style.weight,
        ha=style.ha,
        va=style.va,
        linespacing=1.35,
    )


def _card(fig: Figure, box: Box, face: str, edge: str = "none") -> None:
    """A rounded card in figure coordinates, its corners round on the 16:9 page."""
    left, bottom, width, height = box
    fig.add_artist(
        FancyBboxPatch(
            (left, bottom),
            width,
            height,
            boxstyle="round,pad=0,rounding_size=0.008",
            mutation_aspect=SIZE[0] / SIZE[1],
            facecolor=face,
            edgecolor=edge,
            linewidth=1.0,
            transform=fig.transFigure,
        )
    )


def _page(number: int, section: str, title: str) -> Figure:
    """A numbered slide in the first half's frame: rule, breadcrumb, section, headline, footer."""
    fig = plt.figure(figsize=SIZE, facecolor=PAGE)
    fig.add_artist(Rectangle((0.0, 0.988), 1.0, 0.012, color=ORANGE))
    _write(fig, (0.039, 0.935), BREADCRUMB, Style(10, ORANGE, "bold"))
    _write(fig, (0.961, 0.935), section.upper(), Style(10, MUTED, "bold", "right"))
    _write(fig, (0.039, 0.835), title, Style(26, NAVY, "bold"))
    fig.add_artist(Line2D([0.039, 0.961], [0.07, 0.07], color=EDGE, linewidth=1))
    _write(fig, (0.039, 0.035), f"{SOURCE}  {DOT}  Presenter: {PRESENTER}", Style(9, MUTED))
    total = FIRST_HALF + SLIDES
    _write(fig, (0.961, 0.035), f"{number:02d} / {total:02d}", Style(9, MUTED, "bold", "right"))
    return fig


def _stat(fig: Figure, box: Box, value: str, label: str, *, dark: bool) -> None:
    """A card holding one number and what it counts; the dark card holds the headline."""
    left, bottom, _, height = box
    _card(fig, box, NAVY if dark else WHITE, "none" if dark else EDGE)
    top = bottom + height
    _write(fig, (left + 0.022, top - 0.075), value, Style(24, WHITE if dark else NAVY, "bold"))
    note = Style(12, PALE if dark else MUTED, va="top", wrap=44)
    _write(fig, (left + 0.022, top - 0.1), label, note)


def _note(fig: Figure, box: Box, heading: str, body: str, *, risk: bool) -> None:
    """A tinted box: peach for a risk, mint for what a finding changes."""
    left, bottom, width, height = box
    _card(fig, box, PEACH if risk else MINT)
    top = bottom + height
    _write(fig, (left + 0.022, top - 0.06), heading, Style(15, ORANGE if risk else TEAL, "bold"))
    body_style = Style(13, NAVY, va="top", wrap=int(width * 110))
    _write(fig, (left + 0.022, top - 0.09), body, body_style)


def _figure(fig: Figure, path: Path, box: Box) -> None:
    """A figure the run saved, set on a white card."""
    left, bottom, width, height = box
    _card(fig, box, WHITE, EDGE)
    ax = fig.add_axes((left + 0.012, bottom + 0.02, width - 0.024, height - 0.04))
    ax.imshow(mpimg.imread(path))
    ax.axis("off")


def _interval(results: dict[str, Any], name: str) -> str:
    found = results["intervals"][name]
    return f"{found['difference']:+.3f} [{found['low']:+.3f}, {found['high']:+.3f}]"


def _split() -> str:
    """The evaluation protocol's two quantile cuts, as the slides state them."""
    split = evaluation_protocol.load(evaluation_protocol.PROTOCOL).split
    return f"{split.validation_quantile} / {split.test_quantile}"


def _baseline(results: dict[str, Any], number: int) -> Figure:
    chosen = results["chosen"]
    fig = _page(number, "Baseline", "The bar to beat: a regularised user-movie bias model")
    _card(fig, (0.039, 0.37, 0.58, 0.4), WHITE, EDGE)
    _write(fig, (0.061, 0.705), "The model", Style(15, NAVY, "bold"))
    model = r"$\hat r_{um} = \mathrm{clip}(\mu + b_u + b_m)$"
    _write(fig, (0.061, 0.62), model, Style(20))
    loss = r"$\sum (r - \mu - b_u - b_m)^2 + \lambda_u \sum b_u^2 + \lambda_m \sum b_m^2$"
    _write(fig, (0.061, 0.535), "fitted by minimising  " + loss, Style(15))
    meaning = (
        "Each offset is how far a user rates, or a movie is rated, above the training mean; "
        "a prediction outside one to five stars is clipped."
    )
    _write(fig, (0.061, 0.48), meaning, Style(13, MUTED, va="top", wrap=80))
    penalties = rf"$\lambda_u$ = {chosen['lam_user']:g},  $\lambda_m$ = {chosen['lam_movie']:g}"
    tried = f"chosen by validation RMSE from {len(results['tuning'])} penalty pairs"
    _stat(fig, (0.645, 0.53, 0.316, 0.24), penalties, tried, dark=True)
    fitted = f"{results['windows']['train']:,}"
    _stat(fig, (0.645, 0.37, 0.316, 0.14), fitted, "training ratings it is fitted on", dark=False)
    why = (
        "Its offsets are readable, and the penalty shrinks a sparse user's or movie's offset "
        "toward zero instead of trusting a handful of ratings."
    )
    _note(fig, (0.039, 0.1, 0.45, 0.22), "Why this baseline", why, risk=False)
    cannot = (
        "A user with no training rating has no offset, so the prediction falls back to the "
        "movie's offset and the mean."
    )
    _note(fig, (0.51, 0.1, 0.451, 0.22), "What it cannot do", cannot, risk=True)
    return fig


def _results_slide(results: dict[str, Any], figures: Path, number: int) -> Figure:
    base = results["scores"][BASELINE]["overall"]
    mean = results["scores"]["global mean"]["overall"]
    gain = results["baseline_gain_over_mean_percent"]
    title = f"The baseline lowers validation RMSE by {gain:.1f}%"
    fig = _page(number, "Validation results", title)
    _figure(fig, figures / "rmse_by_bucket.png", (0.039, 0.1, 0.58, 0.67))
    headline = f"baseline RMSE  {DOT}  MAE {base['mae']:.3f}"
    _stat(fig, (0.645, 0.57, 0.316, 0.2), f"{base['rmse']:.3f}", headline, dark=True)
    reference = "global-mean RMSE, the reference Milestone 2 scored"
    _stat(fig, (0.645, 0.35, 0.316, 0.19), f"{mean['rmse']:.3f}", reference, dark=False)
    users = results["intervals"][ALL_VS_MEAN]["users"]
    real = (
        f"Baseline minus mean: {_interval(results, ALL_VS_MEAN)} RMSE, a 95% interval from "
        f"resampling the {users:.0f} validation users."
    )
    _note(fig, (0.645, 0.1, 0.316, 0.22), "Is the gain real?", real, risk=True)
    return fig


def _weak(results: dict[str, Any], number: int) -> Figure:
    scores = results["scores"]
    base = scores[BASELINE]
    fig = _page(number, "Where it is weak", "New users and rare stars are where it struggles")
    _card(fig, (0.039, 0.37, 0.45, 0.4), WHITE, EDGE)
    # ONLY THE STARS THE RUN SCORED: a star with no validation rating has no RMSE to draw.
    measured = {star: scored["rmse"] for star, scored in base["per_star"].items()}
    stars = [star for star in sorted(measured, key=int) if measured[star] is not None]
    values = [measured[star] for star in stars]
    worst = max(values, default=None)
    ax = fig.add_axes((0.08, 0.43, 0.39, 0.27))
    ax.bar(stars, values, color=[ORANGE if value == worst else TEAL for value in values])
    ax.set_title("Baseline RMSE by true star", fontsize=12, color=NAVY)
    ax.set_xlabel("True star rating", fontsize=10)
    ax.set_ylabel("RMSE", fontsize=10)
    ax.tick_params(labelsize=9)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    # A RUN WITH NO NEW-USER RATING HAS NO NEW-USER RMSE OR INTERVAL: the card says so.
    found = results["intervals"].get(NEW_VS_MOVIE)
    new = base["buckets"]["new-user"]["rmse"]
    movie = scores["movie mean"]["buckets"]["new-user"]["rmse"]
    if found is None or new is None or movie is None:
        value, label = "none", "no new-user ratings in this run, so no new-user RMSE"
    else:
        zero = "includes" if found["low"] <= 0 <= found["high"] else "excludes"
        value = f"{new:.3f} vs {movie:.3f}"
        label = f"new-user RMSE, baseline vs movie mean; its 95% interval {zero} zero"
    _stat(fig, (0.51, 0.58, 0.451, 0.19), value, label, dark=False)
    macro = f"{base['macro_star']['rmse']:.3f} vs {base['overall']['rmse']:.3f}"
    spread = "RMSE averaged over the five stars vs overall: the rare stars are predicted worst"
    _stat(fig, (0.51, 0.37, 0.451, 0.19), macro, spread, dark=False)
    share = results["validation_buckets"]["new-user"] / results["windows"]["validation"]
    matters = f"{share:.1%} of validation ratings come from new users, who get no user offset."
    _note(fig, (0.039, 0.1, 0.45, 0.22), "Why this matters", matters, risk=True)
    plan = (
        "Milestone 4 adds genre and demographic features for new users and reports every "
        "model per star and per bucket."
    )
    _note(fig, (0.51, 0.1, 0.451, 0.22), "How it changes the plan", plan, risk=False)
    return fig


def _pipeline(number: int) -> Figure:
    fig = _page(number, "Modeling pipeline", "One leakage-safe pipeline, raw files to evidence")
    steps = (
        (
            "Verified data",
            "MovieLens 1M, checked by digest and judged by the quality contract; "
            "the raw files are never changed.",
        ),
        (
            "Time split",
            f"One global split from the evaluation protocol ({_split()}): train, validation, "
            "and a test window read once.",
        ),
        (
            "Features",
            "Built from the training window only, as of each rating's time, so no later rating "
            "informs a prediction.",
        ),
        (
            "Models",
            "Ridge and elastic net, kNN, matrix factorisation and a gated mixture of experts, "
            "each judged against the baseline.",
        ),
        (
            "Tuning",
            "Each model tuned on validation RMSE within a budget fixed before any result is seen.",
        ),
        (
            "Evidence",
            "RMSE and MAE per bucket and per star with user-bootstrap intervals, recorded in "
            "results.json.",
        ),
    )
    for index, (heading, body) in enumerate(steps):
        left = 0.039 + (index % COLUMNS) * 0.312
        bottom = 0.47 if index < COLUMNS else 0.12
        _card(fig, (left, bottom, 0.298, 0.3), WHITE, EDGE)
        _write(fig, (left + 0.022, bottom + 0.225), f"{index + 1:02d}", Style(20, ORANGE, "bold"))
        _write(fig, (left + 0.075, bottom + 0.225), heading, Style(16, NAVY, "bold"))
        _write(fig, (left + 0.022, bottom + 0.185), body, Style(12, MUTED, va="top", wrap=38))
    return fig


def _next(number: int) -> Figure:
    fig = _page(number, "Next steps", "Milestone 4: beat the baseline where it is weakest")
    first, second, third = MEMBERS
    tasks = (
        (first, "Evaluation harness and the gated mixture of experts"),
        (second, "kNN and matrix factorisation models"),
        (third, "Genre and demographic features for cold start, and the elastic net"),
    )
    for index, (member, task) in enumerate(tasks):
        bottom = 0.57 - index * 0.23
        _card(fig, (0.039, bottom, 0.56, 0.2), WHITE, EDGE)
        _write(fig, (0.061, bottom + 0.125), member, Style(16, NAVY, "bold"))
        _write(fig, (0.061, bottom + 0.09), task, Style(13, MUTED, va="top", wrap=70))
    _card(fig, (0.62, 0.3, 0.341, 0.47), NAVY)
    _write(fig, (0.642, 0.705), "Questions for our TF", Style(16, WHITE, "bold"))
    questions = (
        "Is RMSE per bucket the right primary report, or pooled RMSE?",
        "Should the test window also be judged per bucket at Milestone 4?",
    )
    for index, question in enumerate(questions):
        at = (0.642, 0.64 - index * 0.16)
        _write(fig, at, f"{index + 1}.  {question}", Style(13, PALE, va="top", wrap=40))
    _note(fig, (0.62, 0.1, 0.341, 0.17), "Thank you", "Questions are welcome.", risk=False)
    return fig


def pages(results: dict[str, Any], figures: Path) -> list[Figure]:
    """Slides six to ten, in order: baseline, results, weaknesses, pipeline, next steps."""
    first = FIRST_HALF + 1
    return [
        _baseline(results, first),
        _results_slide(results, figures, first + 1),
        _weak(results, first + 2),
        _pipeline(first + 3),
        _next(first + 4),
    ]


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
    out.mkdir(parents=True, exist_ok=True)
    target = out / "milestone3-slides.pdf"
    with PdfPages(target) as pdf:
        for fig in pages(results, figures):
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
