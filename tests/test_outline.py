# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_outline.py
# Description: Checks data/mindanao_outline.json (D-055): closed rings
#              inside the Mindanao box, every hub on (or within 5 km of)
#              the mainland ring, nearby islands in and Visayas islands
#              out, and that the outline tool is never imported by the app.
# Group members: Feevol Into
# ==============================================================
"""Tests for the Mindanao coastline file used by the intro (D-055) and as
the 3D map's offline background (D-060).

They check that data/mindanao_outline.json has closed rings inside the
Mindanao box, that every facility lies on or near the mainland ring, and
that no app file imports the outline tool.
"""

import ast
import math
import os
import unittest

from src.data_loader import load_nodes, load_outline

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUTLINE_PATH = os.path.join(DATA_DIR, "mindanao_outline.json")

# The same Mindanao box as the tool, and how far off the coast a hub may be.
MIN_LAT, MAX_LAT = 4.5, 10.5
MIN_LON, MAX_LON = 121.5, 127.0
HUB_TOLERANCE_KM = 5.0
KM_PER_DEG_LAT = 111.32


# --------------------------------------------------------------
# SECTION: Geometry helpers
# --------------------------------------------------------------
# Is a point inside a ring, and how far is it from the ring's edge.
def point_in_ring(lat, lon, ring):
    """Ray casting: count how often a ray to the east crosses the ring."""
    inside = False
    for position in range(len(ring) - 1):
        lat1, lon1 = ring[position]
        lat2, lon2 = ring[position + 1]
        if (lat1 > lat) != (lat2 > lat):
            crossing_lon = lon1 + (lat - lat1) * (lon2 - lon1) / (lat2 - lat1)
            if lon < crossing_lon:
                inside = not inside
    return inside


def distance_to_ring_km(lat, lon, ring):
    """Shortest distance from the point to any ring segment, on a local flat
    projection (fine for a few km)."""
    scale_lon = KM_PER_DEG_LAT * math.cos(math.radians(lat))
    best = float("inf")
    for position in range(len(ring) - 1):
        ax = (ring[position][1] - lon) * scale_lon
        ay = (ring[position][0] - lat) * KM_PER_DEG_LAT
        bx = (ring[position + 1][1] - lon) * scale_lon
        by = (ring[position + 1][0] - lat) * KM_PER_DEG_LAT
        dx, dy = bx - ax, by - ay
        length_sq = dx * dx + dy * dy
        t = 0.0 if length_sq == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / length_sq))
        best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


# --------------------------------------------------------------
# SECTION: Tests
# --------------------------------------------------------------
# Load the outline once and check its shape and the hubs against it.
class TestMindanaoOutline(unittest.TestCase):
    """data/mindanao_outline.json is a sensible Mindanao outline."""

    @classmethod
    def setUpClass(cls):
        cls.rings = load_outline(OUTLINE_PATH)

    def test_file_has_rings_with_reasonable_size(self):
        self.assertTrue(os.path.isfile(OUTLINE_PATH))
        self.assertGreaterEqual(len(self.rings), 1)
        total = sum(len(ring) for ring in self.rings)
        self.assertGreaterEqual(total, 300)
        self.assertLessEqual(total, 600)
        # The mainland comes first and is the biggest ring.
        self.assertEqual(len(self.rings[0]), max(len(ring) for ring in self.rings))

    def test_rings_are_closed(self):
        for ring in self.rings:
            self.assertGreaterEqual(len(ring), 4)
            self.assertEqual(ring[0], ring[-1])

    def test_every_point_inside_the_box(self):
        for ring in self.rings:
            for lat, lon in ring:
                self.assertTrue(MIN_LAT <= lat <= MAX_LAT, (lat, lon))
                self.assertTrue(MIN_LON <= lon <= MAX_LON, (lat, lon))

    def test_every_hub_on_the_mainland(self):
        mainland = self.rings[0]
        for node in load_nodes(os.path.join(DATA_DIR, "nodes.csv")):
            inside = point_in_ring(node.lat, node.lon, mainland)
            gap = distance_to_ring_km(node.lat, node.lon, mainland)
            self.assertTrue(inside or gap <= HUB_TOLERANCE_KM,
                            f"{node.name} is {gap:.1f} km outside the mainland ring")

    def test_mainland_spans_all_of_mindanao(self):
        lats = [lat for lat, _lon in self.rings[0]]
        lons = [lon for _lat, lon in self.rings[0]]
        self.assertTrue(min(lats) <= 5.7 and max(lats) >= 9.7, (min(lats), max(lats)))
        self.assertTrue(min(lons) <= 122.1 and max(lons) >= 126.4, (min(lons), max(lons)))

    def test_nearby_islands_are_in_and_visayas_islands_are_out(self):
        cases = [("Samal", 7.05, 125.73, True), ("Basilan", 6.55, 122.05, True),
                 ("Camiguin", 9.17, 124.72, True), ("Siargao", 9.87, 126.05, True),
                 ("Dinagat", 10.15, 125.60, True), ("Bohol", 9.85, 124.15, False),
                 ("Panaon", 10.05, 125.20, False), ("Siquijor", 9.20, 123.58, False)]
        for name, lat, lon, expected in cases:
            on_land = any(point_in_ring(lat, lon, ring) for ring in self.rings)
            self.assertEqual(on_land, expected, name)

    def test_helpers_on_a_square(self):
        square = [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        self.assertTrue(point_in_ring(0.5, 0.5, square))
        self.assertFalse(point_in_ring(1.5, 0.5, square))
        self.assertAlmostEqual(distance_to_ring_km(0.5, 1.01, square),
                               0.01 * KM_PER_DEG_LAT * math.cos(math.radians(0.5)), places=3)

    def test_outline_tool_is_not_imported_by_the_app(self):
        folders = ["src", "ui"]
        files = [os.path.join(PROJECT_ROOT, "streamlit_app.py"),
                 os.path.join(PROJECT_ROOT, "main.py")]
        for folder in folders:
            folder_path = os.path.join(PROJECT_ROOT, folder)
            if os.path.isdir(folder_path):
                files += [os.path.join(folder_path, name) for name in os.listdir(folder_path)
                          if name.endswith(".py")]
        for path in files:
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                for name in names:
                    self.assertFalse(name.split(".")[0] == "tools"
                                     or "build_mindanao_outline" in name,
                                     f"{path} imports {name}")


if __name__ == "__main__":
    unittest.main()
