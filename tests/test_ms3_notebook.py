# tests/test_ms3_notebook.py
"""The Milestone 3 notebook runs top to bottom and the slides render from its run (A.371, A.372).

The notebook is executed as ms3:execute executes it, in batch in a fresh kernel by nbclient, on
tables this test writes; its sections, its results and its figures are read back, and the
slides are rendered from that same run.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

import nbformat
import pytest
from ms2_fixture import MOVIES, RATINGS, USERS

import ms3_execute
import ms3_slides
import notebook_compose
from nonvacuous import nonempty

SECTIONS = ("Project question", "EDA", "Baseline model", "Results", "The modeling pipeline")
FIELDS = (
    "windows",
    "rating_shares",
    "per_user",
    "per_movie",
    "months",
    "movie_mean_spread",
    "user_means",
    "genres",
    "by_gender",
    "by_age",
    "validation_buckets",
    "tuning",
    "chosen",
    "scores",
    "rmse_by_history",
    "baseline_gain_over_mean_percent",
    "intervals",
    "cuts",
    "figures",
)
MODELS = ("global mean", "user mean", "movie mean", "bias, no penalty", "ridge bias baseline")


def _data(directory: Path) -> Path:
    folder = directory / "ml-1m"
    folder.mkdir()
    for name, rows in (("ratings.dat", RATINGS), ("users.dat", USERS), ("movies.dat", MOVIES)):
        (folder / name).write_bytes(("\n".join(rows) + "\n").encode("latin-1"))
    return folder


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> tuple[Any, dict[str, Any], Path]:
    directory = tmp_path_factory.mktemp("ms3")
    out = directory / "run"
    # A few synthetic ratings: a group they lack reads as not measured (A.375).
    executed = ms3_execute.execute(ms3_execute.NOTEBOOK, _data(directory), out, strict=False)
    notebook = nbformat.read(executed, as_version=4)
    found: dict[str, Any] = json.loads((out / "results.json").read_text(encoding="utf-8"))
    return notebook, found, out


def test_the_notebook_opens_with_the_group_and_a_table_of_contents() -> None:
    notebook = nbformat.read(ms3_execute.NOTEBOOK, as_version=4)
    opening = notebook.cells[0].source
    assert "Canvas project group 34" in opening
    assert "Table of contents" in opening
    for section in nonempty(SECTIONS):
        assert f"]({'#' + section.lower().replace(' ', '-')})" in opening


def test_every_section_the_milestone_requires_is_present_in_order() -> None:
    notebook = nbformat.read(ms3_execute.NOTEBOOK, as_version=4)
    # MILESTONE 3'S OWN CELLS (A.383): Part I is the Milestone 2 notebook whole, its cells ids
    # ms2-NNN, and its sections are proved by test_ms2_notebook, so they are not counted here.
    headings = [
        line[2:].strip()
        for cell in notebook.cells
        if cell.cell_type == "markdown" and not str(cell.id).startswith("ms2-")
        for line in cell.source.splitlines()
        if line.startswith("# ")
    ]
    assert [h for h in headings if h in SECTIONS] == list(SECTIONS)


def test_the_committed_notebook_carries_no_outputs() -> None:
    notebook = nbformat.read(ms3_execute.NOTEBOOK, as_version=4)
    code = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert all(not cell.get("outputs") for cell in nonempty(code))


def test_the_notebook_runs_and_records_every_result(run: tuple[Any, dict[str, Any], Path]) -> None:
    notebook, found, _ = run
    errors = [
        output
        for cell in notebook.cells
        if cell.cell_type == "code"
        for output in cell.outputs
        if output.output_type == "error"
    ]
    assert errors == []
    assert [field for field in FIELDS if field not in found] == []
    assert tuple(found["scores"]) == MODELS
    assert len(found["tuning"]) == 25


def test_the_test_window_is_never_scored(run: tuple[Any, dict[str, Any], Path]) -> None:
    _, found, _ = run
    for scored in nonempty(found["scores"].values()):
        assert scored["overall"]["ratings"] == found["windows"]["validation"]


def test_every_figure_is_titled_with_labelled_axes(run: tuple[Any, dict[str, Any], Path]) -> None:
    _, found, out = run
    assert len(found["figures"]) == 9
    for figure in nonempty(found["figures"]):
        assert figure["title"] and figure["x"] and figure["y"]
        assert (out / "figures" / f"{figure['name']}.png").is_file()


def test_the_slides_render_the_second_half_from_the_run(
    run: tuple[Any, dict[str, Any], Path], tmp_path: Path
) -> None:
    _, _, out = run
    pdf = ms3_slides.render(out, tmp_path)
    pages = re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes())
    assert len(pages) == ms3_slides.SLIDES


def test_the_slides_refuse_a_run_without_its_figures(
    run: tuple[Any, dict[str, Any], Path], tmp_path: Path
) -> None:
    _, found, _ = run
    (tmp_path / "results.json").write_text(json.dumps(found), encoding="utf-8")
    with pytest.raises(SystemExit, match="ms3:execute"):
        ms3_slides.render(tmp_path, tmp_path / "out")


def test_the_test_window_is_milestone_2s(run: tuple[Any, dict[str, Any], Path]) -> None:
    """A.373: Milestone 2's test window stays whole; training and validation split the rest."""
    _, found, out = run
    ms2 = json.loads((out / "ms2-results.json").read_text(encoding="utf-8"))
    windows = found["windows"]
    assert windows["test"] == ms2["split"]["test"]
    assert windows["train"] + windows["validation"] == ms2["split"]["train"]
    assert found["cuts"]["test"] == ms2["split"]["cutoff"]
    audit = ms2["split_audit"]["windows"]
    assert windows["train"] == audit["train"]["ratings"]
    assert windows["validation"] == audit["validation"]["ratings"]
    baseline = found["scores"]["ridge bias baseline"]
    assert {"per_star", "macro_star", "macro_user"} <= set(baseline)


# Numbers a Milestone 3 markdown cell may state by hand, each with why it is no run result.
STATED = {
    "2.4": "the title rule's height in points",
    "0.7": "the evaluation protocol's validation quantile",
    "95%": "the confidence level of every interval, a design choice",
    "5.6%": "Milestone 2's submitted 1-star share of all ratings",
    "47.7%": "Milestone 2's submitted share of test ratings from new users",
}
NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+|\d*\.\d+%?|\d+%")


def test_a_placeholder_is_filled_from_the_results_and_a_wrong_one_is_named() -> None:
    """A.375: a placeholder takes its value and format from results; a wrong pointer is named."""
    v4 = nbformat.v4
    results = {
        "windows": {"train": 700144, "validation": 100020},
        "cuts": {"test": 975768738},
        "spread": [{"from": 1.0, "sd": 1.1162}, {"from": 5.0, "sd": None}],
    }
    text = (
        "{{/windows/train|,}} then {{/windows/validation over /windows/train|.1%}} on "
        "{{/cuts/test|date}}; {{/spread/from=1/sd|.2f}}, {{/spread/from=5/sd|.2f}}, "
        "{{/spread/from=500/sd|.2f}}, {{/windows/train plus /windows/validation|,}}"
    )
    notebook = v4.new_notebook(cells=[v4.new_markdown_cell(text)])
    assert ms3_execute.fill(notebook, results, strict=False) == []
    assert notebook.cells[0].source == (
        "700,144 then 14.3% on 2000-12-02; 1.12, (not measured), (not measured), 800,164"
    )
    absent = "{{/windows/tset|,}}"
    strict = v4.new_notebook(cells=[v4.new_markdown_cell(absent)])
    assert ms3_execute.fill(strict, results, strict=True) == [absent]
    malformed = "{{/windows/train|.2q}}"
    lenient = v4.new_notebook(cells=[v4.new_markdown_cell(malformed)])
    assert ms3_execute.fill(lenient, results, strict=False) == [malformed]


def test_the_prose_states_no_result_number_by_hand() -> None:
    """A.375: every result number in a Milestone 3 markdown cell is a placeholder."""
    spec_path = ms3_execute.NOTEBOOK.with_suffix(".compose.toml")
    spec = tomllib.loads(spec_path.read_text(encoding="utf-8"))
    prose = [
        cell["source"]
        for part in spec["parts"]
        for cell in part.get("cells", [])
        if cell["kind"] == "markdown"
    ]
    assert len(prose) > 10, len(prose)
    typed = {n for text in prose for n in NUMBER.findall(ms3_execute.PLACEHOLDER.sub("", text))}
    assert sorted(typed - set(STATED)) == [], sorted(typed)


def test_the_notebook_is_what_its_compose_spec_composes() -> None:
    """A.373: the notebook is the title, the question, the Milestone 2 cells, then Milestone 3."""
    spec_path = ms3_execute.NOTEBOOK.with_suffix(".compose.toml")
    spec = tomllib.loads(spec_path.read_text(encoding="utf-8"))
    assert spec["output"] == "notebooks/milestone3.ipynb"
    composed = notebook_compose.compose(spec)
    assert ms3_execute.NOTEBOOK.read_text(encoding="utf-8") == composed
