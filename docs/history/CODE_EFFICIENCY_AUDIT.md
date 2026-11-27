# Code efficiency audit (2026-11-20)

## Method

- I parsed every top-level `def` and `class` in `src/smart_parking/*.py` (111 modules) and `scripts/*.py` (275 scripts) with `ast`. That is 1,163 names. Dunder names and `main` were skipped.
- I counted whole-identifier occurrences of each name across `src/`, `scripts/`, `tests/`, `notebooks/` and `docs/` (`.py .md .ipynb .txt .json .toml .cfg .yml .yaml .csv`), plus `experiments/EXPERIMENT_REGISTRY.csv`. The registry was read only; nothing under `experiments/`, `data/` or `models/` was changed.
- A name counts as dead when its only occurrence is its own definition.
- Limit: a name that is used only inside its own module counts as referenced, which is correct. A name that is mentioned only in prose (docs) also counts as referenced and is kept on purpose. Calls made through `getattr` or strings are not detected.

## Unreferenced definitions

| Location | Name | References | Verdict | Reason |
|---|---|---|---|---|
| `src/smart_parking/neural_basics.py:61` | `sigmoid_neuron` | 0 outside its definition | **KEEP** | `docs/BRIEF_COVERAGE_MATRIX.md` lists `neural_basics.py` as the evidence for brief item 4 ("sigmoid neurons"), and this function is the sigmoid neuron itself. Removing it would weaken a "Met" brief item. Better fix: add a one-line test, or use it in notebook 14. |

No other top-level definition in the scanned files has zero references. **Nothing was removed.** The sealed or forbidden files (the champion/challenger round, `singapore_*`, `trial_*`, `sealed_trial`, `brief_*`, `mlp*`, `training`, `generative`, `forecasting`, `uvg`, `vision`) were scanned but would not have been edited in any case.

## Simplification opportunities (allowed files: app.py, live_history.py, project_status.py)

| File | Spot | Opportunity | Applied? |
|---|---|---|---|
| `project_status.py` | `measured_metrics` | `models/uvg_detector_development.json` is parsed 4 times and `models/performance_benchmark.json` twice. They could be read once into a dict. | No. The files are small (milliseconds each), and per-metric error isolation (a missing key reports "not available" for that row only) would have to be rebuilt. |
| `live_history.py` | `filter_rows` | Could be a single comprehension with a helper for the timestamp parse. | No. The current loop is just as readable, and a comprehension needs a try/except helper anyway. |
| `app.py` | `_fit_tabs` | Builds a `tkfont.Font` on every `<Configure>` event. It could be cached once. | No. The cost is negligible next to the Tk layout work. |
| `app.py`, `live_history.py`, `project_status.py` | whole files | Checked for `range(len())`, `== None`, `.keys()` iteration, `os.path` and `sorted()[0]`. None found. | n/a |

Verdict: the code base is already lean. The dead-code scan found one intentional teaching function, and no stdlib or one-liner replacement gives a measurable gain.
