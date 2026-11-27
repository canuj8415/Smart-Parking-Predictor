# Individual work log

- **Name:** Anuj Chouhan
- **SAP ID:** 590015092
- **Batch:** 22
- **Programme:** B.Tech CSE (AIML)
- **Project:** Smart Parking Occupancy and Vehicle Flow Predictor (Deep Learning Project 52)
- **GitHub:** canuj8415

How to use: the first three columns are taken from docs/PROJECT_PROGRESS.md and the project
records. The last column is for the student only. Write what you personally did, ran, decided or
debugged on that date, or leave "-" if nothing. Nothing in that column has been filled in for you.

| Date | Milestone | Evidence (project record) | My own contribution (student to confirm) |
|---|---|---|---|
| 2026-10-24 | Brief received; Python/Jupyter workflow chosen; sources researched; Birmingham data prepared | docs/SOURCE_REGISTRY.md; docs/PROJECT_PROGRESS.md | |
| 2026-10-24 | Desktop app, vehicle detection, occupancy segmentation, LSTM and VAE first runs | docs/PROJECT_PROGRESS.md; docs/UI_TEST_LOG.md | |
| 2026-10-25 | Transfer-region development, gate counting, forecast target times | docs/PROJECT_PROGRESS.md; docs/GATE_FLOW_GUIDE.md | |
| 2026-10-25 | Frozen occupancy classifier and detector fusion; technical report compiled | docs/OCCUPANCY_FINAL_GUIDE.md; reports/technical_report_v003 | |
| 2026-10-25 | Excel progress report; offline demo and fresh offline install verified | docs/history/OFFLINE_DEMO.md; docs/INSTALLATION_READINESS.md | |
| 2026-10-26 | Fresh ACPDS/PKLot development data; once-only paired occupancy final | docs/OCCUPANCY_FINAL_GUIDE.md | |
| 2026-10-26 | Singapore forecasting: frozen prospective issuer and final scorer | docs/SINGAPORE_FINAL_RESULT.md | |
| 2026-10-27 | Region-segmentation experiments (FPN, guarded SGD, mixed source); evidence addendum | docs/history/REGION_FPN_EXPERIMENT_GUIDE.md; reports/evidence_addendum_20261027 | |
| 2026-11-16 | ACPDS TRAIN-only diagnostics; Windows verification and dependency audit | docs/PROJECT_PROGRESS.md (2026-11-16 entries) | |
| 2026-11-20/21 | Sealed trials run and recorded | docs/TRIALS_NOV21_RESULTS.md | |
| 2026-11-21 | Final deck, teaching guide, technical report draft and README finalised | reports/presentations; reports/teaching; reports/overleaf | |

AI assistance is disclosed in docs/AI_ASSISTANCE_LOG.md. The detailed assistant-side log
from the earlier project phase is kept below unchanged.

---

## Earlier assistant-side log (retained)

Dates use Asia/Calcutta. Do not infer student participation from assistance work.

| Date | Actor | Actual activity | Evidence / outcome |
|---|---|---|---|
| 2026-10-24 | Student | Supplied master brief and autonomous-research add-on | Attached instructions; no implementation contribution inferred |
| 2026-10-24 | Student | Explicitly specified Python/Jupyter as required workflow | Conversation correction; earlier C++/Java plan superseded |
| 2026-10-24 | Codex assistance | Inspected available hardware/tools and prepared project plan | Initial checkpoint 3bb7090; prior work retained |
| 2026-10-24 | Codex assistance | Researched primary dataset/model/paper sources and access restrictions | SOURCE_REGISTRY.md; source_manifest.csv |
| 2026-10-24 | Codex assistance | Downloaded and inspected UCI Birmingham ZIP/CSV | Actual timestamp/hashes and 35,717 rows; no other datasets acquired |
| 2026-10-24 | Codex assistance | Replaced temporary data utilities with Python and made Jupyter lesson | src/smart_parking/data.py; scripts; notebook |
| 2026-10-24 | Codex assistance | Ran integrity tests and real-data preparation | Six tests pass; 35,116 accepted observations and 601 quarantine records |

Concepts introduced to student: images as tensors, neuron arithmetic, source
traceability and chronological splitting. Mastery is not assessed. The next
student task is to explain why randomly shuffling a time series leaks future
information and identify one car park without final test coverage.

No student-authored code, student-run training, unaided debugging or completed
model experiments are recorded. Add these only after they actually happen.

## Product milestone — 24 October 2026

- Student: supplied exact core product definition and authorized the Singapore
  public feed under its displayed licence terms. No implementation mastery inferred.
- Codex assistance: acquired/verified original PKLot images/XML, model weights and
  public live snapshots; built the local Python/Jupyter application and source records.
- Codex assistance: executed real classifier/segmentation/LSTM/VAE training and
  synthetic MLP teaching training, saved predictions/curves/checkpoints and failures.
- Codex assistance: 17 tests pass; actual image and video-codec integration,
  executed product notebook and network-disabled-process verification performed.
- Student: stopped desktop control using Escape. Further computer-use interaction ceased.

Next student exercise: identify detection/classification/segmentation outputs,
explain a yellow slot, change a confidence threshold and interpret the result.
No student personal code changes, unaided testing or independent viva assessment
have occurred yet.

## Resumed desktop checks — 24 October 2026

- Student: explicitly renewed authorization to use the now-free laptop.
- Codex assistance: reproduced/fixed stale displayed counts and mismatched saved
  previews; blocked input/canvas changes during work; improved readability and
  chart/status layout. Both detectors and forecast/convolution views inspected.
- Codex assistance: obtained a third genuine Singapore snapshot through the app;
  all 23 automated tests passed. Native export-dialog typing remains unverified.
- No student unaided implementation or mastery assessment inferred.


16Nov2026: Student directed the session (asked for the plan, authorised Windows runs and all steps). Implementation that day was AI-generated; see AI_ASSISTANCE_LOG.md. Student-authored work for this date: none recorded yet.
