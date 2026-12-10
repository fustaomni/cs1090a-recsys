# MovieLens 1M: predicting a later star rating from earlier ratings

**CS1090A Introduction to Data Science**, Harvard University, Fall 2026
**Canvas project group 34:** Thanh Phong Le and Sandra Palomo
**Instructors:** Pavlos Protopapas, Kevin Rader, and Chris Gumb
**TF mentor:** Sukanya Krishna

## The question

Using only the ratings submitted before 2 December 2000, can a model predict the star rating of
each later MovieLens 1M rating with a lower root-mean-square error (RMSE) than a regularised
user-and-movie bias baseline, overall and for users who are new after that date? Every
difference is reported with a 95% interval from a bootstrap that resamples users, and a
challenger counts as better only under a decision rule fixed before any result was seen.

## The answer

| Test window (200,045 ratings, read once) | RMSE | MAE |
| --- | ---: | ---: |
| training mean | 1.1043 | 0.9195 |
| ridge bias baseline | 0.9482 | 0.7486 |
| ordinal regression, the best challenger on validation | 0.9508 | 0.7531 |

The baseline beats the training mean by 0.156 RMSE (95% interval -0.168 to -0.144). Of fifteen
challengers, none beat the baseline under the decision rule, and the best one on validation did
not transfer to the test window (verdict: Inconclusive), so the ridge baseline is the final
model. The notebook explains, model by model, why each challenger's error is higher or lower.

## Milestone 4 deliverables

- `notebooks/cs1090a_ms4_main_group34.ipynb`: the main notebook. It holds the Milestone 3
  notebook (with Milestone 2 inside it) appended whole, then Milestone 4: fifteen challengers,
  the diagnostics behind each one's result, the single read of the test window, and the Wrap-up.
- The final report and the notebook's PDF are submitted on Canvas.

## Repository layout

| Path | What it holds |
| --- | --- |
| `notebooks/` | the milestone notebooks and the compose specs they are built from |
| `scripts/` | every computation as a pure, tested function (for example `wrangling.py`, `milestone3.py`, `moe.py`, `ms4_models.py`) |
| `tests/` | the pytest suite that gates every change |
| `site/` | the project site |
| `contracts/`, `context/` | the data pin, the policies and the project plan |

## Reproduce the notebook

Requirements: [mise](https://mise.jdx.dev/), [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
uv sync --locked
mise run run data:fetch
mise run run test
mise run run ms4:execute -- .artifacts/data/ml-1m out
mise run run notebook:pdf -- out/cs1090a_ms4_main_group34.ipynb out/cs1090a_ms4_main_group34.pdf
```

`data:fetch` downloads MovieLens 1M from GroupLens and verifies it against the pinned checksum
in `contracts/data-pin.toml`; the data itself is not stored in this repository. `ms4:execute`
runs the notebook top to bottom in a fresh kernel. Its only random steps are seeded, so every
run reproduces the same numbers.

## Data

F. M. Harper and J. A. Konstan, "The MovieLens Datasets: History and Context", ACM Transactions
on Interactive Intelligent Systems 5(4), 2015. MovieLens 1M is distributed by GroupLens Research
under its own terms of use: https://grouplens.org/datasets/movielens/1m/
