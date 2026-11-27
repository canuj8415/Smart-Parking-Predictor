# Smart Parking: user guide for the owner

Plain-English, step-by-step. Nothing in this guide needs coding unless it says so. The previous version of this guide is kept at `docs/history/USER_GUIDE_20261026_previous.md`.

**What the app does:** it looks at a parking photo, video or live source and tells you how many vehicles there are and how many bays look free, occupied or uncertain. It runs on your own computer (CPU). Only the Singapore feed and camera URLs use the internet, and only when you press Start. Every number is a *prediction*; the app never claims a measured accuracy for a photo you give it.

---

## 1. Install and start

You do not install anything new. The project already has its own Python.

1. Open the folder `D:\deep learning\project001`.
2. Double-click **`launch_parking.cmd`**. The window "PARK / SENSE" opens in a few seconds.
3. If nothing opens, open PowerShell in the project folder and run:
   `& 'D:\deep learning\.venv\Scripts\python.exe' run_app.py`
4. To check the setup without opening the app:
   `& 'D:\deep learning\.venv\Scripts\python.exe' run_app.py --check-environment`
   It prints a list and tells you what is missing. It never installs anything.
5. To close the app, close the window. If a live feed is running, press **Stop live feed** first.

Moving to another computer needs the setup in `docs/OFFLINE_APP_SETUP.md` (a saved offline installer). Do not run `pip install` by hand.

---

## 2. The window at a glance

- **Header (top):** app name, **Project** (shows a side panel with brief progress), and **Live feed**, which jumps to the Live tab and starts it in one click.
- **Tabs:** Dashboard, Image & video, Live feed, History, Entrance / exit, Availability forecast, Convolution lab, Status, Sources & guide, About. On a narrow window the names shorten.
- **STATUS bar (bottom):** one line telling you what the app is doing or what just finished. Read it first when something seems stuck.
- Buttons grey out while the app is busy. Wait for the status bar, then continue.

---

## 3. Tab by tab

### 3.1 Dashboard
A summary page: the last analysis, cached live totals and the brief-coverage figures.
- **Open image / Load real sample / Start live feed:** shortcuts that jump to the right tab.
- Nothing here changes data.

### 3.2 Image & video
This is where you analyse one picture.

| Button / control | What it does |
|---|---|
| **Open image** | Choose a JPG, PNG or BMP from your computer. Resets any old layout. |
| **Load real sample** | Loads a random real PKLot *training* photo with its bay layout (press again for another). The layout marks only the bays the dataset annotated; after Analyze the status line says how many cars sit outside every marked bay, so you can add those rows with Grid layout. It is a demonstration, not a test score. |
| **Load layout** | Loads a saved layout file (`.json`) that matches this photo exactly. |
| **Draw spaces** | You draw each bay by hand: left-click the corners (at least 3), **right-click** to finish that bay. Press again to leave drawing mode. |
| **Grid layout** | Fast way to add many bays: see section 4. |
| **Save layout** | Saves the bays so you can load them next time. |
| **Analyze** (blue) | Runs the models. Takes seconds on CPU. |
| **Save results** | Writes the overlay picture, a JSON record and checksums into a folder you choose. |
| **Detector** drop-down | `fasterrcnn` = boxes around vehicles. `maskrcnn` = boxes plus the outline of each vehicle. |
| **Detection threshold** slider | Higher = fewer but surer vehicles. Lower = more vehicles, more false ones. |
| **Small/far vehicles (tiled, slower)** | Cuts the photo into tiles to find small cars (top-down drone photos). Takes a minute. Sets the threshold to 0.30. |
| **Learned space mask** | Experimental: shows where the parking surface probably is. Display only, not reliable. |
| **Process video** / **Stop video** | Runs a video (every 15th frame) against the loaded layout. Needs OpenCV. |

**Reading the result:** the line above the picture shows *Spaces, Occupied, Available, Uncertain*. Green bay = vacant, red = occupied, amber = uncertain (the detector and classifier disagree or are unsure). Uncertain is never added to Available. "Parking-space counts unavailable" means no layout was loaded: only vehicles were counted.

### 3.3 Live feed
Pick a source from the first drop-down, then press **Start**. Details in section 5.

### 3.4 History
Every live refresh and every analysed live frame is recorded to `data/live_history/predictions.jsonl`.
1. Pick a **source** (or All sources), a **period** (all time, last hour, 24 hours, 7 days) and a **value** (free, occupied, vehicles, total_spaces, uncertain, latency_s).
2. The chart shows that value over time; the table lists the rows.
3. **Refresh** reloads it. **Export CSV** saves a copy you can open in Excel.
The tab refreshes itself when you open it. It is empty until you have run the Live feed once.

### 3.5 Entrance / exit
Counts vehicles crossing a line in a local video (predictions only, accuracy not measured).
1. **Open local video**.
2. **Draw counting line**, then click two points across the road or gate.
3. Choose which direction means *entering*, and the maximum sampled frames (1 to 240).
4. **Run count**. **Stop video** cancels. **Save setup** / **Load setup** keep your line for the same video.
Results go into a new, empty folder you choose; old results are never overwritten.

### 3.6 Availability forecast
Shows *saved* forecasts for Birmingham car parks next to the simple "same as now" baseline.
1. Choose a report and a car park.
2. **Show held-out forecast**; **Save forecast results** writes the picture and CSV; **Refresh model list** rescans.
Honest note: the LSTM forecast lost to the simple baseline in the original test. The chart says so.

### 3.7 Convolution lab
- **Visualize 2D & 3D convolution:** shows how a small filter picks out edges in your image. Needs an image loaded in Image & video.
- **Try image compression:** keeps only N "patterns" (1 to 160) of the image. Fewer patterns = blurrier but smaller.

### 3.8 Status
A read-only project dashboard.
- Counts of recorded runs, result folders, the date of the last run and run families.
- **Measured results:** each number is shown with its scope (which camera, which data). Read the scope before quoting a number.
- **Admitted datasets** with licences.
- **Refresh status** rereads the files. **Training data gallery** opens `data/training_gallery/` (build it first, section 8).

### 3.9 Sources & guide
Lists every data source and licence, with **Refresh source records**, **View saved progress** and **Save progress tables**.

### 3.10 About
Flowcharts (click a box to see what that step does) and expandable cards: what the app does, every tab and button, the pipeline, how each model is used. This page is the short in-app version of this guide.

---

## 4. Analyse an offline photo

### 4.1 Quick path with a layout you already have
1. **Image & video** tab, **Open image**.
2. **Load layout** and pick the matching `.json` (the sizes must match).
3. Leave the detector on `fasterrcnn`, threshold 0.50.
4. **Analyze**. Read the counts. **Save results** if you want a record.

### 4.2 Draw your own layout (any camera angle)
1. **Open image**.
2. Click **Draw spaces**.
3. Left-click the four corners of one bay, then **right-click** to finish it.
4. Repeat for every bay you care about. Angled rows are fine here.
5. Click **Draw spaces** again to stop, then **Save layout**, then **Analyze**.
Wrong shape? You will see "A polygon requires at least three distinct vertices" or "Self-intersecting polygon". Redraw that bay.

### 4.3 Grid layout (top-down drone photos, rows of equal bays)
Best when bays are laid out in neat straight rows seen from above.
1. **Open image**, then click **Grid layout**. The status bar tells you what to do.
2. Drag a rectangle over one block of bays: press at one corner, hold, release at the opposite corner.
3. A box asks "How many rows x columns of bays are inside the rectangle?" Type for example `1x12` (one row of 12) or `2x10`, then OK.
4. The bays appear. Drag another block to add more. Bay IDs continue as G1, G2, ...
5. Click **Grid layout** again to finish. **Save layout** if you want to reuse it.
6. Click **Analyze** to get free / occupied / uncertain counts.
Limits: rectangles are axis-aligned (straight). For angled rows use **Draw spaces**. Rows 1-50, columns 1-200. Align your rectangle tightly with the first and last bay edges or the cells drift.

### 4.4 No layout at all (drone photo, quick vehicle count)
If you press **Analyze** with no layout, only vehicles are counted, and a yellow notice reminds you that on top-down photos this is a **lower bound** (the detector was trained on street-level photos and misses small cars). Tick **Small/far vehicles (tiled, slower)** to find more, or add a grid layout for free/occupied counts.

### 4.5 Good habits
- Use the same photo size as the layout. A layout is not a camera identity.
- Raw scores are not calibrated probabilities.
- A missed detection does not prove a bay is vacant; that is why "uncertain" exists.

---

## 5. Live feed options

Open the **Live feed** tab (or press **Live feed** in the header). Choose a source, set **Every (s)** (seconds between refreshes), press **Start**. Press **Stop live feed** to end. Every refresh is added to **History**.

| Source | Needs | What happens |
|---|---|---|
| **Singapore car parks (official live feed)** | Internet | Pulls the official government car-park availability. At least 60 s between refreshes. Shows a sortable, colour-coded table (green > 30% free, amber 10-30%, red < 10%). These are official counts, not our vision model. |
| **Singapore saved history (offline replay)** | Nothing online | Steps through snapshots already saved in `data/raw/singapore_live`. Good for demos without internet. The sealed final-holdout window is skipped. |
| **Camera snapshot URL or image file** | URL or file | Type an `http(s)` address that returns a still image (an IP camera) or press **Browse...** for a local image. Each frame goes through the detector, and through the classifier if a matching layout is loaded. |
| **Video file (needs OpenCV)** | OpenCV | Browse to a video; one frame is read every N seconds of video time and analysed. |
| **Webcam (needs OpenCV)** | OpenCV, camera | Reads your default webcam every N seconds. |

Extra buttons: **Load saved snapshot** (offline view of the last Singapore data) and **Filter car-park ID** (type part of an ID first).
If a camera frame has the same size as your loaded layout, bays are classified; otherwise only vehicles are counted.
If you see "OpenCV is not installed", use a snapshot URL or the Singapore sources instead (see `docs/ERRORS_AND_FIXES.md`).

---

## 6. Run the tests

Tests check the code; they never train or touch protected data.
1. Open PowerShell in the project folder.
2. Run:
   `& 'D:\deep learning\.venv\Scripts\python.exe' -m unittest discover -s tests -v`
3. Wait. At the end you should see `OK`. Any `FAIL` or `ERROR` line names the test; copy it to your supervisor.
4. Tip: if the live-data collector is running, run tests later; they are CPU-heavy.

---

## 7. Run the notebooks

1. Open PowerShell in the project folder.
2. Start Jupyter (offline):
   `& 'D:\deep learning\.venv\Scripts\python.exe' scripts\start_jupyter.py --offline --notebook 15_end_to_end_editable_pipeline.ipynb`
   (If your environment is the saved offline one, use the Python listed in `reports/offline_jupyter_latest.json`; see `docs/OFFLINE_JUPYTER_SETUP.md`.)
3. Your browser opens. If asked for a kernel, choose **Python (Smart Parking)**.
4. Run cells with **Shift+Enter**, from the top. Each code cell has a note above it: *what to change* and *what happens*.
5. Cells marked **(heavy)** load the neural networks (about a minute). Skip them while the collector is running.
6. Notebook 15 is the editable one for this guide: it loads the sample, runs the detector, draws a grid, classifies bays, shows the overlay, and has small demos for back-propagation, forecasting and convolution.
7. Notebooks 01-14 are the lesson set; open them the same way with `--notebook <name>`.
8. Stop Jupyter with Ctrl+C in the PowerShell window.

---

## 8. Training data gallery

`python scripts\build_training_gallery.py` makes `data/training_gallery/`: up to 40 small sample pictures per training dataset (TRAIN split only), a README per dataset, `INDEX.md` and `index.csv`. The Status tab button opens that folder. It never reads test or protected data.

---

## 9. Re-run a training trial (the sealed workflow, in plain words)

Think of a trial as a **sealed envelope exam**. You write down the question and the pass mark *first*, seal it, and only then take the exam. Once. That is what keeps the result honest.

**Rules, in short**
- Each kind of trial may be run **once**. Re-running until it looks good is not allowed.
- Test data and consumed data stay closed: ACPDS test, Birmingham test, used PKLot groups, and the Singapore final set. The scripts refuse to open them.
- Never edit the code or input files between sealing and running; the run refuses ("Code changed since seal").
- The run also refuses while the live-data collector is working. Wait until it is finished.
- Never edit `experiments/EXPERIMENT_REGISTRY.csv` or `data/automation_state.json` by hand.

**Steps** (trial scripts live in `scripts/`, for example `trial_activations.py`, `trial_optimisers.py`, `trial_rbm.py`)
1. **Practice first (safe):** `& 'D:\deep learning\.venv\Scripts\python.exe' scripts\trial_activations.py --smoke`. This uses fake data, writes only to `outputs/smoke/`, and is never recorded.
2. **Seal:** `... scripts\trial_activations.py --seal`. It prints a run ID such as `T2-ACTIVATIONS-2026...Z` and writes `experiments/results/<ID>/protocol.json` (hypothesis, settings, pass rule, file fingerprints).
3. **Check the collector is finished** and nothing else is running.
4. **Run:** `... scripts\trial_activations.py --run <ID>`. It stops itself if it uses over 1.5 GB of memory or 10 minutes.
5. **Read the outcome** in `experiments/results/<ID>/run.json` and the new row in the registry. Pass or fail, the result stands.
6. Want a different idea? That is a **new trial** with a new written protocol, agreed with your supervisor, not a re-run.

If you are unsure, stop and ask. A refused run is the safety system working.

---

## 10. Troubleshooting

| Problem | Try this |
|---|---|
| App does not open | Use `launch_parking.cmd`; run `run_app.py --check-environment`; read `.cache\startup_error.log`. |
| "Missing detection weights" | The model files are not in `models/pretrained/`. Restore them or ask before downloading. |
| Layout rejected | The layout was made for a different image size. Use **Grid layout** or **Draw spaces** on this image. |
| Counts say "unavailable" | No layout loaded. Add one (section 4) and press **Analyze** again. |
| Very few cars found on a drone photo | Normal for this detector. Tick **Small/far vehicles**, lower the threshold, or use a grid layout. |
| Live feed errors / "Could not reach" | Check internet; use **Singapore saved history (offline replay)** or **Load saved snapshot**. |
| Video or webcam unavailable | OpenCV is missing. Use a snapshot URL, or run `scripts\setup_video.py` once while online (ask first). |
| App feels frozen | Look at the STATUS bar; model work takes seconds to a minute. Press **Stop video** or **Stop live feed**. |
| History empty | Run the Live feed once; history is created by refreshes. |
| Sealed run refuses | Read the message. See `docs/ERRORS_AND_FIXES.md` section 7. Do not work around it. |
| Anything else | Find the first words of the message in `docs/ERRORS_AND_FIXES.md`. |

**Do not:** delete files in `data/`, `models/` or `experiments/`; edit hashes or manifests; run training without a sealed protocol; open protected test data. To tidy up safely, read `docs/history/CLEANUP_PLAN.md` (nothing is deleted automatically).
