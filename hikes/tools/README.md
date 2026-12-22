# Local GPX batch review

This is the first, privacy-preserving step toward batch-importing AllTrails hikes.
It processes GPX files on your computer and compares them with the existing
92 hike records in `hikes/index.html`.

## Run it

Requires Python 3.9+; no third-party packages.

```bash
python3 hikes/tools/gpx_review.py --map hikes/index.html --out /tmp/gpx-review.json ~/Hike\ GPX\ Inbox/*.gpx
```

The JSON report contains one candidate per GPX file, distance, elapsed time,
elevation summary, a stable track fingerprint, and the nearest existing map pin.
The nearest-pin check is only a hint: the website stores a representative point,
not the full route geometry. A human must decide whether a candidate is a new
hike or a repeat visit.

## Privacy and safety

- Keep original GPX files on your computer. This repository is public.
- The script does not upload GPX files, call AllTrails, or modify the website.
- Write generated reports outside the repository (for example, under `/tmp`).
- Do not commit raw GPX files or generated reports; they may contain precise
  start/end locations and timestamps.
- No hike is added and no visit count is changed automatically.

## Current scope

This initial tool establishes reliable batch parsing and a review artifact.
The next iteration can add a review UI and explicit decisions (add, count as a
repeat, leave unchanged, or discard), followed by a separate, approved map PR.
