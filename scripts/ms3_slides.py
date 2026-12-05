# scripts/ms3_slides.py
"""ms3:slides -- the second half of the Milestone 3 slides, from one run (A.372, A.384, A.385).

Every number on a slide is read from the results.json that ms3:execute wrote, so the slides
cannot disagree with the notebook. The second half is two dense reference slides, as Milestone 2's
were, so a question from the teaching staff is answered without paging: one holds the baseline and
every validation result, one the pipeline and the Milestone 4 plan. They follow the group's first
half, five slides on the data and its EDA, in its design: a light page under an orange rule, a
breadcrumb and section tag, a navy headline, white and dark cards, mint and peach notes.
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

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Rectangle

PRESENTER = "Thanh Phong Le"
MEMBERS = ("Thanh Phong Le", "Sandra Palomo")
# THE FIRST HALF IS FIVE SLIDES ON THE DATA AND ITS EDA: this half continues its numbering.
FIRST_HALF = 5
SLIDES = 2
# CARDS SIT BEHIND THE CHARTS AND TEXT DRAWN ON THEM: axes draw at zorder 0.
BEHIND = -1.0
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
RESULTS_SECTION = "Baseline and results"
PLAN_SECTION = "Pipeline and next steps"
ALL_VS_MEAN = "all validation ratings: baseline minus global mean"
NEW_VS_MOVIE = "new users: baseline minus movie mean"
# THE TABLE'S COLUMNS: a heading, where it sits, and the score it reads from each model.
COLUMNS = (
    ("RMSE", 0.3, ("overall", "rmse")),
    ("MAE", 0.37, ("overall", "mae")),
    ("New users", 0.455, ("buckets", "new-user", "rmse")),
    ("Warm", 0.525, ("buckets", "warm", "rmse")),
    ("Over stars", 0.594, ("macro_star", "rmse")),
)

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
    """A rounded card behind what is drawn on it, its corners round on the 16:9 page."""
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
            zorder=BEHIND,
        )
    )


def _page(number: int, section: str, title: str, subtitle: str) -> Figure:
    """A numbered slide in the first half's frame: rule, breadcrumb, section, headline, footer."""
    fig = plt.figure(figsize=SIZE, facecolor=PAGE)
    fig.add_artist(Rectangle((0.0, 0.988), 1.0, 0.012, color=ORANGE, zorder=BEHIND))
    _write(fig, (0.039, 0.935), BREADCRUMB, Style(10, ORANGE, "bold"))
    _write(fig, (0.961, 0.935), section.upper(), Style(10, MUTED, "bold", "right"))
    _write(fig, (0.039, 0.845), title, Style(25, NAVY, "bold"))
    _write(fig, (0.039, 0.795), subtitle, Style(12, MUTED))
    fig.add_artist(Line2D([0.039, 0.961], [0.07, 0.07], color=EDGE, linewidth=1))
    _write(fig, (0.039, 0.035), f"{SOURCE}  {DOT}  Presenter: {PRESENTER}", Style(9, MUTED))
    total = FIRST_HALF + SLIDES
    _write(fig, (0.961, 0.035), f"{number:02d} / {total:02d}", Style(9, MUTED, "bold", "right"))
    return fig


def _stat(fig: Figure, box: Box, value: str, label: str, *, tone: str) -> None:
    """A card holding one number and what it means: dark, white or peach."""
    left, bottom, _, height = box
    face, edge, ink, note = {
        "dark": (NAVY, "none", WHITE, PALE),
        "white": (WHITE, EDGE, NAVY, MUTED),
        "peach": (PEACH, "none", ORANGE, NAVY),
    }[tone]
    _card(fig, box, face, edge)
    top = bottom + height
    _write(fig, (left + 0.02, top - 0.065), value, Style(22, ink, "bold"))
    _write(fig, (left + 0.02, top - 0.09), label, Style(11.5, note, va="top", wrap=46))


def _number(value: object) -> str:
    """A score to three places, or n/a where the run has no rating to score it on."""
    return "n/a" if value is None else f"{value:.3f}"


def _score(model: dict[str, Any], path: tuple[str, ...]) -> object:
    found: Any = model
    for key in path:
        found = found[key]
    return found


def _split() -> str:
    """The evaluation protocol's two quantile cuts, as the slides state them."""
    split = evaluation_protocol.load(evaluation_protocol.PROTOCOL).split
    return f"{split.validation_quantile} / {split.test_quantile}"


def _table(fig: Figure, scores: dict[str, Any]) -> None:
    """Every model scored on the validation window, the baseline's row marked."""
    _card(fig, (0.039, 0.37, 0.566, 0.385), WHITE, EDGE)
    _write(fig, (0.055, 0.712), "Model", Style(11, MUTED, "bold"))
    for heading, at, _ in COLUMNS:
        _write(fig, (at, 0.712), heading, Style(11, MUTED, "bold", "right"))
    for index, (name, model) in enumerate(scores.items()):
        y = 0.655 - index * 0.058
        chosen = name == BASELINE
        if chosen:
            _card(fig, (0.046, y - 0.02, 0.552, 0.052), MINT)
        weight = "bold" if chosen else "normal"
        _write(fig, (0.055, y), name[:1].upper() + name[1:], Style(12.5, NAVY, weight))
        for _, at, path in COLUMNS:
            cell = _number(_score(model, path))
            _write(fig, (at, y), cell, Style(12.5, NAVY, weight, "right"))


def _stars(fig: Figure, base: dict[str, Any]) -> tuple[str, float] | None:
    """The baseline's RMSE for each star the run scored; returns the worst, if any was scored."""
    _card(fig, (0.62, 0.37, 0.341, 0.385), WHITE, EDGE)
    measured = {star: scored["rmse"] for star, scored in base["per_star"].items()}
    stars = [star for star in sorted(measured, key=int) if measured[star] is not None]
    values = [measured[star] for star in stars]
    worst = max(values, default=None)
    ax = fig.add_axes((0.66, 0.43, 0.28, 0.26))
    ax.bar(stars, values, color=[ORANGE if value == worst else TEAL for value in values])
    ax.set_title("Baseline RMSE by true star", fontsize=12, color=NAVY)
    ax.set_xlabel("True star rating", fontsize=10)
    ax.set_ylabel("RMSE", fontsize=10)
    ax.tick_params(labelsize=9)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if worst is None:
        return None
    return stars[values.index(worst)], worst


def _results(results: dict[str, Any], number: int) -> Figure:
    scores = results["scores"]
    base = scores[BASELINE]
    chosen = results["chosen"]
    windows = results["windows"]
    gain = results["baseline_gain_over_mean_percent"]
    model = r"$\hat r_{um} = \mathrm{clip}(\mu + b_u + b_m)$"
    penalties = rf"$\lambda_u$ = {chosen['lam_user']:g}, $\lambda_m$ = {chosen['lam_movie']:g}"
    subtitle = (
        f"{model}  {DOT}  {penalties}, tuned over {len(results['tuning'])} pairs  {DOT}  "
        f"{windows['train']:,} training and {windows['validation']:,} validation ratings"
    )
    title = f"The bias baseline lowers validation RMSE by {gain:.1f}%"
    fig = _page(number, RESULTS_SECTION, title, subtitle)
    _table(fig, scores)
    worst = _stars(fig, base)
    overall = base["overall"]["rmse"]
    mean = scores["global mean"]["overall"]["rmse"]
    found = results["intervals"].get(ALL_VS_MEAN)
    real = f"RMSE than the global mean, {mean:.3f} to {overall:.3f}"
    if found is not None:
        real += (
            f"; difference {found['difference']:+.3f}, 95% interval "
            f"[{found['low']:+.3f}, {found['high']:+.3f}] over {found['users']:.0f} users"
        )
    _stat(fig, (0.039, 0.1, 0.298, 0.24), f"{gain:.1f}% lower", real, tone="dark")
    share = results["validation_buckets"]["new-user"] / windows["validation"]
    new = base["buckets"]["new-user"]["rmse"]
    movie = scores["movie mean"]["buckets"]["new-user"]["rmse"]
    spread = results["intervals"].get(NEW_VS_MOVIE)
    if spread is None or new is None or movie is None:
        value, label = "none", "no new-user ratings in this run, so no new-user RMSE"
    else:
        zero = "includes" if spread["low"] <= 0 <= spread["high"] else "excludes"
        value = f"{new:.3f} vs {movie:.3f}"
        label = (
            f"new-user RMSE, baseline vs movie mean; new users give {share:.1%} of validation "
            f"ratings and the difference's 95% interval {zero} zero"
        )
    _stat(fig, (0.351, 0.1, 0.298, 0.24), value, label, tone="white")
    macro = base["macro_star"]["rmse"]
    stars = f"{_number(macro)} vs {overall:.3f}"
    weak = "RMSE averaged over the five stars vs overall"
    if worst is not None:
        weak += f"; {worst[0]}-star ratings are predicted worst, at {worst[1]:.2f}"
    _stat(fig, (0.663, 0.1, 0.298, 0.24), stars, weak, tone="peach")
    return fig


def _column(
    fig: Figure, left: float, head: tuple[str, str], items: Sequence[tuple[str, str]]
) -> None:
    """One milestone: its label, its stage and three items; the current one is marked."""
    label, stage = head
    current = "HERE" in label
    face, edge = (MINT, TEAL) if current else (WHITE, EDGE)
    _card(fig, (left, 0.25, 0.296, 0.505), face, edge)
    _write(fig, (left + 0.018, 0.718), label, Style(10, TEAL if current else MUTED, "bold"))
    _write(fig, (left + 0.018, 0.685), stage, Style(13, NAVY, "bold"))
    for index, (title, body) in enumerate(items):
        top = 0.655 - index * 0.132
        _card(fig, (left + 0.014, top - 0.118, 0.268, 0.118), WHITE, EDGE)
        _write(fig, (left + 0.026, top - 0.03), title, Style(11.5, NAVY, "bold"))
        _write(fig, (left + 0.026, top - 0.045), body, Style(10.5, MUTED, va="top", wrap=44))


def _plan(results: dict[str, Any], number: int) -> Figure:
    windows = results["windows"]
    shares = {int(star): share for star, share in results["rating_shares"].items()}
    rarest = min(shares, key=lambda star: shares[star])
    overall = results["scores"][BASELINE]["overall"]["rmse"]
    mean = results["scores"]["global mean"]["overall"]["rmse"]
    under = results["per_movie"]["under_20"]
    first, second = MEMBERS
    subtitle = f"Group 34 {DOT} {first} {DOT} {second} {DOT} MovieLens 1M, offline, leakage-safe"
    title = "Milestone 3 is the baseline stage of our pipeline"
    fig = _page(number, PLAN_SECTION, title, subtitle)
    split = (
        f"Protocol cuts {_split()}: train {windows['train']:,}, validation "
        f"{windows['validation']:,}, test {windows['test']:,}, read once"
    )
    eda = (
        f"Training window only; {rarest}-star is the rarest class ({shares[rarest]:.1%}); "
        f"{under:,} movies have under 20 ratings"
    )
    tuned = f"Ridge bias model tuned on validation: RMSE {overall:.3f}, the mean's {mean:.3f}"
    verified = "MovieLens 1M checked by digest; quality rules passed; raw files never changed"
    question = "Predict each later star rating; beat the baseline overall and for new users"
    evidence = "RMSE and MAE per bucket and per star, with user-bootstrap intervals"
    mine = "Evaluation harness, gated mixture of experts, kNN and matrix factorisation"
    theirs = "Genre and demographic features for cold start, and the elastic net"
    both = "Every model tuned on validation; the test window read once, for the verdict"
    _column(
        fig,
        0.039,
        (f"MILESTONE 2 {DOT} DONE", "Data wrangling and the question"),
        (("Verified data", verified), ("Time split", split), ("Question", question)),
    )
    _column(
        fig,
        0.352,
        (f"MILESTONE 3 {DOT} WE ARE HERE", "EDA, baseline and pipeline"),
        (("EDA", eda), ("Baseline", tuned), ("Evidence", evidence)),
    )
    _column(
        fig,
        0.665,
        (f"MILESTONE 4 {DOT} NEXT", "Final models and verdict"),
        ((first, mine), (second, theirs), ("Both", both)),
    )
    _card(fig, (0.039, 0.09, 0.922, 0.135), NAVY)
    _write(fig, (0.057, 0.183), "Questions for our TF", Style(13, WHITE, "bold"))
    questions = (
        "1.  Is RMSE per bucket the right primary report, or pooled RMSE?",
        "2.  Should the test window also be judged per bucket at Milestone 4?",
    )
    for index, question in enumerate(questions):
        _write(fig, (0.057 + index * 0.455, 0.135), question, Style(11.5, PALE))
    return fig


def pages(results: dict[str, Any]) -> list[Figure]:
    """The second half: the baseline with every result, then the pipeline and the plan."""
    first = FIRST_HALF + 1
    return [_results(results, first), _plan(results, first + 1)]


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
        for fig in pages(results):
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
