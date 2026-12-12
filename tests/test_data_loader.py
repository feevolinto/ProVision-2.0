# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_data_loader.py
# Description: Unit tests for src/data_loader.py (good files, bad values, missing columns).
# Group members: Feevol Into
# ==============================================================

import os
import tempfile
import unittest

from src.data_loader import (CostConfig, DataError, load_config, load_edges,
                             load_nodes)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
NODE_HEADER = "name,node_type,city,province,lat,lon,materials,stock_capacity_tons\n"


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
        self.assertEqual(config.truck_km_per_liter, 3.5)
        self.assertEqual(config.other_cost_php_per_km, 25.0)
        self.assertEqual(config.payload_tons, 15.0)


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

    def test_config_missing_key_and_notes_ignored(self):
        path = self.write("config.json", '{"diesel_price_php_per_liter": 60,'
                                         ' "truck_km_per_liter": 3.5,'
                                         ' "payload_tons": 15, "_notes": "x"}')
        with self.assertRaises(DataError) as context:
            load_config(path)
        self.assertIn("other_cost_php_per_km", str(context.exception))

    def test_config_non_number(self):
        path = self.write("config.json", '{"diesel_price_php_per_liter": "sixty",'
                                         ' "truck_km_per_liter": 3.5,'
                                         ' "other_cost_php_per_km": 25,'
                                         ' "payload_tons": 15}')
        with self.assertRaises(DataError):
            load_config(path)

    def test_config_invalid_json(self):
        path = self.write("config.json", '{"diesel_price_php_per_liter": 60,\n oops}')
        with self.assertRaises(DataError) as context:
            load_config(path)
        self.assertIn("line 2", str(context.exception))


if __name__ == "__main__":
    unittest.main()
