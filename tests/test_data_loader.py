# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_data_loader.py
# Description: Unit tests for src/data_loader.py (good files, bad values, missing
#              columns, land outline D-049).
# Group members: Feevol Into
# ==============================================================

import json
import math
import os
import tempfile
import unittest

from src.data_loader import (CostConfig, DataError, TruckType, config_for_truck,
                             load_config, load_edges, load_land_outline, load_nodes,
                             load_truck_types)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
NODE_HEADER = "name,node_type,city,province,lat,lon,materials,stock_capacity_tons\n"


def good_config_dict():
    """A valid D-042 config.json as a dict; tests break one thing at a time."""
    return {
        "diesel_price_php_per_liter": 60,
        "driver_php_per_km": 12,
        "tolls_fees_php_per_km": 5,
        "maintenance_php_per_km": 8,
        "truck_types": [
            {"name": "6-wheeler", "payload_tons": 8, "km_per_liter": 5.0},
            {"name": "10-wheeler", "payload_tons": 15, "km_per_liter": 3.5},
        ],
        "default_truck": "10-wheeler",
        "_notes": "ignored",
    }


# --------------------------------------------------------------
# SECTION: Helpers
# --------------------------------------------------------------
class TempFileMixin:
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def write(self, file_name, text):
        path = os.path.join(self.temp_dir.name, file_name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path


# --------------------------------------------------------------
# SECTION: Real data files
# --------------------------------------------------------------
class TestRealData(unittest.TestCase):
    def test_nodes_load_with_type_split(self):
        nodes = load_nodes(os.path.join(DATA_DIR, "nodes.csv"))
        self.assertEqual(len(nodes), 15)
        counts = [sum(1 for n in nodes if n.node_type == t)
                  for t in ("Supplier", "Branch", "Depot", "Project site")]
        self.assertEqual(counts, [3, 5, 3, 4])
        self.assertIsInstance(nodes[0].materials, list)
        self.assertIn("cement", nodes[0].materials)

    def test_edges_load_unverified_and_match_node_names(self):
        nodes = load_nodes(os.path.join(DATA_DIR, "nodes.csv"))
        edges = load_edges(os.path.join(DATA_DIR, "edges.csv"))
        names = [n.name for n in nodes]
        self.assertEqual(len(edges), 22)
        for edge in edges:
            self.assertFalse(edge.verified)
            self.assertIn(edge.from_name, names)
            self.assertIn(edge.to_name, names)
            self.assertGreater(edge.distance_km, 0)

    def test_config_loads(self):
        config = load_config(os.path.join(DATA_DIR, "config.json"))
        self.assertIsInstance(config, CostConfig)
        self.assertEqual(config.diesel_price_php_per_liter, 60.0)
        self.assertEqual(config.truck_km_per_liter, 3.5)
        self.assertEqual(config.payload_tons, 15.0)
        self.assertEqual(config.driver_php_per_km, 12.0)
        self.assertEqual(config.tolls_fees_php_per_km, 5.0)
        self.assertEqual(config.maintenance_php_per_km, 8.0)
        self.assertEqual(config.truck_name, "10-wheeler")
        # The old single rate is now the sum of the three (D-042).
        self.assertEqual(config.other_cost_php_per_km, 25.0)

    def test_truck_types_load_in_file_order(self):
        trucks = load_truck_types(os.path.join(DATA_DIR, "config.json"))
        self.assertEqual([(t.name, t.payload_tons, t.km_per_liter) for t in trucks],
                         [("6-wheeler", 8.0, 5.0), ("10-wheeler", 15.0, 3.5),
                          ("Trailer", 25.0, 2.5)])
        self.assertIsInstance(trucks[0], TruckType)

    def test_config_for_truck_returns_new_config(self):
        config = load_config(os.path.join(DATA_DIR, "config.json"))
        trailer = TruckType(name="Trailer", payload_tons=25.0, km_per_liter=2.5)
        new_config = config_for_truck(config, trailer)
        self.assertIsNot(new_config, config)
        self.assertEqual((new_config.truck_name, new_config.payload_tons,
                          new_config.truck_km_per_liter), ("Trailer", 25.0, 2.5))
        self.assertEqual(new_config.driver_php_per_km, config.driver_php_per_km)
        self.assertEqual(new_config.diesel_price_php_per_liter,
                         config.diesel_price_php_per_liter)
        self.assertEqual(config.truck_name, "10-wheeler")   # original unchanged


# --------------------------------------------------------------
# SECTION: Bad files
# --------------------------------------------------------------
class TestBadFiles(TempFileMixin, unittest.TestCase):
    def test_bad_number_reports_file_and_line(self):
        path = self.write("nodes.csv", NODE_HEADER
                          + "A,Supplier,X,Y,7.0,125.0,cement,100\n"
                          + "B,Branch,X,Y,abc,125.0,cement,100\n")
        with self.assertRaises(DataError) as context:
            load_nodes(path)
        self.assertIn("nodes.csv line 3", str(context.exception))
        self.assertIn("lat", str(context.exception))

    def test_missing_column(self):
        path = self.write("edges.csv", "from_name,to_name,verified\nA,B,false\n")
        with self.assertRaises(DataError) as context:
            load_edges(path)
        self.assertIn("edges.csv line 1", str(context.exception))
        self.assertIn("distance_km", str(context.exception))

    def test_bad_verified_value(self):
        path = self.write("edges.csv", "from_name,to_name,distance_km,verified\n"
                                       "A,B,10,maybe\n")
        with self.assertRaises(DataError) as context:
            load_edges(path)
        self.assertIn("line 2", str(context.exception))

    def test_unknown_node_type(self):
        path = self.write("nodes.csv", NODE_HEADER + "A,Warehouse,X,Y,7,125,cement,1\n")
        with self.assertRaises(DataError):
            load_nodes(path)

    def test_wrong_value_count(self):
        path = self.write("nodes.csv", NODE_HEADER + "A,Supplier,X\n")
        with self.assertRaises(DataError) as context:
            load_nodes(path)
        self.assertIn("line 2", str(context.exception))

    def test_missing_file(self):
        with self.assertRaises(DataError):
            load_nodes(os.path.join(self.temp_dir.name, "nope.csv"))

    def write_config(self, data):
        return self.write("config.json", json.dumps(data))

    def test_config_good_file_and_notes_ignored(self):
        config = load_config(self.write_config(good_config_dict()))
        self.assertEqual(config.other_cost_php_per_km, 25.0)
        self.assertEqual(config.truck_name, "10-wheeler")

    def test_config_missing_key(self):
        data = good_config_dict()
        del data["tolls_fees_php_per_km"]
        with self.assertRaises(DataError) as context:
            load_config(self.write_config(data))
        self.assertIn("tolls_fees_php_per_km", str(context.exception))

    def test_old_config_with_single_other_rate_is_rejected(self):
        old = {"diesel_price_php_per_liter": 60, "truck_km_per_liter": 3.5,
               "other_cost_php_per_km": 25, "payload_tons": 15}
        with self.assertRaises(DataError) as context:
            load_config(self.write_config(old))
        self.assertIn("other_cost_php_per_km", str(context.exception))

    def test_config_non_number(self):
        data = good_config_dict()
        data["diesel_price_php_per_liter"] = "sixty"
        with self.assertRaises(DataError):
            load_config(self.write_config(data))

    def test_config_each_rate_must_be_positive(self):
        for key in ("driver_php_per_km", "tolls_fees_php_per_km", "maintenance_php_per_km"):
            data = good_config_dict()
            data[key] = 0
            with self.assertRaises(DataError) as context:
                load_config(self.write_config(data))
            self.assertIn(key, str(context.exception))

    def test_truck_types_errors(self):
        empty = good_config_dict()
        empty["truck_types"] = []
        duplicate = good_config_dict()
        duplicate["truck_types"].append({"name": "6-wheeler", "payload_tons": 9,
                                         "km_per_liter": 4})
        non_positive = good_config_dict()
        non_positive["truck_types"][0]["payload_tons"] = 0
        unknown_default = good_config_dict()
        unknown_default["default_truck"] = "Jeepney"
        missing_key = good_config_dict()
        del missing_key["truck_types"][1]["km_per_liter"]
        for data in (empty, duplicate, non_positive, unknown_default, missing_key):
            path = self.write_config(data)
            with self.assertRaises(DataError):
                load_truck_types(path)
            with self.assertRaises(DataError):
                load_config(path)

    def test_config_invalid_json(self):
        path = self.write("config.json", '{"diesel_price_php_per_liter": 60,\n oops}')
        with self.assertRaises(DataError) as context:
            load_config(path)
        self.assertIn("line 2", str(context.exception))


# --------------------------------------------------------------
# SECTION: Land outline (D-049)
# --------------------------------------------------------------
OUTLINE_PATH = os.path.join(DATA_DIR, "mindanao_outline.geojson")
KM_PER_DEGREE = 111.2
SMALL_SQUARE = [[125, 7], [126, 7], [126, 8], [125, 8], [125, 7]]      # [lon, lat]
BIG_SQUARE = [[121, 5], [124, 5], [124, 8], [121, 8], [121, 5]]
HOLE = [[122, 6], [123, 6], [123, 7], [122, 6]]


def is_inside(ring, lat, lon):
    """Ray casting: a point is inside if a line going east from it crosses
    the ring an odd number of times."""
    inside = False
    for (lat_a, lon_a), (lat_b, lon_b) in zip(ring, ring[1:]):
        if (lat_a > lat) != (lat_b > lat):
            crossing_lon = lon_a + (lat - lat_a) / (lat_b - lat_a) * (lon_b - lon_a)
            if lon < crossing_lon:
                inside = not inside
    return inside


def km_to_ring(ring, lat, lon):
    """Shortest distance from a point to the ring's edge, on a flat local map
    centred on the point (accurate enough over a few km)."""
    lon_scale = KM_PER_DEGREE * math.cos(math.radians(lat))
    best = float("inf")
    for (lat_a, lon_a), (lat_b, lon_b) in zip(ring, ring[1:]):
        ax, ay = (lon_a - lon) * lon_scale, (lat_a - lat) * KM_PER_DEGREE
        bx, by = (lon_b - lon) * lon_scale, (lat_b - lat) * KM_PER_DEGREE
        dx, dy = bx - ax, by - ay
        length_squared = dx * dx + dy * dy
        along = 0.0
        if length_squared > 0:
            along = max(0.0, min(1.0, -(ax * dx + ay * dy) / length_squared))
        best = min(best, math.hypot(ax + along * dx, ay + along * dy))
    return best


class TestRealLandOutline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rings = load_land_outline(OUTLINE_PATH)

    def test_rings_are_closed_lat_lon_points(self):
        self.assertGreater(len(self.rings), 1)
        for ring in self.rings:
            self.assertGreaterEqual(len(ring), 4)
            self.assertEqual(ring[0], ring[-1])
            for lat, lon in ring:
                self.assertTrue(5 <= lat <= 10.6 and 121 <= lon <= 127, (lat, lon))
        json.dumps(self.rings)   # plain lists: can go straight to the browser

    def test_mainland_comes_first(self):
        lats = [point[0] for point in self.rings[0]]
        lons = [point[1] for point in self.rings[0]]
        self.assertLessEqual(min(lats), 5.7)
        self.assertGreaterEqual(max(lats), 9.7)
        self.assertLessEqual(min(lons), 122.1)
        self.assertGreaterEqual(max(lons), 126.4)

    def test_nearby_islands_in_visayas_out(self):
        def on_land(lat, lon):
            return any(is_inside(ring, lat, lon) for ring in self.rings)
        for name, lat, lon in (("Samal", 7.05, 125.73), ("Basilan", 6.55, 122.05),
                               ("Camiguin", 9.17, 124.72), ("Siargao", 9.87, 126.05),
                               ("Dinagat", 10.15, 125.60)):
            self.assertTrue(on_land(lat, lon), name)
        for name, lat, lon in (("Bohol", 9.85, 124.15), ("Leyte", 10.90, 124.85),
                               ("Negros", 9.60, 122.90), ("Siquijor", 9.20, 123.58)):
            self.assertFalse(on_land(lat, lon), name)

    def test_every_hub_is_on_land_or_within_5_km(self):
        for node in load_nodes(os.path.join(DATA_DIR, "nodes.csv")):
            if not any(is_inside(ring, node.lat, node.lon) for ring in self.rings):
                gap = min(km_to_ring(ring, node.lat, node.lon) for ring in self.rings)
                self.assertLessEqual(gap, 5.0, f"{node.name} is {gap:.1f} km off the coast")

    def test_file_is_small_and_records_its_source(self):
        self.assertLess(os.path.getsize(OUTLINE_PATH), 200_000)
        with open(OUTLINE_PATH, encoding="utf-8") as handle:
            features = json.load(handle)["features"]
        for feature in features:
            self.assertEqual(feature["properties"]["source"], "Natural Earth")
            self.assertEqual(feature["properties"]["licence"], "public domain")
            self.assertIn("scale", feature["properties"])


class TestLandOutlineFiles(TempFileMixin, unittest.TestCase):
    def write_outline(self, *geometries):
        features = [{"type": "Feature", "properties": {},
                     "geometry": {"type": kind, "coordinates": coordinates}}
                    for kind, coordinates in geometries]
        return self.write("outline.geojson",
                          json.dumps({"type": "FeatureCollection", "features": features}))

    def assert_data_error(self, path):
        with self.assertRaises(DataError) as context:
            load_land_outline(path)
        self.assertIn("outline.geojson", str(context.exception))

    def test_missing_file_gives_empty_list(self):
        self.assertEqual(load_land_outline(os.path.join(self.temp_dir.name, "nope")), [])

    def test_polygon_is_converted_to_lat_lon(self):
        rings = load_land_outline(self.write_outline(("Polygon", [SMALL_SQUARE])))
        self.assertEqual(rings, [[[7.0, 125.0], [7.0, 126.0], [8.0, 126.0],
                                  [8.0, 125.0], [7.0, 125.0]]])

    def test_multipolygon_loads_largest_first(self):
        rings = load_land_outline(self.write_outline(
            ("MultiPolygon", [[SMALL_SQUARE], [BIG_SQUARE]])))
        self.assertEqual([ring[0] for ring in rings], [[5.0, 121.0], [7.0, 125.0]])

    def test_largest_first_across_features(self):
        rings = load_land_outline(self.write_outline(
            ("Polygon", [SMALL_SQUARE]), ("Polygon", [BIG_SQUARE])))
        self.assertEqual(rings[0][0], [5.0, 121.0])

    def test_holes_are_ignored(self):
        for geometry in (("Polygon", [BIG_SQUARE, HOLE]),
                         ("MultiPolygon", [[BIG_SQUARE, HOLE]])):
            rings = load_land_outline(self.write_outline(geometry))
            self.assertEqual(len(rings), 1)
            self.assertEqual(rings[0][0], [5.0, 121.0])

    def test_invalid_json_names_file_and_line(self):
        path = self.write("outline.geojson", '{"type": "FeatureCollection",\n oops}')
        with self.assertRaises(DataError) as context:
            load_land_outline(path)
        self.assertIn("outline.geojson line 2", str(context.exception))

    def test_wrong_top_level_or_features(self):
        for text in ("[]", '{"type": "Polygon"}', '{"type": "FeatureCollection"}',
                     '{"type": "FeatureCollection", "features": [5]}'):
            self.assert_data_error(self.write("outline.geojson", text))

    def test_wrong_geometry(self):
        for geometry in (("LineString", SMALL_SQUARE), ("Polygon", None),
                         ("Polygon", []), ("MultiPolygon", [[]])):
            self.assert_data_error(self.write_outline(geometry))

    def test_bad_rings(self):
        too_short = [[125, 7], [126, 7], [125, 7]]
        not_closed = SMALL_SQUARE[:-1]
        not_a_number = [[125, 7], [126, "7"], [126, 8], [125, 7]]
        swapped = [[7, 125], [7, 126], [8, 126], [7, 125]]
        for ring in (too_short, not_closed, not_a_number, swapped):
            self.assert_data_error(self.write_outline(("Polygon", [ring])))


if __name__ == "__main__":
    unittest.main()
