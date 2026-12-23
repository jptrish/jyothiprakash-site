# Local GPX batch review

These tools process AllTrails GPX files on your computer and prepare a private,
human-reviewed decision file. They do not edit the live map.

## 1. Build the batch report

Requires Python 3.9+; no third-party packages.

```bash
python3 hikes/tools/gpx_review.py --map hikes/index.html --out /tmp/gpx-review.json ~/Hike\ GPX\ Inbox/*.gpx
```

The report contains each track's name, distance, elapsed time, elevation
summary, stable fingerprint, and nearest existing map pin. The pin comparison
is only a hint: the map stores representative points, not full route geometry.

## 2. Review each candidate in a browser

```bash
python3 hikes/tools/gpx_review_ui.py --report /tmp/gpx-review.json --map hikes/index.html --out /tmp/gpx-review.html
open /tmp/gpx-review.html
```

For each candidate, the local review page now shows ranked recommendations
from existing map records that already have saved AllTrails URLs. Ranking uses
trail-name similarity, distance from the GPX midpoint to the map pin, and
recorded mileage. These are heuristic hints, not verified matches. It also
provides several focused web searches for other AllTrails trail listings.
Open the actual trail page, inspect the route and location, paste the exact URL,
and explicitly confirm it. Nothing is automatically selected or trusted.
You may leave the URL blank if no correct page is found.

The recommendation list is generated entirely offline from the map data already
in the repository. The web-search links open in your browser; this script does
not scrape search results or call AllTrails. It therefore cannot discover and
rank brand-new AllTrails listings automatically.

Choose one explicit decision for every GPX:
- Add as a new hike.
- Count as another visit to a specifically selected existing hike.
- Keep the existing map record unchanged.
- Discard the GPX.

Export the decisions to `gpx-reviewed-decisions.json`. This file is a local
review artifact; it does not update the map or create a GitHub PR. It is the
input for a subsequent, separately reviewed map-change step.

## Privacy and safety

- Keep original GPX files, generated reports, review pages, and decision files
  on your computer. This repository is public.
- GPX tracks may expose precise start/end locations and timestamps.
- Neither script uploads GPX files, calls AllTrails, or modifies the website.
- Do not commit raw GPX files or generated review artifacts.
- No hike, URL, or visit count is added or changed automatically.
- Verify every AllTrails URL yourself. A matching name is not enough to confirm
  that a trail page represents the recorded route.
