# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_data_loader.py
# Description: Unit tests for src/data_loader.py (good files, bad values, missing columns).
# Group members: Feevol Into
# ==============================================================

import json
import os
import tempfile
import unittest

from src.data_loader import (CostConfig, DataError, TruckType, config_for_truck,
                             load_config, load_edges, load_nodes, load_truck_types)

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


if __name__ == "__main__":
    unittest.main()
