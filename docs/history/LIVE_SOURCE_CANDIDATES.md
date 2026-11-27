# Live source candidates (17 November 2026)

Searched for real-time, openly licensed feeds that the project can read without an account,
credential or agreement. Nothing below is acquired yet; each needs a source ID, a licence record and
one receipt-backed acquisition before use, as for SRC-LIVE-001.

| Candidate | What it gives | Licence as found | Key needed? | Fit | Status |
|---|---|---|---|---|---|
| Singapore LTA **Traffic Images** (data.gov.sg, `/v1/transport/traffic-images`) | Live expressway and checkpoint camera images, updated about every minute | Singapore Open Data Licence ("free forever for personal or commercial use") on the official dataset page | Optional (a key only raises rate limits) | Real camera images for vehicle-detection monitoring and future labelling. Road views, **not parking bays**, and unlabelled, so no accuracy can be measured from them alone | Best next candidate: same publisher and licence family as SRC-LIVE-001 |
| City of Melbourne **On-street Parking Bay Sensors** | Per-bay present / not-present from in-ground sensors, with location and last-updated time | Conflicting: CC BY 4.0 linked from the Victorian portal; CC BY 3.0 AU on data.gov.au; the City's own page names none and links to its data policy | Not stated | Bay-level occupancy over time: good for forecasting and for occupancy patterns. Sensors, not images | Candidate: resolve the licence on the City's data-policy page first |
| Transport for NSW **Car Park API** | Real-time Park&Ride car-park occupancy | CC BY 3.0 AU listed on data.gov.au | **Yes** (Open Data Hub sign-up) | Similar to Singapore counts | Excluded: needs an account and credential |

## Rules for any live source

- Official endpoint only; at least one minute between requests; raw JSON or image saved with URL, time and SHA-256.
- No backfill of missed periods; forecasts scored only on later observations.
- Camera images: store for counting/detection research only; never read plates or identify people; keep retention short.
- An unlabelled image feed can monitor a detector's behaviour but cannot give an accuracy figure.
- Aggregate or sensor counts are never presented as camera or segmentation accuracy.
