"""ms4:deck -- the Milestone 4 video deck, rendered from one run and never typed (A.389).

The deck is data: each slide names its title, its presenter, its share of a talk of at most six
minutes, its points and its speaker notes. Every number on a slide is a placeholder filled from the
run's results.json by the filler Milestone 3 and the report share, so no slide can drift.
The Deck contract refuses a deck in which a member of Group 34 presents nothing, the talk runs
past six minutes, or a placeholder is left unfilled; only then is the .pptx written.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import nbformat
from pydantic import Field, ValidationError, model_validator

import ms3_execute
from contract_base import Contract

DECK_NAME = "CS1090A_Group34_MS4_Video_Deck_Challenger.pptx"
MEMBERS = ("Thanh Phong Le", "Sandra Palomo")
# THE ONLY DIGITS A SLIDE MAY TYPE ARE IN NAMES, never in a measurement.
NAMES = ("CS1090A", "MovieLens 1M", "Milestone 4", "Group 34")
TALK_SECONDS = 360
TYPED_NUMBER = re.compile(r"\S*\d\S*")
OVERALL = "/intervals/all validation ratings: baseline minus global mean"
MOVIE = "/intervals/all validation ratings: baseline minus movie mean"
NEW = "/intervals/new users: baseline minus movie mean"
BASE = "/scores/ridge bias baseline"


@dataclass(frozen=True)
class Slide:
    """One slide: what it says, who says it, and for how many seconds."""

    title: str
    presenter: str
    seconds: int
    points: tuple[str, ...]
    notes: str


SLIDES = (
    Slide(
        "Who Will Like It, and How Sure Are We?",
        MEMBERS[0],
        20,
        (
            "Predicting future MovieLens 1M ratings",
            "CS1090A, Milestone 4, Group 34",
            "Thanh Phong Le and Sandra Palomo",
        ),
        "Thanh introduces the team, the dataset and the question.",
    ),
    Slide(
        "The question",
        MEMBERS[0],
        45,
        (
            "Predict the star rating a user will give a movie, using only the past",
            "Does a regularised bias model beat the simple baselines?",
            "Does any gain hold for users the model has never seen?",
            "RMSE with MAE beside it; every difference has a user-level bootstrap interval",
        ),
        "Thanh states the research question and how every claim is judged.",
    ),
    Slide(
        "A split that respects time",
        MEMBERS[0],
        45,
        (
            "Training window: {{/windows/train|,}} ratings",
            "Validation window: {{/windows/validation|,}} ratings from {{/cuts/validation|date}}",
            "Test window: {{/windows/test|,}} ratings from {{/cuts/test|date}}, read once",
            "{{/validation_buckets/new-user over /windows/validation|.1%}} of validation"
            " ratings come from users with no history",
        ),
        "Thanh explains why a temporal split makes cold start a large share of the evaluation.",
    ),
    Slide(
        "The model ladder",
        MEMBERS[1],
        45,
        (
            "Global mean: the floor every model must beat",
            "Movie mean: quality differences between movies, no users",
            "Bias model without a penalty",
            "Ridge bias baseline: user penalty {{/chosen/lam_user|.0f}},"
            " movie penalty {{/chosen/lam_movie|.0f}}, tuned on validation only",
        ),
        "Sandra walks up the ladder and explains what shrinkage does to sparse users and movies.",
    ),
    Slide(
        "Overall, the baseline wins",
        MEMBERS[1],
        50,
        (
            "RMSE {{/scores/global mean/overall/rmse|.3f}} for the global mean,"
            f" {{{{{BASE}/overall/rmse|.3f}}}} for the baseline",
            "That is {{/baseline_gain_over_mean_percent|.1f}} percent lower",
            f"Paired difference {{{{{OVERALL}/difference|.3f}}}}, interval"
            f" [{{{{{OVERALL}/low|.3f}}}}, {{{{{OVERALL}/high|.3f}}}}]",
            f"Against the movie mean {{{{{MOVIE}/difference|.3f}}}}, interval"
            f" [{{{{{MOVIE}/low|.3f}}}}, {{{{{MOVIE}/high|.3f}}}}]",
        ),
        "Sandra reads the headline result and why the intervals make it more than luck.",
    ),
    Slide(
        "Warm users gain, new users do not",
        MEMBERS[1],
        50,
        (
            f"Warm users: {{{{{BASE}/buckets/warm/rmse|.3f}}}} against"
            " {{/scores/bias, no penalty/buckets/warm/rmse|.3f}} without a penalty",
            f"New users: {{{{{BASE}/buckets/new-user/rmse|.3f}}}} against"
            " {{/scores/movie mean/buckets/new-user/rmse|.3f}} for the movie mean",
            f"Difference {{{{{NEW}/difference|+.4f}}}}, interval"
            f" [{{{{{NEW}/low|+.4f}}}}, {{{{{NEW}/high|+.4f}}}}], which includes zero",
        ),
        "Sandra shows that regularisation helps known users and that newcomers get no gain.",
    ),
    Slide(
        "Where the model fails",
        MEMBERS[0],
        45,
        (
            "It pulls predictions to the middle: four-star RMSE"
            f" {{{{{BASE}/per_star/4/rmse|.2f}}}},"
            f" one-star RMSE {{{{{BASE}/per_star/1/rmse|.2f}}}}",
            f"Equal-weight star RMSE {{{{{BASE}/macro_star/rmse|.3f}}}}, no better than"
            " {{/scores/bias, no penalty/macro_star/rmse|.3f}} without a penalty",
            "A handful of early ratings moves a user's bias, but not reliably the right way",
        ),
        "Thanh explains the per-star and per-history failures and what they imply.",
    ),
    Slide(
        "What we conclude",
        MEMBERS[1],
        40,
        (
            "A qualified yes: regularised biases beat the baselines, with intervals below zero",
            "For newcomers the gain vanishes; they need a cold-start model",
            "Next: matrix factorisation, crossed random effects, rolling evaluation",
            "Impact: watch who the model serves well, not only the average",
        ),
        "Sandra closes with the answer, the limits and the next steps.",
    ),
)


class Deck(Contract):
    """A rendered deck as the brief judges it: who presents, how long, and what is unfilled."""

    contract: Literal["ms4-deck/v1"] = "ms4-deck/v1"
    presenters: tuple[str, ...]
    seconds: int = Field(gt=0, le=TALK_SECONDS)
    unfilled: tuple[str, ...] = Field(max_length=0)

    @model_validator(mode="after")
    def _every_member_presents(self) -> Deck:
        missing = sorted(set(MEMBERS) - set(self.presenters))
        if missing:
            raise ValueError(f"every member presents a slide; {missing} present none")
        return self


def _text(slide: Slide) -> str:
    return "\n".join((slide.title, *slide.points, slide.notes))


def _fill(text: str, results: Any) -> tuple[str, list[str]]:
    notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell(text)])
    unfilled = ms3_execute.fill(notebook, results, strict=True)
    return str(notebook.cells[0].source), unfilled


def typed_numbers(slides: Sequence[Slide] = SLIDES) -> list[str]:
    """Every number a slide types itself, outside its placeholders and the allowed names."""
    found: list[str] = []
    for slide in slides:
        text = ms3_execute.PLACEHOLDER.sub(" ", _text(slide))
        for name in NAMES:
            text = text.replace(name, " ")
        found += TYPED_NUMBER.findall(text)
    return found


def fill(results: Any, slides: Sequence[Slide] = SLIDES) -> tuple[list[Slide], tuple[str, ...]]:
    """Each slide with its placeholders filled from results, and every one that could not be."""
    filled: list[Slide] = []
    gaps: list[str] = []
    for slide in slides:
        text, unfilled = _fill(_text(slide), results)
        lines = text.split("\n")
        filled.append(
            Slide(lines[0], slide.presenter, slide.seconds, tuple(lines[1:-1]), lines[-1])
        )
        gaps += unfilled
    return filled, tuple(gaps)


def judge(slides: Sequence[Slide], unfilled: tuple[str, ...]) -> Deck:
    """The deck's evidence, refused by its contract unless it meets the brief."""
    return Deck(
        presenters=tuple(slide.presenter for slide in slides),
        seconds=sum(slide.seconds for slide in slides),
        unfilled=unfilled,
    )


def write(run: Path, out: Path) -> Path:
    """Render the deck from run's results into out, judged before anything is written."""
    results = json.loads((run / "results.json").read_text(encoding="utf-8"))
    slides, unfilled = fill(results)
    deck = judge(slides, unfilled)
    # python-pptx is loaded by name: it ships no type information, and nothing typed crosses here.
    presentation = importlib.import_module("pptx").Presentation()
    for index, slide in enumerate(slides):
        page = presentation.slides.add_slide(presentation.slide_layouts[0 if index == 0 else 1])
        page.shapes.title.text = slide.title
        body = page.placeholders[1].text_frame
        body.text = slide.points[0]
        for point in slide.points[1:]:
            body.add_paragraph().text = point
        page.notes_slide.notes_text_frame.text = f"Presenter: {slide.presenter}. {slide.notes}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ms4_deck.json").write_text(deck.model_dump_json(indent=2), encoding="utf-8")
    path = out / DECK_NAME
    presentation.save(str(path))
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """ms4:deck <run> <out>: the video deck from the run ms4:execute recorded."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        raise SystemExit("ms4:deck takes a run directory and an output directory")
    try:
        path = write(Path(args[0]), Path(args[1]))
    except ValidationError as error:
        raise SystemExit(f"ms4:deck: the deck does not meet the brief: {error}") from error
    print(f"ms4:deck: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
