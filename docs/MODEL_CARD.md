# Model card: PARK / SENSE (Smart Parking Occupancy and Vehicle Flow Predictor)

Student: Anuj Chouhan · SAP ID 590015092 · Batch 22 · B.Tech CSE (AIML). Course project: Deep Learning PBL, Project 52. Python/PyTorch, CPU only. AI-assisted development is disclosed in docs/AI_ASSISTANCE_LOG.md.

Per-model JSON cards with full detail: `models/vision_model_card.json`, `models/segmentation_model_card.json`, `models/lstm_30min_model_card.json`, `models/vae_model_card.json`. Trial evidence: `docs/TRIALS_NOV21_RESULTS.md`, `experiments/results/<RUN-ID>/`.

## Models in the system

| Component | Model | Trained by the project? | Data | Headline result (scope) | Used live in app? |
|---|---|---|---|---|---|
| Vehicle detector | Faster R-CNN ResNet50-FPN v2 (COCO weights, TorchVision) | No (pretrained) | COCO | mAP@0.5 0.870, mAP@[.5:.95] 0.674 on UVG DEV 153 boxes (reused DEV, one clip) | Yes |
| Second detector (benchmark) | RetinaNet ResNet50-FPN (COCO weights) | No (pretrained) | COCO | mAP@0.5 0.389, mAP@[.5:.95] 0.260, same clip | No (lost the benchmark) |
| Instance masks | Mask R-CNN ResNet50-FPN (COCO) | No | COCO | Eligible recall 67/153 (640 px), 87/153 (960 px) | Optional |
| Occupancy classifier | ResNet18 (ImageNet, frozen) + trained 2-class linear head (1,026 parameters) | Head only | PKLot: train pucpr + ufpr04, test ufpr05 (camera-disjoint) | TEST accuracy 0.9528 vs majority 0.7111; CM TP252 FN4 FP13 TN91 (one camera) | Yes |
| Region segmenter | Small U-Net | Yes | PKLot / ACPDS TRAIN | Pixel IoU 0.2518 on reserved dates (weak; research frozen) | Experimental button only |
| Forecaster (live) | Persistence (last value) | No training | Singapore car-park feed | Round 2: MAE 4.49 vs ridge 4.81 over 128,496 pairs → kept as champion | Yes |
| Forecaster (challenger) | Residual ridge, strength 0.1 | Yes | Singapore TRAIN pairs | Lost Round 2 (7.1% worse) | No |
| Sequence models | LSTM, tiny Transformer | Yes | Birmingham TRAIN / VALIDATION | MAE 98.1 (LSTM), 50.8 (Transformer) vs persistence 40.2: both worse | No |
| Generative | VAE (2-D latent), DCGAN | Yes | 2,605 TRAIN crops | VAE recon MSE 0.0267; GAN trained 20 epochs (no quality claim) | Lab only |
| From-scratch MLP | NumPy MLP with backprop, SGD/Momentum/Nesterov | Yes | Birmingham windows | Gradient check error 1.72e-11; Momentum 0.975 vs full-batch GD 0.638 balanced acc | Lab only |

## Intended use
Teaching and demonstration of a parking-occupancy pipeline on fixed cameras whose bay layout is drawn (or gridded) by the operator, plus short-horizon availability forecasting from official open counts. Not for enforcement, billing or safety decisions.

## Known failure modes (measured)
- Blur drops occupancy accuracy from 0.961 to 0.828; 25% occlusion to 0.894; -40% brightness to 0.917 (T5).
- Top-down drone images: the COCO detector finds very few vehicles (1 of ~500 at full frame, 21 with tiling); use the grid layout + slot classifier.
- Occupancy is validated on one test camera only; other cameras are unmeasured.
- Detector numbers are on a reused development clip, not an independent parking test set.

## Performance on CPU
Faster R-CNN end-to-end 0.089 FPS (11.3 s median per 1280×720 frame, 100 slots); Mask R-CNN 0.117 FPS; region model 0.08 s; peak memory about 680 MB (PERF-20261116T104423344985Z).

## Go / no-go recommendation
- **Go** for the classroom demo and for offline analysis of still images from a known, calibrated camera with a drawn layout.
- **Go** for persistence forecasting of Singapore availability (measured, beats the learned challengers).
- **No-go** for real-time video (0.09 FPS on CPU), for unseen cameras without validation, for drone/top-down imagery, and for any decision that affects people or money.
- Before any deployment: an independent labelled test set per camera, a GPU or lighter detector, and calibration of scores.
