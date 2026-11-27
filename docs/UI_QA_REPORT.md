# UI QA report (design pass, v4)

Method: design-qa / anti-ui-slop / ui-design-system checklists applied by hand (skill scripts not run). Live app at 1366x768 and 1100x700 with the Project panel open (display scaling ~2.0), screenshots `tmp/ui/v4_*`. Contrast computed from the palette constants in `src/smart_parking/app.py:19-23` (WCAG 2.2 AA, text >= 4.5:1).

| Check | Result |
|---|---|
| Text contrast (TEXT/MUTED/ACCENT/GOOD/WARN/BAD/blue on BG, PANEL, CARD, SURFACE) | Pass: min 5.74 (BAD on CARD); MUTED on CARD 7.30, on SURFACE 5.75 |
| Button states (normal/hover/pressed, primary and secondary) | Pass: TEXT on BTN 8.86, hover 6.06, pressed 7.53; ACCENT_FG on ACCENT 9.00, hover 11.09, pressed 6.52 |
| Disabled states | Disabled primary text 3.46:1 (`#7fa8a0` on `#2a4f49`); inactive controls are exempt from 1.4.3, left unchanged (still visibly disabled) |
| Tabs / Treeview states | Pass: selected tab ACCENT on CARD 8.27, hover TEXT on PANEL 14.45; selected row TEXT on `#2f5d82` 6.31; heading hover 6.06; focus ring via accent border (`app.py:132,142`) |
| Spacing consistency | Pass: PAD/GAP/CARD_PAD constants used throughout; no change |
| Truncation | 5 real findings, fixed below |

## Findings and fixes (all in `src/smart_parking/app.py`)
1. Brief progress: "Use case, requirements" ran under its Met chip. Label shortened to "Use case and needs" (line 34) and now wraps beside the chip via `wrapping(..., floor=60)` (lines 107, 228). No overlap at either size.
2. Tabs clipped ("Image & vi", "Entrance /") when the panel is open at 1100 px. `_fit_tabs` (lines 177-183, bound ~line 164) switches to short names when the full names do not fit; full names kept at 1366.
3. Dashboard KPI tiles clipped values/captions ("499,798", "persistenc", "20 Nov 1") with the panel open. `_kpi` (line 502+) shrinks the value font to >= 11 pt then wraps, refits on value change; captions wrap. Captions shortened: "Car parks", "Spaces available", "Snapshot (UTC)", "Champion model"; heading says "cached data, offline".
4. Quick actions: "Load saved snapshot" clipped at 1100 with panel open; dashboard button now "Saved snapshot" (line ~495), spacing tightened.
5. Live tab legend "Row colour = ..." overflowed (924 px in 720 px); now `self.live_legend` wraps (line 437).

## Known remaining
At 1100x700 with the panel forced open, the Dashboard "How to use" card is cut at the bottom edge (height, not width). The panel auto-collapses below 1200 px by default, and the card is fully visible at 1366x768 and when collapsed.

Tests: `python scripts\run_project_tests.py` -> 537 OK.
