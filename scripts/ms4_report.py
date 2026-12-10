"""ms4:report -- the Milestone 4 final report, rendered from one run and never typed (A.388).

The report's prose lives in notebooks/ms4_report.md. Every number in it is a placeholder,
{{/pointer|format}}, filled from the run's results.json by the filler the Milestone 3 notebook
already uses, so a number cannot drift from the run that produced it. The filled report is
judged against the Final Report brief before anything is written: its eight sections, in order,
a body of 2000 to 2500 words, and no placeholder left unfilled. Only then is it written as
Markdown, as a notebook of one markdown cell, and as a PDF through notebook:pdf.
"""

from __future__ import annotations

import base64
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

import nbformat
from pydantic import Field, ValidationError, field_validator

import ms3_execute
import notebook_pdf
from contract_base import Contract

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "notebooks" / "ms4_report.md"
PDF_NAME = "CS1090A_Group34_MS4_Final_Report.pdf"
SECTIONS = (
    "Background and Motivation",
    "Problem Statement",
    "Data and EDA",
    "Methods and Models",
    "Results and Interpretation",
    "Conclusions and Discussion",
    "Broader Impact",
    "References and the use of AI",
)
LEAST_WORDS = 2000
MOST_WORDS = 2500
# THE ONLY DIGITS THE PROSE MAY TYPE ARE IN NAMES, never in a measurement.
NAMES = (
    "CS1090A",
    "MovieLens 1M",
    "Milestone 2",
    "Milestone 3",
    "Milestone 4",
    "Group 34",
    "Model 15",
)
HEADING = re.compile(r"^## (.+)$", re.MULTILINE)
WORD = re.compile(r"\S+")
TYPED_NUMBER = re.compile(r"\S*\d\S*")
# A FIGURE IS NAMED, NEVER PASTED: the marker names a figure the run saved (A.394).
FIGURE = re.compile(r"<!-- figure: ([a-z0-9_]+) -->")
LOGO_SOURCE = ROOT / "notebooks" / "milestone3.compose.toml"
LOGO = re.compile(r'<img src="data:image/png;base64,[^"]+"[^>]*>')
LOGO_MARK = "<!-- seas logo -->"


class Report(Contract):
    """A rendered report as the brief judges it: its sections, its body's length, its gaps."""

    contract: Literal["ms4-report/v1"] = "ms4-report/v1"
    sections: tuple[str, ...]
    body_words: int = Field(ge=LEAST_WORDS, le=MOST_WORDS)
    unfilled: tuple[str, ...] = Field(max_length=0)

    @field_validator("sections")
    @classmethod
    def _required_order(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if value != SECTIONS:
            raise ValueError(f"the sections must be {SECTIONS} in that order, not {value}")
        return value


def sections(markdown: str) -> tuple[str, ...]:
    """The report's second-level headings, in the order they appear."""
    return tuple(match[1].strip() for match in HEADING.finditer(markdown))


def body(markdown: str) -> str:
    """The words the brief counts: from the first section up to References, without headings."""
    start = markdown.find(f"## {SECTIONS[0]}")
    end = markdown.find(f"## {SECTIONS[-1]}")
    counted = markdown[max(start, 0) : end if end >= 0 else len(markdown)]
    return HEADING.sub("", counted)


def body_words(markdown: str) -> int:
    """How many words the body holds."""
    return len(WORD.findall(body(markdown)))


def typed_numbers(template: str) -> list[str]:
    """Every number the body types itself, outside its placeholders and the allowed names."""
    text = FIGURE.sub(" ", ms3_execute.PLACEHOLDER.sub(" ", body(template)))
    for name in NAMES:
        text = text.replace(name, " ")
    return TYPED_NUMBER.findall(text)


def fill(template: str, results: Any) -> tuple[str, tuple[str, ...]]:
    """The template with every placeholder filled from results, and those that could not be."""
    notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell(template)])
    unfilled = ms3_execute.fill(notebook, results, strict=True)
    return str(notebook.cells[0].source), tuple(unfilled)


def embed_figures(markdown: str, run: Path, results: Any) -> str:
    """Each figure marker replaced by that figure from the run, numbered and captioned.

    A FIGURE THE RUN DID NOT SAVE IS REFUSED, never left as a marker or a broken image.
    """
    titles = {each["name"]: each["title"] for each in results.get("figures", [])}
    shown: list[str] = []

    def _embed(match: re.Match[str]) -> str:
        name = match[1]
        found = sorted(run.rglob(f"{name}.png"))
        if not found:
            raise ValueError(f"the report shows figure {name}, which the run did not save")
        shown.append(name)
        data = base64.b64encode(found[0].read_bytes()).decode("ascii")
        title = titles.get(name, name.replace("_", " "))
        return (
            f'<img src="data:image/png;base64,{data}" alt="{title}" width="520">\n\n'
            f"*Figure {len(shown)}. {title}.*"
        )

    return FIGURE.sub(_embed, markdown)


def with_logo(markdown: str) -> str:
    """The Harvard SEAS logo the Milestone 3 notebook opens with, where the header marks it."""
    found = LOGO.search(LOGO_SOURCE.read_text(encoding="utf-8"))
    if found is None:
        raise ValueError(f"{LOGO_SOURCE.name} holds no SEAS logo to open the report with")
    return markdown.replace(LOGO_MARK, found[0], 1)


def judge(markdown: str, unfilled: tuple[str, ...]) -> Report:
    """The report's evidence, refused by its contract unless it meets the brief."""
    return Report(sections=sections(markdown), body_words=body_words(markdown), unfilled=unfilled)


def write(run: Path, out: Path) -> Path:
    """Render the report from run's results into out, judged before anything is written."""
    results = json.loads((run / "results.json").read_text(encoding="utf-8"))
    markdown, unfilled = fill(TEMPLATE.read_text(encoding="utf-8"), results)
    report = judge(markdown, unfilled)
    # IMAGES JOIN AFTER JUDGMENT: a figure or the logo is not prose, so it never counts as words.
    markdown = with_logo(embed_figures(markdown, run, results))
    out.mkdir(parents=True, exist_ok=True)
    (out / "ms4_report.md").write_text(markdown, encoding="utf-8")
    (out / "ms4_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    source = out / "ms4_report.ipynb"
    notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell(markdown)])
    nbformat.write(notebook, str(source))
    pdf = out / PDF_NAME
    # PROSE HAS NO CODE TO HAVE RUN: the report was judged by its own contract above, so it is
    # printed directly, never through export's executed-notebook guard.
    code = notebook_pdf.print_pdf(notebook, source.stem, pdf)
    if code != 0:
        raise SystemExit(f"ms4:report: notebook:pdf could not print {source} (exit {code})")
    return pdf


def main(argv: Sequence[str] | None = None) -> int:
    """ms4:report <run> <out>: the final report's PDF from the run ms4:execute recorded."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        raise SystemExit("ms4:report takes a run directory and an output directory")
    try:
        pdf = write(Path(args[0]), Path(args[1]))
    except ValidationError as error:
        raise SystemExit(f"ms4:report: the report does not meet the brief: {error}") from error
    print(f"ms4:report: {pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
