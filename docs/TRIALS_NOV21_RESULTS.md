# Sealed trials of 21 Nov 2026 (brief gaps) and champion/challenger round 2

Each trial was sealed (protocol.json with hashes and a numeric rule) before data was read, smoke-tested, run once, and recorded (run.json + registry row + state). Folders: `experiments/results/<RUN-ID>/`. Recorded runs now total 130.

| Trial | Run ID | Data | Key result | Verdict under its rule | What it does NOT show |
|---|---|---|---|---|---|
| Round 2 forecast | CC-ROUND2-20261119T181312Z | Fresh Singapore feed after seal, 128,496 pairs, 2,415 car parks, 23.25 h | Persistence MAE 4.493 vs ridge 4.814 (ridge 7.1% worse; CI of difference [-0.415, -0.218]) | KEEP_CHAMPION | Feed counts, not camera accuracy; 9 h collection gap on 20 Nov (no backfill) |
| T1 GAN | T1-GAN-20261121T054814604688Z | 2,605 TRAIN occupancy crops | 20 epochs; D loss 0.362, G loss 2.611; D(real) 0.85, D(fake) 0.14; latent/sample figures saved | GAN_TRAINED | No sample-quality or augmentation-benefit claim |
| T2 Activations | T2-ACTIVATIONS-20261121T054646615385Z | Birmingham TRAIN fit / VALIDATION | Balanced acc: step 0.969, sigmoid 0.971, tanh 0.975, ReLU 0.976 (3 seeds) | STEP_WORSE_THAN_SMOOTH | Small differences on a tabular task |
| T3 Optimisers + augmentation | T3-OPTIMISERS-20261121T054657380342Z | Birmingham TRAIN/VALIDATION; 2,605/360 crops | Balanced acc: full-batch GD 0.638, SGD 0.969, Momentum 0.975, Nesterov 0.974 (equal epochs). Augmentation on vs off: macro-F1 0.963 vs 0.963 | GD_SLOWER_THAN_MINIBATCH | Augmentation gave no measurable gain here |
| T4 Occupancy evaluation | T4-OCCUPANCY-EVAL-20261121T054908217796Z | 360 VALIDATION crops, camera ufpr05 (reused DEV) | Accuracy 0.961, macro-F1 0.960; empty P/R 0.993/0.920, occupied P/R 0.938/0.995; CM [[150,13],[1,196]] | MEETS_DEV_TARGET | One camera; reused DEV; the separate TEST result is 0.9528 (docs/OCCUPANCY_CONFUSION.md) |
| T5 Robustness | T5-ROBUSTNESS-20261121T054920403981Z | Same 360 crops | Clean 0.961; dark -40% 0.917; bright +40% 0.964; blur 0.828; 25% occlusion 0.894 | NOT_ROBUST_ON_DEV | Blur and occlusion are real weaknesses (failure gallery saved) |
| T6 Transformer forecaster | T6-TRANSFORMER-FORECAST-20261121T054900421925Z | Birmingham TRAIN fit / VALIDATION (TEST unread) | MAE (slots): persistence 40.2, Transformer 50.8, LSTM 98.1 | TRANSFORMER_NOT_BETTER_THAN_PERSISTENCE | Negative result; persistence stays the reference |
| T7 RBM | T7-RBM-20261121T054624827350Z | Toy binary patterns generated in code | Reconstruction error fell to 16% of start; held-out free energy -37.8 vs random -28.3 | RBM_LEARNS_TOY_DISTRIBUTION | Concept lab only, not a parking model |
| T8 Detection mAP | T8-DETECTION-MAP-20261121T054939548925Z | UVG DEV, 153 truth boxes (41 ignored), reused DEV | mAP@0.5: Faster R-CNN 0.870, RetinaNet 0.389. mAP@[.5:.95]: 0.674 vs 0.260 | ARCHITECTURES_DIFFER_ON_DEV | Reused DEV, one clip, no deployment claim; both COCO-pretrained, not fine-tuned |

Main takeaways for the viva:
- Simple baselines win at forecasting: persistence beats ridge (Round 2), the Transformer and the LSTM.
- Faster R-CNN is clearly better than RetinaNet on this clip; that justifies the detector choice.
- The occupancy head is accurate on its camera but drops under blur (-13 points) and occlusion (-7 points).
- Momentum/Nesterov beat full-batch GD at equal epochs, and smooth activations beat the step function, as theory predicts.
