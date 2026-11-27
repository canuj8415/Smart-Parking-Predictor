# Errors and fixes

Messages the app, launcher and scripts can show, what they mean and what to do. Built from the `raise`, `messagebox`, `parser.error` and `SystemExit` calls in `run_app.py`, `src/smart_parking/` and `scripts/` (about 1,200 raise sites; this table lists the ones a user can realistically reach, grouped by where they appear). Wording is quoted from the code; partial matches are fine. If your message is not here, search the code for a few of its words: `grep -rn "part of the message" src scripts`.

**Newer app dialogs.** Many errors in the app now open a red "What went wrong / Why (likely cause) / How to fix it" window with a copyable traceback (`explain_error` in `app.py`). It recognises OpenCV, missing model files, network failures, layout problems, unreadable images and out-of-memory. The tables below give the longer story.

## 1. Starting the app

| Message / symptom | What it means | Likely cause | Fix |
|---|---|---|---|
| `Smart Parking cannot start with this Python installation. Missing components: ...` (exit code 2) | `run_app.py` found a required package missing. Nothing was installed. | Launched with the wrong Python (system Python instead of the project one). | Start with `launch_parking.cmd`, or run `"D:\deep learning\.venv\Scripts\python.exe" run_app.py`. Check with `... run_app.py --check-environment`. See `docs/INSTALLATION_READINESS.md`. |
| `Smart Parking could not load an installed component...` (exit code 3) | A package is installed but fails to import (broken DLL, version clash). | Mixed or partly updated environment. | Open `.cache/startup_error.log` for the real traceback, then use the project's environment. Do not `pip install` over it. |
| Window never appears, black console closes | Python crashed before the window. | Same as above, or a missing `tkinter`. | Run `launch_parking.cmd` from a Command Prompt so the message stays visible. |

## 2. Image & video tab

| Message | Meaning | Likely cause | Fix |
|---|---|---|---|
| `Sample unavailable` + `Demo image or layout checksum changed` / `Original training image checksum changed` | The demo files differ from the recorded fingerprints. | Image or layout edited, replaced or half-copied. | Restore `configs/demo_sample.json`, the PKLot image under `data/raw/pklot_subset/` and its layout in `configs/layouts/` from backup. Do not edit them. |
| `Sample unavailable` + `No training example available for demonstration` / `Demo must use an explicitly recorded training example` | The sample config is missing or not marked as a training image. | `configs/demo_sample.json` deleted or changed. | Restore it, or run `scripts/setup_demo_sample.py` if you have the data. |
| `Missing detection weights; run scripts/acquire_vision_assets.py online once.` | The Faster R-CNN or Mask R-CNN file is not in `models/pretrained/`. | Models not downloaded, or the folder moved. | Run the acquire script once while online (ask your supervisor first), or copy `models/pretrained/` back. |
| `Unknown detector` | Detector name is not `fasterrcnn` or `maskrcnn`. | Only possible from code or notebooks. | Use one of the two names. |
| `Image too large; resize below 25 megapixels` / `Resize image below 25 megapixels` | Photo is above 25 million pixels. | Very high-resolution drone or phone photo. | Shrink it in any image editor (for example to 4000 px wide) and reopen. |
| `Invalid thresholds` / `Detection threshold must be strictly between zero and one` | Confidence outside 0 to 1. | Value typed in code. | Use the slider (0.10 to 0.95). |
| `Invalid layout image size`, `Layout/image dimensions differ; choose the correct camera layout` | The layout was drawn for an image of a different size. | Loaded a layout made for another photo or camera. | Load the layout that belongs to this image, or press **Draw spaces** or **Grid layout** on this image and save a new one. |
| `Layout requires camera identity`, `Layout contains no parking spaces`, `Slot IDs must be nonempty and unique` | The layout JSON is incomplete. | Hand-edited file, or saved before drawing any space. | Redraw and press **Save layout**, or fix the JSON (every slot needs a unique `id`). |
| `A polygon requires at least three distinct vertices`, `Degenerate parking polygon`, `Self-intersecting polygon`, `Polygon outside image bounds`, `Non-finite polygon coordinates` | One parking space has bad corners. | Clicked fewer than 3 corners, a tiny area, a bow-tie shape, or corners outside the picture. | Delete and redraw that space: click corners in order around the bay, right-click to finish. |
| `Enter rows x columns as two whole numbers, for example 1x12 or 2x10.` | Grid layout tool could not read your rows x columns. | Typed text such as `two by ten` or a decimal. | Type `2x10` style numbers. |
| `Rows must be 1-50 and columns 1-200.` | Grid size out of range. | Too many rows or columns. | Use smaller numbers; split big lots into several grids. |
| `Wait for the current analysis to finish before changing input.` / `Working: Please wait for the current operation.` | A model is still running. | Clicked while busy. | Wait for the status bar to say it finished; press **Stop video** for videos. |
| `Image needed: Load a real parking image in the first tab.` / `Load a parking image in the first tab.` | Convolution lab or compression needs an image. | Nothing loaded yet. | Open an image on **Image & video** first. |
| `Layout required: Load a parking layout matching this video first.` | Video processing needs bay shapes. | No layout loaded. | Load or draw a layout for the same camera view, then **Process video**. |
| `Train parking segmentation before displaying a learned mask` | No learned-mask file exists. | The experimental segmentation model was never trained or kept. | Skip **Learned space mask**; use a layout instead. This button is experimental. |
| Count line shows `Parking-space counts unavailable - load a matching layout` or the banner "No parking layout yet" | Only vehicles were counted. | No layout. | Load a layout, press **Grid layout** or **Draw spaces**, then **Analyze**. On top-down photos the vehicle count is a lower bound. |
| `Unable to open this video/camera` | OpenCV could not open the file or camera. | Wrong path, unsupported codec, camera used by another program, or bad URL. | Try an `.mp4`; close other camera programs; test a stream URL in VLC first. |
| `OpenCV is missing; run scripts/setup_video.py once online.` | Video support is not installed. | Environment without OpenCV. | Run `scripts/setup_video.py` once online, or use the project environment. |
| `Video contained no decodable processed frames` | No frame could be read. | Corrupt or empty video. | Re-export the video or pick another. |
| `Video timestamps are invalid for time sampling; use frame sampling` / `Video timestamps do not advance; ...` / `Time sampling interval must be positive and finite` / `Frame interval must be positive` | The video's clock is unreliable or the interval is wrong. | Some phone or screen-recorded videos. | Switch to frame sampling (every N frames) with N at least 1. |

## 3. Entrance / exit tab (vehicle counting)

| Message | Meaning | Likely cause | Fix |
|---|---|---|---|
| `Choose an existing local video file` | File path invalid. | File moved or typed wrong. | Use **Open local video**. |
| `The video has no readable first frame` | Preview could not be read. | Corrupt video. | Use another file. |
| `Video changed; open it again before drawing` / `Video changed while its preview was being read` / `Video changed during processing; results retained but invalid` | The file was modified after you opened it. | Editing or syncing the file while the app used it. | Reopen the video; do not touch it during counting. |
| `Open a video and draw two counting-line endpoints first` | Counting needs a line. | Skipped **Draw counting line**. | Click **Draw counting line**, then click two points on the picture. |
| `Choose which direction means entering` | Direction not set. | Left blank. | Pick a direction in the drop-down. |
| `Choose between 1 and 240 sampled frames.` / `Choose between 1 and 240 processed frames` | Frame limit out of range. | Typed 0 or a huge number. | Use 1 to 240. |
| `Counting setup belongs to a different video or decoded view` / `Counting line dimensions differ from the video` / `Unsupported counting setup version` | Saved setup does not fit this video. | Loaded a setup made for another video. | Draw a new line and **Save setup** for this video. |
| `Desktop video requires a seconds-based gate setup` / `This setup uses advanced tracker settings. Use the configured-video CLI to retain them.` | Setup uses frame units or settings the window cannot keep. | Setup created by a script. | Run `python scripts/process_gate_video.py ...` or redraw in the app. |
| `Choose a new or empty results folder to preserve previous results` | The app refuses to overwrite old results. | Picked a folder that already has files. | Choose or create a new empty folder. |

## 4. Live feed and History

| Message | Meaning | Likely cause | Fix |
|---|---|---|---|
| `Could not reach the official Singapore feed. Check your internet connection, or choose Load saved snapshot...` | No network or the data.gov.sg service is down. | Offline, firewall, or service outage. | Check internet, retry later, or press **Load saved snapshot**. |
| `No saved live data; press Refresh while connected.` | No saved snapshot exists yet. | First run offline. | Press **Refresh official live feed** once while online. |
| `Official feed failed validation; rejected bytes saved separately. Load a saved snapshot to continue.` | The reply was not a valid car-park report. | Service returned an error page or a changed format. | Load a saved snapshot; try again later. |
| `Feed exceeds size limit`, `Live feed must contain a JSON object`, `Live feed contains no timestamped items`, `Parking counts must be integer values`, `Missing car-park identity`, `Conflicting duplicate parking observation`, `No valid capacity/availability observations` | The downloaded data failed a safety check and was not used. | Feed format change or corrupt download. | Use a saved snapshot. If it keeps happening, tell your supervisor; do not edit the check. |
| `Live source unavailable` / `OpenCV (cv2) is not installed, so this app cannot read video files or webcams.` | Video file and Webcam sources need OpenCV. | OpenCV not in this Python environment. | Use "Camera snapshot URL or image file" or the Singapore sources, or run `scripts/setup_video.py` once online. |
| `Choose a source: Type a snapshot URL or press Browse... to pick a file first.` | The camera/video source box is empty. | Pressed Start without a target. | Type an `http(s)` snapshot URL, or press **Browse...** and pick a file. |
| `Interval: Enter a whole number of seconds (1 or more).` | Bad "Every (s)" value. | Blank, decimal or 0. | Type a whole number. Singapore feeds are raised to at least 60 s automatically. |
| `Camera snapshot is larger than 20 MB` | The snapshot URL returned a huge file. | Wrong URL (a video or page, not a still). | Use the camera's still-image URL. |
| `No frame could be read from this video/camera` | The video ended or the webcam gave nothing. | Webcam busy, blocked by Windows privacy settings, or video too short. | Close other apps using the camera, allow camera access, or pick another file. |
| `Grid layout not created` + text | The rows x columns box or the new bays failed a check. | Typo such as `2*x10`, a size outside 1-50 x 1-200, or the block ran outside the picture. | Press **Grid layout**, drag a rectangle fully inside the image and type e.g. `2x10`. |
| `Could not open gallery` / "The gallery folder does not exist yet" | Status tab > **Training data gallery** found no `data/training_gallery` folder. | Gallery never built. | Run `python scripts/build_training_gallery.py`. |
| Live table says no car park ID contains ... | Filter matched nothing. | Typo in the filter box. | Clear the box and press **Filter car-park ID**. |
| History tab empty | Nothing recorded yet. | No refresh or live-frame analysis has run. | Use the Live feed tab once; rows appear after each refresh. |

## 5. Availability forecast and Sources tabs

| Message | Meaning | Likely cause | Fix |
|---|---|---|---|
| `Forecast needed: Show an archived forecast before saving results.` | Nothing to save. | Pressed **Save forecast results** first. | Choose a report and car park, press **Show held-out forecast**, then save. |
| `Choose patterns: Enter a whole number from 1 to 160.` | Compression pattern count invalid. | Typed text, 0 or above 160. | Use a whole number 1 to 160. |
| Placeholder "No forecast shown yet" | Normal start state. | None. | Pick a report and car park. |

## 6. Command-line scripts

| Message | Meaning | Likely cause | Fix |
|---|---|---|---|
| `analyze_image.py: error: ...` (printed by `parser.error`) | Image, layout or option rejected; text after "error:" is the same message as above. | Bad path or layout. | Fix the path or layout per section 2. |
| `process_gate_video.py: error: Source must be an existing authorized local video file` | Path wrong. | Typo. | Use the full path to a local video. |
| `... needs seconds-based settings, not frame-index settings` / `Sampling interval must be positive and no greater than max_gap_seconds` / `Choose a positive bounded number of processed frames` / `Output directory must be new or empty to preserve prior evidence` | Gate-video options invalid. | Wrong setup file or reused output folder. | Fix the setting named in the message; use a fresh output folder. |
| `Choose --prepare or --run with a sealed protocol` | Evaluation scripts for UVG need a mode. | Ran without a flag. | Only run if told to; see the sealed workflow in `docs/USER_GUIDE.md`. |
| `Minimum polling interval is one minute` | The collector was given an interval under 60 s. | Too aggressive. | Use 60 s or more. |
| `Another recorded job active` / `Another job is active` / `Another job is active in automation_state.json` | The project allows one recorded job at a time. | The collector or another run is working. | Wait until `data/automation_state.json` shows no active jobs. Never edit it by hand while a job runs. |
| `Refusing: collector window open until ...` / `collector status.json missing: cannot show the collector finished` | A sealed run refuses to start while the live-data collector may be running. | Collector still inside its time window (plus 30 min). | Wait for the window to close; do not delete `status.json`. |
| `Missing detection weights...`, `Archive checksum mismatch.`, `CSV checksum mismatch.`, `Cached asset hash mismatch: ...`, `Incomplete download`, `Asset checksum prefix does not match publisher filename` | A data or model file is missing or not byte-identical to what was recorded. | Partial download, edited or corrupted file. | Restore the original from backup or re-run the matching `scripts/acquire_*.py` once online with approval. Never change a recorded hash to make the error go away. |
| `Run scripts/acquire_birmingham.py online first.` | Raw Birmingham data absent. | Not downloaded. | Run that script once online (supervisor approval), or restore `data/raw/uci_parking_birmingham/`. |
| `Unexpected CSV schema.`, `Row conservation failed.`, `Duplicate output key.`, `Chronological split overlap.`, `Output must stay inside data/splits.` | The Birmingham split code found data it does not expect. | Raw file changed or wrong output path. | Check the raw file hash; leave `data/splits/` untouched unless rebuilding on purpose. |

## 7. Sealed trials and protected data

| Message | Meaning | Likely cause | Fix |
|---|---|---|---|
| `Completed trial of this kind exists; never re-run: <id>` / `A completed trial of this kind exists` / `Already completed; never re-run` | Each trial kind may be run only once so results stay honest. | Trying to repeat a recorded trial. | Do not force it. To explore, use the `--smoke` mode or a notebook; a new trial needs a new written protocol. |
| `No sealed protocol for this trial: <id>` | `--run` was given an ID that was never sealed. | Typo or skipped `--seal`. | Run `--seal` first, then `--run` with the printed ID. |
| `Code changed since seal: <file>` / `Input files changed since seal` | A file differs from the fingerprint stored at sealing. | Edited code or data after sealing. | Restore the file. If the change was intentional, the trial must be re-sealed as a new trial, which your supervisor should approve. |
| `Duplicate registry ID` / `Registry columns changed` | `experiments/EXPERIMENT_REGISTRY.csv` problem. | Hand edit of the registry. | Restore from backup; do not edit by hand. |
| `RSS ... exceeds bound` (MemoryError) / `Trial exceeded 600 s bound` (TimeoutError) | The trial hit its memory (1.5 GB) or time (600 s) safety limit. The attempt is logged as interrupted, not completed. | Machine busy or data bigger than planned. | Close other programs and ask before retrying. |
| `Final reservation overlaps an already started evaluation: ...`, `Final camera/date overlaps ...`, `Final canonical date already consumed`, `Final evaluation requires a passed frozen validation gate`, `Reserved source changed/outside project`, `Frozen reservation/protocol changed`, `Selected checkpoint checksum changed` | The final-test guard blocked an attempt to reuse or alter a test set. | Test data was already used, or files changed after freezing. | This is protection working. Do not bypass; reused test data cannot give a fair score. |
| `Unknown camera alias`, `Canonical date required`, `Unsafe member path`, `Member date mismatch`, `Exposure group absent from validated archive index`, `Unrecognized historical role`, `Index/member identity mismatch` | PKLot role-ledger validation. | A group or file does not match the archive index. | See `docs/PKLOT_ROLE_LEDGER_GUIDE.md`; treat unknown groups as quarantined. |
| `PermissionError: Raw/final/unadmitted source access blocked`, `Only prespecified TRAIN caches allowed`, `Offline ...`, `Offline demo permits localhost Python sockets only`, `Original project fallback denied` | Script guards that stop a run from reading protected data or touching the network. | The script was run outside its intended mode. | Do not remove the guard. Use the documented command for that script. |
| `Empty image split`, `Training split lacks one occupancy class`, `At least three capture dates required for leakage-safe image splits`, `Exact duplicate frame` | Training data checks failed. | Too little or mixed-up data. | Re-check the manifest; this protects against leakage. |
| `Insufficient free space for bounded local demo copy`, `Reserve payload+3GiB for new environment/checks` | Packaging scripts need disk space. | Disk almost full. | Free space first (see `docs/history/CLEANUP_PLAN.md`; nothing is deleted automatically). |
| `Dated heartbeat/wake/handoff already recorded` (`RuntimeError`) | Record scripts will not write the same dated entry twice. | Re-running a one-off recorder. | Nothing to fix; it is already recorded. |

## 8. Quick checklist when stuck

1. Read the exact message, and the status bar at the bottom of the app.
2. Look for the first words in the tables above.
3. Check `.cache/startup_error.log` (startup) or the newest folder in `experiments/results/` (trials).
4. Never edit hashes, manifests, the registry or protected data to silence an error.
5. Ask your supervisor before any online download or any retry of a sealed trial.
