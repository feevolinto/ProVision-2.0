# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tools/build_mindanao_outline.py
# Description: Data-prep script, run BY HAND once (D-055). Downloads
#              the Natural Earth 1:10m countries GeoJSON, keeps the
#              Mindanao polygons of the Philippines, simplifies them
#              with our own Ramer-Douglas-Peucker and saves
#              data/mindanao_outline.json for the intro animation.
#              The app never imports this file.
# Group members: Feevol Into
# ==============================================================
"""Build the Mindanao coastline used by the intro animation (run by hand).

Layer: tools (data-prep). May download over HTTPS; nothing in src/ or the
UI imports it. Its output, data/mindanao_outline.json, is read by
src/data_loader.load_outline.

Usage (from the project root):
    python3 tools/build_mindanao_outline.py
    python3 tools/build_mindanao_outline.py --source path/to/ne_10m_admin_0_countries.geojson

Key idea: take every polygon of the Philippines, keep the biggest one inside
a Mindanao box (the mainland) plus large islands close to it, then shrink
each coastline with Ramer-Douglas-Peucker (drop points that lie within about
1 km of the simplified line) so the file stays small.
The raw download is about 20+ MB, so it is kept in a temporary folder and
never stored in the repository. Natural Earth is public domain.
"""

import argparse
import json
import math
import os
import ssl
import sys
import tempfile
import urllib.error
import urllib.request


# --------------------------------------------------------------
# SECTION: Settings
# --------------------------------------------------------------
# Where to download from, which area counts as Mindanao, which islands to
# keep, and how strongly to simplify.
SOURCE_URL = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
              "master/geojson/ne_10m_admin_0_countries.geojson")
SOURCE_FILE_NAME = "ne_10m_admin_0_countries.geojson"
USER_AGENT = "ProVision2-coursework-outline/1.0"   # generic, no personal info
DOWNLOAD_TIMEOUT_SECONDS = 120

# Box around Mindanao (D-055). A polygon is kept only if its whole bounding
# box lies inside this box.
MIN_LAT, MAX_LAT = 4.5, 10.5
MIN_LON, MAX_LON = 121.5, 127.0

# Islands next to the mainland (Samal, Siargao, Dinagat, Basilan, ...) are
# kept when they are big enough AND close to the mainland. The distance rule
# drops Bohol, whose bounding box also fits inside the box but which belongs
# to the Visayas, across the Bohol Sea.
MIN_ISLAND_AREA_SQ_DEG = 0.015         # about 180 km² at this latitude
MAX_ISLAND_GAP_KM = 35.0

# Islands that pass both rules but are NOT Mindanao, named by a point inside
# their bounding box. Panaon sits just across the Surigao Strait but belongs
# to Southern Leyte (Visayas).
EXCLUDED_ISLANDS = [
    ("Panaon Island (Southern Leyte, Visayas)", 10.05, 125.20),
]

# Ramer-Douglas-Peucker tolerance in degrees (about 1 km).
RDP_TOLERANCE_DEG = 0.01

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_PATH = os.path.join(PROJECT_ROOT, "data", "mindanao_outline.json")
SOURCE_NOTE = "Natural Earth 1:10m, public domain"
EARTH_RADIUS_KM = 6371.0


# --------------------------------------------------------------
# SECTION: Download
# --------------------------------------------------------------
# Fetch the Natural Earth file, or explain how to get it by hand.
def make_tls_context():
    """python.org builds of Python on macOS may not find the system CA
    certificates, so use certifi's bundle when it is installed."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def print_manual_steps():
    """Print how to download the source file by hand and rerun with --source."""
    print("\nThe download failed. To prepare the outline by hand:")
    print("  1. Open https://github.com/nvkelso/natural-earth-vector/tree/master/geojson")
    print(f"  2. Download {SOURCE_FILE_NAME} (raw file) to any folder")
    print("  3. Run: python3 tools/build_mindanao_outline.py --source <path to that file>")


def download_source(target_dir):
    """Download the countries file into target_dir; return its path or None."""
    path = os.path.join(target_dir, SOURCE_FILE_NAME)
    print(f"Downloading {SOURCE_URL}")
    request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SECONDS,
                                    context=make_tls_context()) as response:
            data = response.read()
    except (urllib.error.URLError, OSError) as error:
        print(f"ERROR: {error}")
        return None
    with open(path, "wb") as handle:
        handle.write(data)
    print(f"Saved {len(data) / 1e6:.1f} MB to {path}")
    return path


# --------------------------------------------------------------
# SECTION: Geometry helpers (rings are lists of (lat, lon))
# --------------------------------------------------------------
# Bounding boxes, areas, distances, and the RDP line simplification.
def ring_bbox(ring):
    """Return (min_lat, max_lat, min_lon, max_lon) of a list of (lat, lon)."""
    lats = [point[0] for point in ring]
    lons = [point[1] for point in ring]
    return min(lats), max(lats), min(lons), max(lons)


def inside_box(ring):
    """True if the ring's whole bounding box lies inside the Mindanao box."""
    low_lat, high_lat, low_lon, high_lon = ring_bbox(ring)
    return (low_lat >= MIN_LAT and high_lat <= MAX_LAT
            and low_lon >= MIN_LON and high_lon <= MAX_LON)


def ring_area_sq_deg(ring):
    """Shoelace formula in plain degrees; only used to rank and filter."""
    total = 0.0
    for position in range(len(ring) - 1):
        lat1, lon1 = ring[position]
        lat2, lon2 = ring[position + 1]
        total += lon1 * lat2 - lon2 * lat1
    return abs(total) / 2.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km between two (lat, lon) points (haversine)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon2 - lon1)
    a = (math.sin(d_phi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def gap_km(ring_a, ring_b):
    """Smallest vertex-to-vertex distance between two rings. Good enough to
    tell 'just offshore' from 'across a sea' at 10m vertex density."""
    best = float("inf")
    for lat1, lon1 in ring_a:
        for lat2, lon2 in ring_b:
            # Cheap degree pre-check before the trigonometry.
            if abs(lat1 - lat2) > 1.0 or abs(lon1 - lon2) > 1.0:
                continue
            best = min(best, haversine_km(lat1, lon1, lat2, lon2))
    return best


def perpendicular_distance(point, start, end):
    """Distance (degrees) from point to the line through start and end."""
    (y, x), (y1, x1), (y2, x2) = point, start, end
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length == 0:
        return math.hypot(x - x1, y - y1)
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / length


def rdp(points, tolerance):
    """Ramer-Douglas-Peucker, written with an explicit stack (no recursion
    limit worries on long coastlines). Keeps the first and last point.

    How: for the span first..last, find the point farthest from the straight
    line between them. If it is farther than `tolerance`, keep it and split
    the span in two at that point; otherwise drop everything in between.

    Args:
        points: list of (lat, lon); tolerance: degrees.
    Returns:
        the kept points, in their original order.
    """
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        farthest_index, farthest_distance = -1, 0.0
        for index in range(first + 1, last):
            distance = perpendicular_distance(points[index], points[first], points[last])
            if distance > farthest_distance:
                farthest_index, farthest_distance = index, distance
        if farthest_index != -1 and farthest_distance > tolerance:
            keep[farthest_index] = True
            stack.append((first, farthest_index))
            stack.append((farthest_index, last))
    return [point for index, point in enumerate(points) if keep[index]]


def simplify_ring(ring, tolerance):
    """RDP on a closed ring: split it at the point farthest from the start so
    the line through first and last point is not degenerate, then re-close."""
    open_ring = ring[:-1] if ring[0] == ring[-1] else list(ring)
    start = open_ring[0]
    split = max(range(len(open_ring)),
                key=lambda i: math.hypot(open_ring[i][0] - start[0],
                                         open_ring[i][1] - start[1]))
    first_half = rdp(open_ring[:split + 1], tolerance)
    second_half = rdp(open_ring[split:] + [start], tolerance)
    simplified = first_half + second_half[1:]
    if simplified[0] != simplified[-1]:
        simplified.append(simplified[0])
    return [(round(lat, 4), round(lon, 4)) for lat, lon in simplified]


def make_clockwise(ring):
    """Clockwise on screen (north up), so the intro draws it clockwise.
    In (lon, lat) terms a clockwise ring has a negative signed area."""
    signed = 0.0
    for position in range(len(ring) - 1):
        lat1, lon1 = ring[position]
        lat2, lon2 = ring[position + 1]
        signed += lon1 * lat2 - lon2 * lat1
    return list(reversed(ring)) if signed > 0 else ring


# --------------------------------------------------------------
# SECTION: Natural Earth parsing
# --------------------------------------------------------------
# Pull the Philippine polygons out of the world file and choose the
# Mindanao ones.
def philippines_outer_rings(source_path):
    """Outer ring of every polygon of the Philippines, as (lat, lon)."""
    with open(source_path, encoding="utf-8") as handle:
        collection = json.load(handle)
    for feature in collection.get("features", []):
        properties = feature.get("properties") or {}
        if properties.get("ADM0_A3") == "PHL" or properties.get("ADMIN") == "Philippines":
            geometry = feature["geometry"]
            polygons = geometry["coordinates"]
            if geometry["type"] == "Polygon":
                polygons = [polygons]
            # GeoJSON stores [lon, lat]; holes (rings after the first) are dropped.
            return [[(point[1], point[0]) for point in polygon[0]] for polygon in polygons]
    raise ValueError("no Philippines feature found in the source file")


def pick_mindanao_rings(all_rings):
    """Mainland = biggest polygon inside the box; then nearby large islands."""
    in_box = [ring for ring in all_rings if inside_box(ring)]
    if not in_box:
        raise ValueError("no Philippine polygon lies inside the Mindanao box")
    in_box.sort(key=ring_area_sq_deg, reverse=True)
    mainland = in_box[0]
    kept = [mainland]
    for ring in in_box[1:]:
        area = ring_area_sq_deg(ring)
        if area < MIN_ISLAND_AREA_SQ_DEG:
            continue
        gap = gap_km(ring, mainland)
        low_lat, high_lat, low_lon, high_lon = ring_bbox(ring)
        excluded_name = None
        for name, lat, lon in EXCLUDED_ISLANDS:
            if low_lat <= lat <= high_lat and low_lon <= lon <= high_lon:
                excluded_name = name
        if excluded_name is not None:
            verdict = f"dropped ({excluded_name})"
        elif gap > MAX_ISLAND_GAP_KM:
            verdict = "dropped (too far)"
        else:
            verdict = "kept"
            kept.append(ring)
        print(f"  island at lat {low_lat:.2f}-{high_lat:.2f}, lon {low_lon:.2f}-{high_lon:.2f}: "
              f"area {area:.3f} sq deg, gap {gap:.1f} km -> {verdict}")
    return kept


# --------------------------------------------------------------
# SECTION: Main
# --------------------------------------------------------------
# Tie the steps together, write the JSON file and print a summary.
def build_outline(source_path, tolerance):
    """Return the simplified, clockwise Mindanao rings (mainland first)
    read from the Natural Earth file at `source_path`."""
    rings = pick_mindanao_rings(philippines_outer_rings(source_path))
    return [make_clockwise(simplify_ring(ring, tolerance)) for ring in rings]


def main():
    """Parse --source / --tolerance, build the outline, write the JSON file.

    Returns:
        0 on success, 1 if the source file could not be obtained.
    """
    parser = argparse.ArgumentParser(description="Build data/mindanao_outline.json")
    parser.add_argument("--source", help="already downloaded ne_10m_admin_0_countries.geojson")
    parser.add_argument("--tolerance", type=float, default=RDP_TOLERANCE_DEG,
                        help="RDP tolerance in degrees (default 0.01)")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as temp_dir:
        source_path = args.source or download_source(temp_dir)
        if source_path is None or not os.path.isfile(source_path):
            print_manual_steps()
            return 1
        rings = build_outline(source_path, args.tolerance)

    output = {"source": SOURCE_NOTE,
              "rings": [[[lat, lon] for lat, lon in ring] for ring in rings]}
    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        json.dump(output, handle, separators=(",", ":"))
        handle.write("\n")

    total_points = 0
    for number, ring in enumerate(rings, start=1):
        label = "mainland" if number == 1 else "island"
        print(f"ring {number} ({label}): {len(ring)} points")
        total_points += len(ring)
    every_point = [point for ring in rings for point in ring]
    low_lat, high_lat, low_lon, high_lon = ring_bbox(every_point)
    print(f"total points: {total_points}")
    print(f"bbox: lat {low_lat:.4f}..{high_lat:.4f}, lon {low_lon:.4f}..{high_lon:.4f}")
    print(f"wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
