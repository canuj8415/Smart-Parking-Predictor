# Safe-switch forecasting loop (champion / challenger) — design, 17 November 2026

Plain-English goal: the app keeps using the best proven forecaster (the **champion**). A copy (the
**challenger**) is trained on everything collected so far, then both make forecasts at the same moments
on live data neither has seen. The challenger replaces the champion only if it wins clearly; otherwise it is
archived with its scores. Nothing is ever deleted.

## What it learns from

- Source: SRC-LIVE-001 only (Singapore data.gov.sg car-park availability, Singapore Open Data Licence 1.0).
  Aggregate counts per car park: this loop teaches **forecasting only**, never the camera models.
- Collection: `archive/superseded/launchers/RUN_LIVE_TODAY.cmd` (every 15 min) or later schedules, each snapshot with raw JSON + receipt.
- Never used: the consumed final interval of SG-FINAL-20261027T105114261864Z (excluded from training and
  scoring), Birmingham TEST, any backfilled period.

## Round structure (one round = one recorded trial)

1. **Seal** `protocol.json` before fitting: training cut-off time T0, the challenger recipe, the scoring window,
   the margin, seeds, and SHA-256 of code and the observation file as of T0.
2. **Fit** the challenger on observations with `observed_at < T0` only, using the existing
   `smart_parking.singapore_ridge.fit_residual_ridge` (residual ridge on recent-change and time-of-day features,
   strength 0.1, no search over settings).
3. **Freeze** both forecasters. At every snapshot after T0, each issues a forecast for every car park,
   using only data available at that moment.
4. **Score** each forecast once, on the same car park's first fresh observation 20–45 minutes later (the same
   rule as the existing prospective ledger). Missing targets get no score, never a zero.
5. **Decide** after the window closes (pre-registered rule below), record, commit.

## Pre-registered decision rule

- Window: at least **24 hours** after T0 **and** at least **10,000 matched forecast pairs** across at least
  **200 car parks**. If the window ends short of either, the round is reported as *inconclusive*, with no switch.
- **Promote** the challenger only if, on the matched pairs:
  - its mean absolute error is at least **5% lower** than the champion's, and
  - the paired bootstrap 95% interval of (champion error − challenger error) is above zero, and
  - no more than **25%** of car parks with ≥ 20 pairs get worse by more than 1 space.
- Otherwise **archive** the challenger with its scores; the champion stays.
- The first switch of the model the app uses waits for the user's explicit OK, as the user asked.

## Starting point

- Champion: persistence ("available spaces stay as they are now"), cumulative error about **6.14 spaces**
  over 78,315 scored forecasts (summary.json, 16 Nov 10:36 UTC).
- Challenger round 1: residual ridge as above. Earlier SG-RIDGE / SG-LAD studies are prior evidence only;
  their final was consumed and is not reused.

## What this will and won't show

- Will show: whether a learned model beats "stays the same" on genuinely future Singapore data.
- Won't show: camera accuracy, accuracy elsewhere, or a percentage "accuracy" (errors are reported in spaces).

## Images "on the side"

Live camera images (Singapore LTA traffic cameras, a candidate in history/LIVE_SOURCE_CANDIDATES.md) carry no labels, so
they cannot train or score the occupancy or detection models by themselves. Image training continues only on
labelled datasets (PKLot, ACPDS TRAIN); collected live images could be labelled later to build a fresh,
independent test set, which is the project's most valuable missing evidence.

## 2026-11-17 — loop code built and dry-run on existing history

- Code: `src/smart_parking/champion_challenger.py` (causal pair builder, paired forecasts, origin-cluster bootstrap, pre-registered rule, append-only archive). 6 tests in `tests/test_champion_challenger.py` pass.
- Dry run: `scripts/replay_champion_challenger_dryrun.py` -> `reports/champion_challenger_dryrun.json`. **Not a counted trial, not promotion evidence.** Train = history before 2026-10-26T09:00Z; replay = history after 2026-10-27T11:51Z; the consumed SG-FINAL interval (+1 h guard) is excluded and was not rescored.
- Result: the plumbing works end to end, but the old history is too sparse to judge anything. Only 1 replay origin had both a 10-45 min earlier snapshot and a 20-45 min later one (2,117 pairs, 0 h span). On that single origin persistence MAE 3.27 vs ridge 4.04 (ridge worse). Decision `KEEP_CHAMPION` (fails span, pairs, gain, CI, worse-car-park checks).
- Lesson: a fair round needs snapshots every 15 min for at least 24 h. That is what `archive/superseded/launchers/RUN_LIVE_TODAY.cmd` collects; round 1 is sealed only after that data exists.

## 2026-11-19 — round 1 CC-ROUND1-20261117T064118Z completed with no evaluation data

- The scheduled check ran `scripts/run_champion_challenger_round.py --run CC-ROUND1-20261117T064118Z` after the earliest-run time. The fresh collection (`archive/superseded/launchers/RUN_ROUND1_COLLECTION.cmd`) had never run: no `experiments/evidence/CC-ROUND1/collections/status.json`, newest feed row 2026-11-17T05:30Z (before the seal).
- The runner did not refuse; it scored **0 pairs** (59,398 training pairs fitted) and wrote `run.json` with `KEEP_CHAMPION` ("no scored pairs").
- Meaning: a procedural KEEP under the pre-registered rule (min 24 h, 10,000 pairs, 200 car parks all failed). It is **not** evidence that ridge is worse or better; no persistence or ridge MAE exists for this round. Aggregate Singapore counts only; not camera accuracy.
- Persistence stays live; challenger archived; round consumed and must not be re-run. Round 2 needs collection verified running first, then a new seal; the runner should be made to refuse on 0 pairs (code change, new hash, new seal).
