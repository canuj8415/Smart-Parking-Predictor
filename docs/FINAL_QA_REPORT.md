# Final QA report: PARK / SENSE desktop app

Date: 2026-11-21. Machine: Windows 11, CPU only, about 250 MB of free RAM during the run.
Harness: `tmp/ui/functional_final.py` starts the real `ParkingApp` (Tkinter) and presses its buttons by calling the same methods. File pickers and modal message boxes are replaced with recorders. The three error dialogs in check 7 are the real ones. Raw log: `tmp/ui/final_log.json` (check 1: `tmp/ui/final_log_tabs.json`). Console output: `tmp/ui/final_run.txt`. Test inputs and outputs: `tmp/ui/final_scratch/`.

## Results (8/8 PASS)

| # | Check | Result | Evidence |
|---|-------|--------|----------|
| 1 | The app starts. All 10 tabs render at 1366×768 and 1100×700 | PASS | `tmp/ui/final_<tab>.png` and `final_<tab>_1100.png` (20 screenshots). An automatic check looked for widgets that run past the window edge and found none on any tab at either size. |
| 2 | Image tab: Load real sample → Analyze → Save results | PASS | 34 vehicles found. Counts: Spaces 100 · Occupied 68 · Available 32 · Uncertain 0, in 3.5 s. Overlay drawn: `final_image_sample.png`. Save results wrote `analysis.json`, `export_metadata.json` and `overlay.png` to `final_scratch/results/parking_*`. |
| 3 | Drone image `images.jpg` (copied to scratch): Grid layout 2×10 → Analyze, then tiled mode | PASS | The grid drag plus the answer "2x10" created 20 bays. Result: Occupied 15 · Available 3 · Uncertain 2 (`final_image_grid.png`). Tiled mode ran all 24 tiles in 49.5 s and showed 24 progress updates ("tile n/24") in the status bar. It found 21 vehicles (`final_image_tiled.png`). The longest pause in the UI loop was 0.10 s, so the window did not freeze. |
| 4a | Live: Singapore official feed, ONE real refresh | PASS | 1 request, made more than 3 h after the previous poll. The table filled with 2,424 rows (2,006 car parks). 1 row was appended to `data/live_history/predictions.jsonl` (14:03:09Z). Screenshot: `final_live_singapore.png`. |
| 4b | Live: saved replay | PASS | 3 ticks at 1 s stepped through Replay 1→3 of 133 snapshots. The sealed window is skipped. `final_live_replay.png` |
| 4c | Live: camera snapshot from a file path and from an http URL | PASS | File: 1 row. URL `http://127.0.0.1:8765/snapshot.jpg`, served by `python -m http.server`: 1 row, and the server was stopped afterwards. Screenshots: `final_live_snapshot_file.png`, `final_live_snapshot_url.png` |
| 4d | Live: video file | PASS | A synthetic 6 s MJPG `.avi` was made with cv2 (60 frames, a red "car" moving across the drone image). 2 ticks gave 2 rows. `final_live_video.png` |
| 4e | Live: webcam | PASS | `cv2.VideoCapture(0)` opens on this PC. 1 tick gave 1 row ("webcam 0", 0 vehicles). No screenshot was taken, to keep the camera view private. Camera failure path: a missing camera/video gives a dialog that explains what failed, why and how to fix it (new text; see fixes). The live feed then stops and does not freeze. |
| 4 (all) | Stop and cleanup | PASS | After Stop on every source: `_live_after` is None, no new rows appear in the next interval plus 1.5 s, the worst UI pause was 0.19 s, and only 1 thread was running at the end (no worker threads left). |
| 5 | History tab | PASS | All 22 rows shown, including the 8 test rows from check 4. The chart drew 25 canvas items. The filter "Camera snapshot URL or image file" showed 2 rows. Export CSV wrote 23 lines (header + 22). `final_history.png`, `final_scratch/history.csv`. The test rows were then removed. **Kept:** the one real Singapore live row from 14:03:09Z (the file has 14 lines, previously 13). |
| 6 | Entrance/exit, Forecast, Convolution lab, Status, Sources, About | PASS | Entrance/exit: Open video, line, direction, Save setup and Load setup worked, and Run count finished 4 frames (entering 0, leaving 0) in 6.4 s (`final_flow_run.png`). Forecast: chart shown and Save wrote 4 files (`final_forecast_shown.png`). Lab: 2D/3D convolution (max error 2.4e-07) and compression with 16 patterns (`final_lab_conv.png`). Status: 141 runs and 19 metrics; Gallery opens the folder. Sources: View progress works and Save progress wrote 6 files. About: all 8 cards expand (`final_about_expanded.png`). Clicking flowchart box 3 shows "3. Slot layout: …" (`final_about_flow_click.png`). |
| 7 | Error dialogs (3) | PASS | Bad path → FileNotFoundError. Corrupt JPEG → UnidentifiedImageError. Bad URL → URLError (connection refused). Each dialog shows WHAT / WHY / HOW TO FIX, and Copy details put the full text and traceback on the clipboard (checked by reading it back). Screenshots: `final_error_bad_path.png`, `final_error_corrupt_image.png`, `final_error_bad_url.png`. |
| 8 | Full test suite | PASS | `scripts/run_project_tests.py`: **564 tests OK**. That is 563 plus 1 new shutdown test; the existing error test also got one more case. Output: `tmp/ui/final_tests.txt`. |

## Fixes made

All in `src/smart_parking/app.py`, plus tests:

1. **The camera/video error was too vague.** `ValueError('Unable to open this video/camera')` fell through to the generic "input did not pass safety checks" text. `explain_error` now has its own branch: wrong path or codec, no camera, camera busy in another app, or Windows camera privacy. The fix text gives the Settings path and points to this report. Test: `tests/test_app_v5.py`.
2. **Closing the window left the live timer pending.** `destroy()` now cancels both the poll timer and the pending live tick (`_live_after`) and sets `live_running` to False. Test: `tests/test_app_shutdown.py::test_close_also_cancels_a_pending_live_tick`. Also checked on the real app: the timer was pending before close and None after.
3. **Webcam history rows had the wrong source.** The detail field recorded whatever path was left in the target box (for example the previous video path) instead of "webcam 0". Fixed.
4. **The video file path box was disabled.** With the "Video file" source the box was greyed out, so a path could only be chosen with Browse…. It can now be typed for video files too.

## Open issues (cosmetic or by design, not fixed)

- At 1100×700 the Live tab's empty table is only one row tall. The "No car-park data loaded yet" message then covers part of the column headings. Nothing is cut off, and once data loads the overlay disappears.
- Detector counts on top-down drone images are a lower bound, as the app already warns.
- The harness drives the app by calling its methods, not with real mouse clicks.
- `frame_layout` is used only when the layout image size matches the frame. Camera frames without a matching layout report vehicles only, as designed.

## How to make live video work

The app reads video files and webcams with **OpenCV** (`cv2`), which is installed in this environment. Each tick reads **one frame**, analyses it on the CPU (about 1.5 s with Faster R-CNN), then releases the camera or file. Use an interval of 2 s or more.

**Webcam**
- The app uses webcam **index 0**, the default camera. On a laptop with an external USB camera, the external one is often index 1. To test:
  `python -c "import cv2;c=cv2.VideoCapture(1);print(c.isOpened());c.release()"`
- If it does not open:
  - Close Teams, Zoom or the Camera app. Windows lets only one program use the camera at a time.
  - Turn on Settings → Privacy & security → Camera → *Camera access* and *Let desktop apps access your camera*.
  - Check Device Manager → Cameras for a driver warning, then unplug and re-plug the camera or reinstall the driver.
  - Some laptops have a physical privacy shutter or an F-key camera switch.

**Video files**
- Any format the OpenCV FFmpeg build can decode: `.mp4` (H.264), `.avi` (MJPG/XVID), `.mov`, `.mkv`.
- Type the path or use Browse…. The app seeks to `tick × interval` seconds of video time and loops at the end.
- If a file will not open, re-encode it to H.264 MP4:
  `ffmpeg -i in.mov -c:v libx264 out.mp4`
- Very long paths, or paths on disconnected network drives, can also fail.

**IP cameras**
- **Snapshot URL** (supported now): choose *Camera snapshot URL or image file* and enter an http(s) URL that returns one JPEG or PNG. Common forms:
  - `http://<ip>/snapshot.jpg`
  - `http://<ip>/cgi-bin/snapshot.cgi` (Dahua / Amcrest)
  - `http://<ip>/ISAPI/Streaming/channels/101/picture` (Hikvision)
  - `http://<ip>:8080/shot.jpg` (Android "IP Webcam" app)

  Cameras that need a login need it in the URL (`http://user:pass@ip/...`) or must allow anonymous snapshots. The limit is 20 MB per image and a 15 s timeout.
- **RTSP / MJPEG streams** (`rtsp://user:pass@<ip>:554/Streaming/Channels/101`, `http://<ip>/video.mjpg`): choose *Video file* and type the stream URL in the box instead of a path; OpenCV opens it with `cv2.VideoCapture(url)` and the app grabs one frame every N seconds (streams have no frame count, so no seeking is attempted). If a stream will not open, use the camera's snapshot URL with *Camera snapshot*, or record a clip (`ffmpeg -i rtsp://… -t 30 clip.mp4`) and open that file.

**Network and firewall**
- The PC and the camera must be on the same network, or the camera must be reachable through port forwarding or a VPN.
- Allow `python.exe` through Windows Defender Firewall if you are asked.
- A corporate or university network may block port 554 (RTSP) or 8080.
- Test the URL in a browser first. If the browser cannot show the snapshot, the app cannot either. The error dialog then reports a URLError with the cause.
