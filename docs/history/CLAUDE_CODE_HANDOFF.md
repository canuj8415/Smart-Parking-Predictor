# Claude Code handoff — Smart Parking Occupancy and Vehicle Flow Predictor

Written 2026-11-19 at the end of a long Claude (Cowork) session. Read this first, then `data/automation_state.json` (`next_actions`) and the last rows of `experiments/EXPERIMENT_REGISTRY.csv`.

## 1. What the project is
Python/Jupyter final-year project at `D:\deep learning\project001`. Problem statement: detect vehicles, segment parking spaces, classify occupancy and forecast availability using YOLO / Faster R-CNN with ResNet, and visualise 2D (and where appropriate 3D) convolutions.
Owner: Anuj Chouhan (GitHub user canuj8415). Works in short, direct, iterative steps; wants no unrequested additions, plain-language explanations, and skills used proactively.

## 2. Environment
- Windows Python: `D:\deep learning\.venv\Scripts\python.exe` (3.12.10, torch 2.14). Tests: `python scripts\run_project_tests.py` (plain `unittest discover` fails one import unless PYTHONPATH=src).
- App: `run_app.py` / `launch_parking.cmd`. Real run 17 Nov: 68 free / 32 occupied / 0 unknown, 34 cars, 2.53 s.
- Git: commit as `git -c user.name=canuj8415 -c user.email=canuj8415@gmail.com`. `experiments/results/<RUN-ID>` is gitignored, so use `git add -f`. Never stage `outputs/`, `data/raw/`, `models/checkpoints/`, `models/pretrained/` or any `private_runtime`.
- `data/automation_state.json` is stored byte for byte (`-text`) with CRLF line endings, indent 2 and ensure_ascii=True. Write it back in exactly that format.
- Never commit six stat-only CRLF/LF files: `validation_report.json`, `uci-parking-birmingham.html`, two `verification.json`, notebook 01, `references.bib`.
- Latest commits: 58548a3 (round 1 recorded), 33e75ee (round 1 sealed), 319db3a (champion/challenger loop). Untracked: `archive/superseded/launchers/RUN_LIVE_TODAY.cmd`, `RUN_OVERNIGHT.cmd` (obsolete launchers; keep them, do not delete).

## 3. Hard rules (never break)
- Closed data, never open or use: ACPDS TEST, consumed or quarantined PKLot groups, Birmingham TEST, and the Singapore final `SG-FINAL-20261027T105114261864Z` (interval 2026-10-26T10:00Z to 2026-10-27T10:51Z; never rerun, rescore, refit, repair or use for selection). Never run the legacy `scripts/train_segmentation.py`.
- DEV sets are reused, so DEV results are never independent evidence. Never claim universal accuracy. Singapore feed counts are not camera or segmentation ground truth.
- Poll the Singapore feed at most once a minute; no backfill; never invent scores.
- Never delete files or verified artifacts: archive instead. No purchases, credentials, private cameras or external publishing.
- Every counted trial follows the sealed-trial workflow (section 5). Do not run Singapore collection and training on Windows at the same time (that caused a MemoryError in trial 118).

## 4. Status: 121 recorded trials
- Trials 116–120:
  - 116: label reconstruction IoU 0.966 (label check, not model accuracy).
  - 117: frozen-feature probe IoU 0.305, insufficient.
  - 118: encoder adaptation, PKLot 0.715 vs 0.586 and ACPDS 0.617 vs 0.583. Gain +0.034 is below the 0.05 gate, so FAIL. Segmentation research is now FROZEN.
  - 119: MLP one-factor study, balanced accuracy 0.975 vs persistence 0.924.
  - 120: CPU benchmark. Faster R-CNN 11.3 s median, Mask R-CNN 8.5 s, region model 0.08 s, peak 680 MB.
- Trial 121 `CC-ROUND1-20261117T064118Z` (champion/challenger round 1): **0 scored pairs** because the 26 h collector (`archive/superseded/launchers/RUN_ROUND1_COLLECTION.cmd`) was never started. Recorded as a procedural KEEP_CHAMPION, not evidence. It is consumed: never rescore it.
- SG-FINAL (read only): the learned ridge had MAE 6.199 vs persistence 7.339 (15.5% better), but failed the worst-origin gate (+0.515 > 0.5). Not promoted.
- Prospective persistence baseline: 78,315 scores, MAE 6.138 spaces.
- Requirements: 41 Tested, 1 Verified, 11 In progress, 2 Not started, 3 Blocked.
- Problem-statement fit:
  - Met: detection, ResNet, occupancy, convolution visuals.
  - Partial: segmentation.
  - Weakest: forecasting.
  - Partial, blocked by the missing brief: vehicle flow.

## 5. Sealed-trial workflow (skill `smart-parking-sealed-trial`)
0. Read the state, the registry and `git status`.
1. Write `protocol.json` with the hypothesis, seed, fixed config, a pre-registered numeric decision rule and SHA-256 of code and inputs, BEFORE reading any data.
2. Run bounded: set the active job in the state, clear it in `finally`, re-check hashes, do a `--smoke` run first.
3. Record `run.json`, one registry row, a state update (counter, run id, next_actions), docs (PROJECT_PROGRESS, IMPLEMENTATION_STATUS, TEST_RESULTS, AUTONOMOUS_PROGRESS, MODEL_PROVENANCE) and REQUIREMENTS only where the evidence supports it.
4. Run the tests, `git diff --cached --check`, and commit only the intended files.

## 6. Champion/challenger "safe switch" (docs/CHAMPION_CHALLENGER_PLAN.md)
- Code:
  - `src/smart_parking/champion_challenger.py` (6 tests in `tests/test_champion_challenger.py`).
  - `scripts/run_champion_challenger_round.py` (`--seal` / `--run`).
  - `scripts/replay_champion_challenger_dryrun.py`; its dry run found the old history too sparse (1 usable origin).
- Champion = persistence. Challenger = residual ridge, strength 0.1 (`singapore_ridge.fit_residual_ridge`).
- Promotion rule: ≥24 h, ≥10,000 pairs, ≥200 car parks, ≥5% lower MAE, origin-cluster bootstrap 95% CI above 0, and ≤25% of car parks worse by more than 1 space. The first switch needs the user's OK. Nothing is deleted; rounds are appended to `models/champion_challenger/rounds.jsonl`.
- Collector: `scripts/overnight_collection.py --start now --hours 26 --every 15 --out ...` (it has a `--hours` option). `archive/superseded/launchers/RUN_ROUND1_COLLECTION.cmd` writes to `experiments/evidence/CC-ROUND1/collections`.

## 7. Next actions, in order
1. **Round 2:**
   - Change the runner so it refuses to record when evaluation pairs = 0 or when no collection `status.json` exists.
   - Make the run id and evidence folder `CC-ROUND2-*`.
   - Use a new seed.
   - Create `archive/superseded/launchers/RUN_ROUND2_COLLECTION.cmd` and have the user start it.
   - Verify that the first ticks completed.
   - Seal the protocol once collection is confirmed running.
   - Run the round after ≥24 h 45 min, then report.
2. **Turn off the old scheduled task "Smart Parking round 1 watcher":** the user must do this; the agent was not permitted to.
3. **Register Singapore LTA traffic images as a new source** (SRC id, licence, receipt) before any use. Melbourne bay sensors have conflicting licences, so resolve that first. NSW is excluded (it needs a key).
4. **Blocked on the user:** university brief and marking documents (AUD-01/02/03), which block DET-02 and FLOW-01; the user's own INDIVIDUAL_WORK_LOG entries; whether `D:\github-upload\UPLOAD-TO-GITHUB` ran on 16 Nov.
5. **Remaining steps:**
   - Offline package (OFF-01 / PKG-01).
   - Report: `reports/overleaf`, 12 pages, compiles.
   - Diagrams and demo.
   - Deck `archive/superseded/presentations/smart_parking_walkthrough_v003.pptx`.
   - Viva tours in `.tours/`.
   - Notebook 14.
   - Mock viva.
   - Final verification.
