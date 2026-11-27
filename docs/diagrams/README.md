# Architecture diagram legend

- Blue = image pipeline (vision.py: Faster R-CNN / Mask R-CNN detector, slot layout, ResNet18 classifier, assign_occupancy).
- Green = forecasting (live.py feed and 15-min collector, forecasting.py LSTM baseline, champion_challenger.py persistence vs residual ridge).
- Orange = Tkinter app (app.py ParkingApp); tab chips use the colour of the pipeline whose results they show (orange chips: Convolution lab, Sources & guide).
- Purple = sealed-trial loop: protocol.json seal, bounded run, run.json, append-only rounds.jsonl registry (scripts/run_champion_challenger_round.py).
- Grey dashed box = external input; solid arrow = data flow; dashed arrow = results displayed in the app. Palette is Okabe-Ito based (colour-blind safe); shapes and dashes carry meaning too.
- Files: architecture.svg (view anywhere), architecture.tex (standalone TikZ for Overleaf, not compiled here); both are generated from the same box list and show only components present in the repo.
