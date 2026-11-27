# Cleanup plan (audit only: nothing has been moved or deleted)

Audit date: 2026-11-20. Sizes from `du` (KB rounded). Rule applied: anything referenced by code, docs or tests, or under `experiments/`, `models/`, `data/raw/`, `data/splits/` is **KEEP**. Anything else is only ever *moved to an archive folder*, never deleted, and only after the owner agrees. The live-data collector is running, so do not touch `experiments/evidence/` or `data/automation_state.json` at all.

## 1. Candidates

| Item | Size | Evidence | Verdict | Reason |
|---|---:|---|---|---|
| `__pycache__/` (project root, only `run_app.cpython-312.pyc`) | 4 KB | Python bytecode cache; ignored by `.gitignore`; no references | SAFE-TO-ARCHIVE | Regenerated automatically on next launch. Zero value. |
| `scripts/__pycache__/`, `tests/__pycache__/`, `src/smart_parking/__pycache__/` | 1.4 MB, 1.0 MB, 1.2 MB | Bytecode caches, ignored by git | KEEP (low priority) | Not top-level; the running app/collector may be using them. Harmless, regenerated if removed. |
| `tmp/pdfs/` | 844 KB | `beginner-N.png` page renders from 24 Oct; no code or doc reference found | SAFE-TO-ARCHIVE | One-off preview images of the beginner PDF; the PDF itself is in `archive/superseded/reports/output_pdf/`. |
| `tmp/ui/` | 6.6 MB (94 PNGs) | Referenced by `docs/UI_QA_REPORT.md` and `docs/history/MASTER_TAKEOVER_PROMPT.md` (`tmp/ui/v4_*`); files written today by UI work | KEEP | Cited evidence and still in use. Revisit after the UI work is finished. |
| `output/` (`pdf/`, `reports/`) | 11 MB | Paths hard-coded in `scripts/build_beginner_guide.py`, `build_technical_report.py`, `build_evidence_addendum.py`, `check_technical_report.py`, `record_report_heartbeat.py` and in `docs/BRIEF_COVERAGE_MATRIX.md` | KEEP | Final deliverables (three PDFs, two report source ZIPs). |
| `outputs/` (87 entries; `output/` vs `outputs/` look like duplicates) | at least 1.8 GB (du still counting the largest subfolders) | `output/` = finished deliverables; `outputs/` = run artefacts, caches and package builds. About 66 scripts/modules reference `outputs/`, and manifests such as `outputs/source_occupancy_crops/.../frame_001.npz` point into it | KEEP the folder as is | They are not duplicates in purpose. Merging or renaming would break many paths and recorded hashes. Do not rename. |
| `outputs/demo_packages/` | about 1.6 GB | 3 scripts and 7 docs/JSON files reference it | KEEP | Demo packages recorded in `models/*package*.json`. Largest single item; see section 2 for options. |
| `outputs/smoke/` | 173 MB | Written by `--smoke` runs (`sealed_trial.smoke`); explicitly "never recorded"; recreated on demand | KEEP the folder (referenced by code); its contents are regenerable, so they could be archived later if disk space is needed | Folder is a code-defined output location. |
| `outputs/test_temp_current_copy/` | 0 KB (empty) | No reference anywhere | SAFE-TO-ARCHIVE | Empty leftover from 27 Oct. |
| `outputs/gui_validation/` | 0 KB (empty) | No reference anywhere | SAFE-TO-ARCHIVE | Empty leftover from 24 Oct. |
| `outputs/test_temp_project/` | 1 KB | Used by `scripts/run_project_tests.py` | KEEP | Test scratch folder recreated by the test runner. |
| `outputs/wave_logs/` | 14 KB | Used by `scripts/run_wave_trials.py` | KEEP | Trial logs. |
| `outputs/notebook_checks/`, `notebook_validation/`, `server_checks/`, `installation_checks/`, `offline_demo_packages/`, `training_locks/`, `test_fixtures/` | not fully measured | Each is referenced by scripts or docs (installation_checks and offline_demo_packages by 4 scripts and 11-13 docs) | KEEP | Validation evidence and offline packages cited in the provenance records. |
| `archive/superseded/launchers/RUN_ROUND1_COLLECTION.cmd`, `archive/superseded/launchers/RUN_ROUND2_COLLECTION.cmd` | 0.4 KB each | Cited in `docs/CHAMPION_CHALLENGER_PLAN.md`, `docs/history/CLAUDE_CODE_HANDOFF.md`, `data/automation_state.json` | KEEP | Collection launchers for recorded rounds; the round 2 collector may be running now. See problem 1 below. |
| `archive/superseded/launchers/RUN_LIVE_TODAY.cmd` | 0.3 KB | Cited in `docs/CHAMPION_CHALLENGER_PLAN.md` | KEEP | Documented collection launcher. Could be archived once the champion/challenger plan is closed. |
| `RUN_OVERNIGHT.cmd` | 0.2 KB | Calls `scripts/overnight_collection.py` with the original 01:00-06:00 default; no doc references found | SAFE-TO-ARCHIVE | Superseded by the `RUN_ROUND*` launchers (same script, hours-based). Archive to `archive/launchers/`. |
| `launch_parking.cmd` | 0.3 KB | The app launcher; named in README and `docs/USER_GUIDE.md` | KEEP | Main entry point. |
| `.chart-data-9o9pcX/`, `.chart-data-o0vTyk/` | 2.1 MB each | Dated 25 Oct; `chart-data-snapshot.json` and `candidate.pptx`; `.gitignore` lists `/.chart-data-*/` | SAFE-TO-ARCHIVE | Tool-generated chart exports; no reference in code or docs. |
| `.chart-data-h0NVwq/`, `.chart-data-sokt2m/` | 0 KB (empty) | Same pattern, empty | SAFE-TO-ARCHIVE | Empty leftovers. |
| `.ruff_cache/` | 5 KB | Linter cache, regenerated | SAFE-TO-ARCHIVE | Disposable. |
| `.cache/` | 273 MB | Holds `OFFLINE-INSTALL-*` and `JUPYTER-OFFLINE-*` environments; 44 modules/scripts use `.cache/` paths; `run_app.py` writes `startup_error.log` here | KEEP | Contains the offline environments referenced by docs/reports. |
| `.ipython/`, `.jupyter/`, `.tours/` | 117 KB, 1 KB, 12 KB | `.tours` holds the viva tours (`viva-*.tour`) from 16 Nov; ipython/jupyter are Jupyter state | KEEP | Small, and `.tours` is deliberate project content. |
| `dependencies/` (`offline_app` 200 MB, `offline_jupyter` 48 MB, `python` 109 MB, `wheels` 80 MB) | 437 MB | Install sources named in `docs/OFFLINE_APP_SETUP.md`, `requirements-*.txt` | KEEP | Needed to rebuild the environment offline. |
| `reports/` | 28 MB | Referenced by docs, scripts (`reports/tables/verified_metrics.csv` feeds the Status tab) | KEEP | Live inputs. |
| `data/`, `models/`, `experiments/` | not touched | Protected locations | KEEP | Raw data, splits, checkpoints and the experiment registry are never cleanup targets. |
| `.git/` | 113 MB | Repository history | KEEP | |
| `docs/history/USER_GUIDE_20261026_previous.md` | 9 KB | Copy of the old user guide made on 2026-11-20 before the rewrite | KEEP | Safety copy of replaced content. |

## 2. Space summary

| Verdict | Items | Approx. size |
|---|---|---:|
| SAFE-TO-ARCHIVE | root `__pycache__`, `tmp/pdfs`, two empty `outputs/` folders, `RUN_OVERNIGHT.cmd`, two `.chart-data-*` exports (+2 empty), `.ruff_cache` | about 5 MB in total |
| KEEP | everything else | 2.5 GB or more |

The tidy-up gains are tiny. The real disk use is `outputs/demo_packages` (1.6 GB), `outputs/smoke` (173 MB) and `.cache` (273 MB). Those are evidence or environments, so any reduction there is a decision for the owner and supervisor, not part of this audit. If space ever becomes a problem, ask first about `outputs/smoke` (regenerable by `--smoke`).

## 3. Problems found while auditing (not cleanup items)

1. **`archive/superseded/launchers/RUN_ROUND2_COLLECTION.cmd` contains a corrupted path.** The `--out` argument has a stray control character (ESC, byte 0x1B) where `\e` should be, so it reads `experimentsvidence\CC-ROUND2\collections` instead of `experiments\evidence\CC-ROUND2\collections`. Launching it as written would write to the wrong folder. The existing `experiments/evidence/CC-ROUND2/` suggests the collector was started another way. This file was left untouched; fix it only when the collector is not running.
2. `docs/BRIEF_COVERAGE_MATRIX.md` quotes the old user guide as "171 lines". The guide has been rewritten, so that figure is now out of date.

## 4. How to archive later (when the owner agrees)

1. Stop the collector and confirm `data/automation_state.json` shows no active jobs.
2. Create `archive/cleanup_20261120/` in the project folder.
3. Move (do not delete) only the SAFE-TO-ARCHIVE items above, keeping their relative paths.
4. Run the tests (`-m unittest discover -s tests`) and launch the app once to confirm nothing broke.
5. Keep the archive folder for at least one full term before any permanent removal, and only with explicit written approval.
