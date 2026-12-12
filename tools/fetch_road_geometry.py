# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tools/fetch_road_geometry.py
# Description: Data-prep script, run BY HAND once. Asks the public OSRM
#              demo server for the road shape of every corridor in
#              data/edges.csv and saves data/corridor_shapes.geojson.
#              Shapes are for drawing only (D-030); costs still use the
#              distances in edges.csv. The app never imports this file.
# Group members: Feevol Into
# ==============================================================
"""Fetch real road shapes for every corridor (run by hand, once).

Layer: tools (data-prep). Like tools/build_mindanao_outline.py it makes
network calls, which is why it lives in tools/: nothing in src/ or the UI
imports it, and the app never calls a routing service at runtime. Its output file,
data/corridor_shapes.geojson, is read by src/data_loader.py.

Usage (from the project root):
    python3 tools/fetch_road_geometry.py

Key idea: for each edges.csv row, ask OSRM for a driving route from one
facility to the other (through any 'via' waypoints), and save the line.
It prints a review table: our km vs OSRM km, and WARN lines when the
road shape passes within 3 km of another node (probably through another
hub) or the km differ by more than 10%. Fix those by adding 'via'
waypoints in edges.csv or by checking the distance by hand.
"""

import json
import math
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

# Let "from src..." work when run as tools/fetch_road_geometry.py.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.data_loader import load_edges, load_nodes  # noqa: E402


# --------------------------------------------------------------
# SECTION: Settings
# --------------------------------------------------------------
# Server address, politeness/retry timings, warning thresholds and paths.
OSRM_URL = ("https://router.project-osrm.org/route/v1/driving/{points}"
            "?overview=simplified&geometries=geojson")
USER_AGENT = "ProVision2-coursework-fetch/1.0"   # generic, no personal info
SECONDS_BETWEEN_REQUESTS = 1.0                   # be polite to the demo server
RETRIES = 3
RETRY_WAIT_SECONDS = 5.0
NEAR_OTHER_NODE_KM = 3.0
KM_DIFF_WARN_PERCENT = 10.0

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUTPUT_PATH = os.path.join(DATA_DIR, "corridor_shapes.geojson")


# --------------------------------------------------------------
# SECTION: Geometry helpers
# --------------------------------------------------------------
# Distances on the globe, used to flag a road that runs close to a third
# facility (which would mean the corridor really passes through it).
def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two points in km."""
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (math.sin(d_phi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    return 2 * radius * math.asin(math.sqrt(a))


def point_to_segment_km(lat, lon, a, b):
    """Approximate distance (km) from a point to segment a-b, using a flat
    projection around the point (fine for a few km near the equator)."""
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * math.cos(math.radians(lat))
    ax, ay = (a[1] - lon) * km_per_deg_lon, (a[0] - lat) * km_per_deg_lat
    bx, by = (b[1] - lon) * km_per_deg_lon, (b[0] - lat) * km_per_deg_lat
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    t = 0.0 if length_sq == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / length_sq))
    px, py = ax + t * dx, ay + t * dy
    return math.sqrt(px * px + py * py)


def closest_approach_km(lat, lon, coordinates):
    """Smallest distance from (lat, lon) to the polyline of (lat, lon) points."""
    best = float("inf")
    for i in range(len(coordinates) - 1):
        best = min(best, point_to_segment_km(lat, lon, coordinates[i], coordinates[i + 1]))
    return best


# --------------------------------------------------------------
# SECTION: OSRM request (network call; tools/ only, never at app runtime)
# --------------------------------------------------------------
# One HTTPS request per corridor, with certificate checks and retries.
def make_tls_context():
    """Certificate checks stay ON. The python.org macOS build ships without
    CA certificates, so use certifi's bundle when it is installed (it comes
    with the .venv); otherwise use the system default."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


TLS_CONTEXT = make_tls_context()


def fetch_route(points):
    """points = list of (lat, lon). Returns (coordinates as (lat, lon), km).
    Retries a few times with a pause if the server is busy or fails."""
    text = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in points)
    url = OSRM_URL.format(points=text)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_error = None
    for attempt in range(1, RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=30, context=TLS_CONTEXT) as response:
                body = json.loads(response.read().decode("utf-8"))
            if body.get("code") != "Ok" or not body.get("routes"):
                raise RuntimeError(f"OSRM answered code={body.get('code')!r}")
            route = body["routes"][0]
            coordinates = [(point[1], point[0]) for point in route["geometry"]["coordinates"]]
            return coordinates, route["distance"] / 1000.0
        except (urllib.error.URLError, RuntimeError, ValueError, KeyError) as error:
            last_error = error
            print(f"   attempt {attempt} failed: {error}")
            if attempt < RETRIES:
                time.sleep(RETRY_WAIT_SECONDS * attempt)
    raise RuntimeError(f"giving up after {RETRIES} attempts: {last_error}")


# --------------------------------------------------------------
# SECTION: Main
# --------------------------------------------------------------
# Loop over the corridors, collect shapes and warnings, write the file,
# and print the review table.
def main():
    """Fetch every corridor's shape, write the GeoJSON, print the review.

    How: for each edge, request the route, pin its ends to our node
    coordinates, compare OSRM km with our km, and check how close the line
    passes to every other node. The file is written only if at least one
    shape was fetched.

    Returns:
        0 if every corridor succeeded, 1 if any failed (process exit code).
    """
    nodes = load_nodes(os.path.join(DATA_DIR, "nodes.csv"))
    edges = load_edges(os.path.join(DATA_DIR, "edges.csv"))
    # A dict is fine here: tools/ is not an algorithm file.
    coordinate_of = {record.name: (record.lat, record.lon) for record in nodes}

    features = []
    review_rows = []
    warnings = []
    failures = []
    for number, edge in enumerate(edges, start=1):
        start = coordinate_of[edge.from_name]
        end = coordinate_of[edge.to_name]
        label = f"{edge.from_name} - {edge.to_name}"
        if number > 1:
            time.sleep(SECONDS_BETWEEN_REQUESTS)
        print(f"[{number}/{len(edges)}] {label}")
        try:
            coordinates, osrm_km = fetch_route([start] + list(edge.via) + [end])
        except RuntimeError as error:
            failures.append(f"{label}: {error}")
            continue

        # Pin the ends to our node coordinates: OSRM snaps to the nearest
        # road, which can be a few hundred metres off the city centre.
        coordinates[0] = start
        coordinates[-1] = end

        features.append({
            "type": "Feature",
            "properties": {
                "from_name": edge.from_name,
                "to_name": edge.to_name,
                "source_km": round(osrm_km, 1),
            },
            "geometry": {
                "type": "LineString",
                "coordinates": [[round(lon, 5), round(lat, 5)] for lat, lon in coordinates],
            },
        })

        diff_percent = (osrm_km - edge.distance_km) / edge.distance_km * 100.0
        flags = []
        if abs(diff_percent) > KM_DIFF_WARN_PERCENT:
            flags.append("KM")
            warnings.append(f"WARN {label}: our {edge.distance_km:.0f} km vs OSRM "
                            f"{osrm_km:.1f} km ({diff_percent:+.1f}%)")
        for record in nodes:
            if record.name in (edge.from_name, edge.to_name):
                continue
            gap = closest_approach_km(record.lat, record.lon, coordinates)
            if gap <= NEAR_OTHER_NODE_KM:
                flags.append("NEAR")
                warnings.append(f"WARN {label}: shape passes {gap:.1f} km from "
                                f"{record.name}")
        review_rows.append((label, edge.distance_km, osrm_km, diff_percent,
                            "WARN" if flags else ""))

    # Never replace a good shapes file with an empty one after a failed run.
    if features:
        with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
            json.dump({"type": "FeatureCollection", "features": features}, handle, indent=1)
            handle.write("\n")

    print()
    print(f"{'Corridor':60} {'our km':>7} {'OSRM km':>8} {'diff %':>7}")
    for label, our_km, osrm_km, diff_percent, flag in review_rows:
        print(f"{label:60} {our_km:7.0f} {osrm_km:8.1f} {diff_percent:+7.1f} {flag}")
    print()
    for line in warnings:
        print(line)
    for line in failures:
        print(f"FAILED {line}")
    if features:
        print(f"\nSaved {len(features)} of {len(edges)} corridor shapes to {OUTPUT_PATH}")
    else:
        print("\nNo shapes fetched; the shapes file was not written.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
