# Working plan to evaluation day (Mon 23 Nov 2026)

Evaluation: solo, 8 min demo + 4 min viva. The panel weights understanding, maths, honest metrics with a baseline, failure analysis and disclosure. Visual polish counts for little (DL_Sem5_Evaluation_Guidelines / FAQs, 23 Nov 2026).

## Waves
| Wave | Work | Owner | Status |
|---|---|---|---|
| 1 | UI redesign: white/bright theme, one-click live feed (Singapore, replay, webcam/video/URL), prediction history, Status tab (real run counts, data, accuracy), interactive About tab with flowcharts, full error dialogs, grid-layout + tiled mode for top-down photos | frontend agent | running |
| 1 | Sealed-trial scripts for the brief gaps: GAN + VAE latent plot, step/sigmoid/tanh/ReLU, GD/SGD/Momentum/Nesterov + augmentation, occupancy confusion matrix, robustness, Transformer forecaster, RBM, detector mAP + RetinaNet | ml agent (code only) | running |
| 1 | Training-image gallery, user guide, errors guide, editable notebook 15, cleanup plan | docs agent | running |
| 1 | Think-tank review, 8-minute demo script, 50 mock viva questions | council agent | running |
| 2 | Round 2 champion/challenger run (after 2026-11-20T18:58Z, once) | supervisor | waiting |
| 2 | Seal and run the wave-1 trials after the collector stops (no training while collecting) | supervisor | waiting |
| 3 | Report numbers refresh, deck (5-8 slides), teaching PDF, model card | report agent | pending |
| 4 | Full tests, app verification at 1100x700 and 1366x768, commit | supervisor | pending |

## Finding: images.jpg from Downloads
Top-down drone photo, ~500 small cars. The COCO Faster R-CNN (street-level training data) found 1 car at default size and 21 with 160 px tiles. This is a real domain-shift failure, not a crash. Fix: a grid-layout tool so the ResNet18 slot classifier gives occupancy, a tiled mode for small vehicles, and a banner that explains the limit. No accuracy is claimed on such images.

## Rules kept
Closed data stays closed. Every counted trial is sealed before data is read, run once and recorded. Fixed budgets, no re-running to get a better number. Archive, never delete verified artifacts.
