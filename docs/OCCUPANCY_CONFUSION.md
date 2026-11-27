# Occupancy classifier: confusion matrix (from recorded predictions)

Source: `experiments/results/VISION-20261024T093740679027Z/classifier_test_predictions.json` (360 test crops). No re-run; counted from the saved file.

Split (`data/manifests/pklot_crops.csv`): train = pucpr 2102 + ufpr04 503 crops; validation = ufpr05 360; test = ufpr05 360 (dates 2013-03-19, 04-10, 04-15). The test camera never appears in training, so the test is camera-disjoint. It is still only **one** camera from one dataset (PKLot).

| | predicted occupied | predicted empty |
|---|---|---|
| actually occupied (256) | 252 (TP) | 4 (FN) |
| actually empty (104) | 13 (FP) | 91 (TN) |

- Accuracy 0.9528. Majority baseline (always "occupied") 0.7111.
- Occupied: precision 0.951, recall 0.984. Empty: precision 0.958, recall 0.875.
- Main error: empty bays called occupied (13). Shadows and neighbouring cars that overlap the crop are the likely cause.
- Model: ImageNet-pretrained ResNet18, frozen backbone, trained 2-class linear head (`src/smart_parking/training.py`).
