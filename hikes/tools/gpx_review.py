#!/usr/bin/env python3
"""Build a private, local review report from one or more AllTrails GPX files.

This tool never edits the website map. It reads the existing hike records from
hikes/index.html and writes a local JSON report for human review.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def haversine_km(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(h))


def read_map_records(path):
    source = Path(path).read_text(encoding="utf-8")
    start = source.find("var hikes=[")
    if start < 0:
        raise ValueError("Could not find 'var hikes=[' in the map HTML")
    end = source.find("\n];", start)
    if end < 0:
        raise ValueError("Could not find the end of the hikes array")
    records = []
    for match in re.finditer(r"\{([^{}]+)\}", source[start:end]):
        obj = match.group(1)
        def string_field(key):
            m = re.search(r'(?:^|,)' + re.escape(key) + r':"([^"]*)"', obj)
            return m.group(1) if m else None
        def number_field(key):
            m = re.search(r'(?:^|,)' + re.escape(key) + r':(-?[0-9.]+)', obj)
            return float(m.group(1)) if m else None
        name, lat, lon = string_field("name"), number_field("lat"), number_field("lng")
        if name and lat is not None and lon is not None:
            records.append({"id": string_field("id"), "name": name,
                            "location": string_field("loc"), "lat": lat, "lng": lon,
                            "miles": number_field("miles"), "at": string_field("at")})
    if not records:
        raise ValueError("No hike records could be parsed from the map")
    return records


def parse_gpx(path):
    root = ET.parse(path).getroot()
    track = root.find(".//{*}trk")
    name = None
    if track is not None:
        node = track.find("{*}name")
        name = node.text.strip() if node is not None and node.text else None
    if not name:
        node = root.find(".//{*}metadata/{*}name")
        name = node.text.strip() if node is not None and node.text else Path(path).stem.replace("_", " ")

    points = []
    for node in root.findall(".//{*}trkpt"):
        ele = node.find("{*}ele")
        tim = node.find("{*}time")
        timestamp = None
        if tim is not None and tim.text:
            timestamp = dt.datetime.fromisoformat(tim.text.replace("Z", "+00:00"))
        points.append((float(node.attrib["lat"]), float(node.attrib["lon"]),
                       float(ele.text) if ele is not None and ele.text else None, timestamp))
    if len(points) < 2:
        raise ValueError(f"{path}: GPX contains fewer than two track points")

    distance = sum(haversine_km(a[:2], b[:2]) for a, b in zip(points, points[1:]))
    elevations = [p[2] for p in points if p[2] is not None]
    timed = [p[3] for p in points if p[3] is not None]
    gain = sum(max(0, b - a) for a, b in zip(elevations, elevations[1:]))
    midpoint = (sum(p[0] for p in points) / len(points),
                sum(p[1] for p in points) / len(points))
    fingerprint_payload = ";".join(f"{p[0]:.5f},{p[1]:.5f}" for p in points)
    fingerprint = hashlib.sha256(fingerprint_payload.encode()).hexdigest()
    return {
        "source_file": Path(path).name,
        "name": name,
        "alltrails_search_name": normalize_trail_search_name(name),
        "track_points": len(points),
        "distance_miles": round(distance / 1.609344, 2),
        "duration_minutes": round((timed[-1] - timed[0]).total_seconds() / 60, 1) if len(timed) > 1 else None,
        "elevation_gain_m": round(gain, 1) if elevations else None,
        "elevation_min_m": round(min(elevations), 1) if elevations else None,
        "elevation_max_m": round(max(elevations), 1) if elevations else None,
        "track_start_utc": timed[0].isoformat() if timed else None,
        "track_end_utc": timed[-1].isoformat() if timed else None,
        "midpoint": {"lat": round(midpoint[0], 6), "lng": round(midpoint[1], 6)},
        "fingerprint": fingerprint,
    }




def normalize_trail_search_name(name):
    """Remove activity-log wording while preserving the likely curated trail name."""
    value = re.sub(r"\\s+", " ", (name or "")).strip(" -–—")
    prefixes = (
        r"^(?:(?:early|late)\\s+)?(?:morning|afternoon|evening|night|weekend|quick|daily)\\s+",
        r"^(?:recorded|completed|finished)\\s+",
        r"^(?:my\\s+)?(?:hike|hiking|walk|walking|trail\\s+run|run)\\s+(?:at|on|to|through|around)\\s+",
        r"^(?:hiked|walked|ran)\\s+(?:at|on|to|through|around)\\s+",
        r"^(?:activity|workout)\\s+(?:at|on|for)\\s+",
    )
    changed = True
    while changed:
        changed = False
        for pattern in prefixes:
            cleaned = re.sub(pattern, "", value, flags=re.IGNORECASE).strip(" -–—")
            if cleaned != value:
                value, changed = cleaned, True
    value = re.sub(r"\\s+(?:\\|)?\\s*(?:alltrails(?:\\.com)?|gpx track)$", "", value, flags=re.IGNORECASE)
    return re.sub(r"\\s+", " ", value).strip(" -–—") or (name or "").strip()



def recommendation_score(candidate, hike):
    """Rank existing map hikes as possible AllTrails listing matches (advisory only)."""
    def tokens(value):
        words = re.findall(r"[a-z0-9]+", (value or "").lower())
        ignored = {"trail", "hike", "loop", "via", "the", "and", "to", "of"}
        return set(words) - ignored

    a, b = tokens(candidate["name"]), tokens(hike["name"])
    overlap = len(a & b) / max(1, len(a | b))
    sequence = difflib.SequenceMatcher(None, candidate["name"].lower(), hike["name"].lower()).ratio()
    name_score = max(overlap, sequence * 0.75)
    km = haversine_km(
        (candidate["midpoint"]["lat"], candidate["midpoint"]["lng"]),
        (hike["lat"], hike["lng"]),
    )
    location_score = max(0.0, 1.0 - km / 40.0)
    if candidate.get("distance_miles") and hike.get("miles"):
        ratio = min(candidate["distance_miles"], hike["miles"]) / max(candidate["distance_miles"], hike["miles"])
        distance_score = ratio
    else:
        distance_score = 0.0
    score = 0.65 * name_score + 0.25 * location_score + 0.10 * distance_score
    reasons = []
    if name_score >= 0.35:
        reasons.append("similar trail name")
    if km <= 10:
        reasons.append(f"map pin {km:.1f} km from GPX midpoint")
    if distance_score >= 0.75:
        reasons.append("similar recorded distance")
    return {
        "id": hike["id"], "name": hike["name"], "location": hike["location"],
        "alltrails_url": hike.get("at") or None,
        "score": round(score * 100),
        "name_similarity": round(name_score * 100),
        "pin_distance_km": round(km, 1),
        "distance_similarity": round(distance_score * 100),
        "reasons": reasons,
    }


def recommend_existing_hikes(candidate, existing, limit=5):
    ranked = [recommendation_score(candidate, hike) for hike in existing if hike.get("at")]
    # Avoid presenting arbitrary low-scoring records as recommendations.
    ranked = [item for item in ranked
              if item["name_similarity"] >= 20 or item["pin_distance_km"] <= 15]
    ranked.sort(key=lambda item: (item["score"], -item["pin_distance_km"]), reverse=True)
    return ranked[:limit]


def build_report(gpx_paths, map_path):
    existing = read_map_records(map_path)
    candidates = []
    for path in gpx_paths:
        item = parse_gpx(path)
        mid = (item["midpoint"]["lat"], item["midpoint"]["lng"])
        ranked = sorted((haversine_km(mid, (h["lat"], h["lng"])), h) for h in existing)
        distance, nearest = ranked[0]
        item["nearest_existing_hike"] = {
            "id": nearest["id"], "name": nearest["name"],
            "location": nearest["location"], "approx_distance_km": round(distance, 1)
        }
        item["duplicate_hint"] = "review-nearby" if distance <= 5 else "no-nearby-map-pin"
        item["alltrails_recommendations"] = recommend_existing_hikes(item, existing)
        item["suggested_action"] = "manual-review"
        candidates.append(item)
    seen = {}
    for item in candidates:
        if item["fingerprint"] in seen:
            item["same_track_as"] = seen[item["fingerprint"]]
        else:
            seen[item["fingerprint"]] = item["name"]
    return {
        "report_version": 1,
        "existing_map_record_count": len(existing),
        "candidate_count": len(candidates),
        "note": "Suggestions are advisory: the map stores point locations, not full route geometry. No map changes have been made.",
        "candidates": candidates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", required=True, help="Path to the existing hikes/index.html")
    parser.add_argument("--out", default="gpx-review.json", help="Local output JSON path")
    parser.add_argument("gpx", nargs="+", help="One or more GPX files")
    args = parser.parse_args()
    report = build_report(args.gpx, args.map)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.out}: {report['candidate_count']} candidate(s), "
          f"compared with {report['existing_map_record_count']} existing hikes.")
    for item in report["candidates"]:
        nearest = item["nearest_existing_hike"]
        print(f"- {item['name']}: {item['distance_miles']} mi; nearest map pin "
              f"{nearest['name']} ({nearest['approx_distance_km']} km); "
              f"{item['duplicate_hint']}")


if __name__ == "__main__":
    main()
