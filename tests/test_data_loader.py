# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_data_loader.py
# Description: Unit tests for src/data_loader.py (good files, bad values,
#              missing columns, rate tables D-050, outline D-055).
# Group members: Feevol Into
# ==============================================================
"""Tests for the file readers in src/data_loader.py.

The real data files must load cleanly; small broken files written to a
temporary folder must raise DataError with a message naming the file, the
line and the problem. Covers nodes, edges, config.json, the three rate
tables (D-050) and the Mindanao outline (D-055).
"""

import json
import os
import tempfile
import unittest

from src.data_loader import (CostConfig, CrewRate, DataError, EdgeRecord, TruckType,
                             fee_column_name, load_config, load_corridor_fees,
                             load_crew_rates, load_edges, load_nodes, load_outline,
                             load_trucks)

# --------------------------------------------------------------
# SECTION: Shared test data
# --------------------------------------------------------------
# CSV headers, truck names and two tiny corridors reused by many tests.
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
NODE_HEADER = "name,node_type,city,province,lat,lon,materials,stock_capacity_tons\n"
TRUCK_HEADER = "truck_type,payload_tons,km_per_liter,maintenance_php_per_km,drivers,helpers,verified\n"
CREW_HEADER = "role,daily_rate_php,meal_allowance_php_per_day,verified\n"
FEE_HEADER = "from_name,to_name,fee_6_wheeler,fee_10_wheeler,note,verified\n"
TRUCK_NAMES = ["6-wheeler", "10-wheeler"]
CORRIDORS = [EdgeRecord("A", "B", 10.0, False), EdgeRecord("B", "C", 20.0, False)]


def good_config_dict():
    """A valid config.json (D-050..D-052) as a dict; tests break one thing at a time."""
    return {
        "diesel_price_php_per_liter": 60,
        "average_speed_kph": 40,
        "driving_hours_per_day": 10,
        "planning_truck": "10-wheeler",
        "_notes": "ignored",
    }


# --------------------------------------------------------------
# SECTION: Helpers
# --------------------------------------------------------------
# Every "bad file" test writes its own small file into a temp folder.
class TempFileMixin:
    """Gives a test class a fresh temporary folder (removed afterwards) and
    a write() helper for creating files in it."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def write(self, file_name, text):
        """Write `text` to `file_name` in the temp folder; return its path."""
        path = os.path.join(self.temp_dir.name, file_name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path


# --------------------------------------------------------------
# SECTION: Real data files
# --------------------------------------------------------------
# The files in data/ must always load and have the expected shape.
class TestRealData(unittest.TestCase):
    """Load every real file in data/ and check counts and key values."""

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
        self.assertEqual(config.average_speed_kph, 40.0)
        self.assertEqual(config.driving_hours_per_day, 10.0)
        self.assertEqual(config.planning_truck, "10-wheeler")
        self.assertFalse(hasattr(config, "other_cost_php_per_km"))

    def test_trucks_load_in_file_order(self):
        trucks = load_trucks(os.path.join(DATA_DIR, "trucks.csv"))
        self.assertEqual([(t.truck_type, t.payload_tons, t.km_per_liter,
                           t.maintenance_php_per_km, t.drivers, t.helpers) for t in trucks],
                         [("6-wheeler", 8.0, 5.0, 6.0, 1, 1),
                          ("10-wheeler", 15.0, 3.5, 9.0, 1, 2),
                          ("Trailer", 25.0, 2.5, 14.0, 1, 2)])
        self.assertIsInstance(trucks[0], TruckType)
        self.assertIsInstance(trucks[0].drivers, int)
        self.assertTrue(all(not t.verified for t in trucks))

    def test_crew_rates_load(self):
        crew = load_crew_rates(os.path.join(DATA_DIR, "crew_rates.csv"))
        self.assertEqual([(c.role, c.daily_rate_php, c.meal_allowance_php_per_day) for c in crew],
                         [("Driver", 1000.0, 300.0), ("Helper", 700.0, 300.0)])
        self.assertIsInstance(crew[0], CrewRate)

    def test_corridor_fees_cover_all_22_corridors(self):
        trucks = [t.truck_type for t in load_trucks(os.path.join(DATA_DIR, "trucks.csv"))]
        edges = load_edges(os.path.join(DATA_DIR, "edges.csv"))
        fees = load_corridor_fees(os.path.join(DATA_DIR, "corridor_fees.csv"), trucks, edges)
        self.assertEqual(len(fees), 22)
        for row in fees:
            self.assertEqual(row.fees, [("6-wheeler", 100.0), ("10-wheeler", 150.0),
                                        ("Trailer", 250.0)])
            self.assertEqual(row.note, "estimate")
            self.assertFalse(row.verified)

    def test_fee_column_name(self):
        self.assertEqual(fee_column_name("6-wheeler"), "fee_6_wheeler")
        self.assertEqual(fee_column_name("10-wheeler"), "fee_10_wheeler")
        self.assertEqual(fee_column_name("Trailer"), "fee_trailer")
        self.assertEqual(fee_column_name("Big Box-Truck"), "fee_big_box_truck")


# --------------------------------------------------------------
# SECTION: Bad node / edge files
# --------------------------------------------------------------
# Each broken file must be rejected with a clear, located message.
class TestBadFiles(TempFileMixin, unittest.TestCase):
    """Broken nodes.csv / edges.csv files raise DataError naming file and line."""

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



# --------------------------------------------------------------
# SECTION: config.json (D-050..D-052)
# --------------------------------------------------------------
# Start from good_config_dict() and break one key at a time.
class TestConfig(TempFileMixin, unittest.TestCase):
    """load_config accepts a good file and rejects missing, bad or old keys."""

    def write_config(self, data):
        """Write `data` as config.json in the temp folder; return its path."""
        return self.write("config.json", json.dumps(data))

    def test_good_file_and_notes_ignored(self):
        config = load_config(self.write_config(good_config_dict()))
        self.assertEqual(config, CostConfig(60.0, 40.0, 10.0, "10-wheeler"))

    def test_missing_key(self):
        for key in ("diesel_price_php_per_liter", "average_speed_kph",
                    "driving_hours_per_day", "planning_truck"):
            data = good_config_dict()
            del data[key]
            with self.assertRaises(DataError) as context:
                load_config(self.write_config(data))
            self.assertIn(key, str(context.exception))

    def test_old_d042_config_is_rejected_with_a_hint(self):
        old = {"diesel_price_php_per_liter": 60, "driver_php_per_km": 12,
               "tolls_fees_php_per_km": 5, "maintenance_php_per_km": 8,
               "truck_types": [], "default_truck": "10-wheeler"}
        with self.assertRaises(DataError) as context:
            load_config(self.write_config(old))
        self.assertIn("average_speed_kph", str(context.exception))
        self.assertIn("trucks.csv", str(context.exception))

    def test_non_number_and_non_positive(self):
        for key, value in (("diesel_price_php_per_liter", "sixty"),
                           ("average_speed_kph", 0), ("driving_hours_per_day", -1),
                           ("average_speed_kph", True)):
            data = good_config_dict()
            data[key] = value
            with self.assertRaises(DataError) as context:
                load_config(self.write_config(data))
            self.assertIn(key, str(context.exception))

    def test_planning_truck_must_be_text(self):
        data = good_config_dict()
        data["planning_truck"] = "   "
        with self.assertRaises(DataError):
            load_config(self.write_config(data))

    def test_invalid_json(self):
        path = self.write("config.json", '{"diesel_price_php_per_liter": 60,\n oops}')
        with self.assertRaises(DataError) as context:
            load_config(path)
        self.assertIn("line 2", str(context.exception))


# --------------------------------------------------------------
# SECTION: trucks.csv and crew_rates.csv (D-050)
# --------------------------------------------------------------
# Value rules for truck specs and crew pay.
class TestTrucksAndCrew(TempFileMixin, unittest.TestCase):
    """load_trucks / load_crew_rates reject bad numbers, duplicates and
    missing roles."""

    def trucks_with(self, row):
        """Write a trucks.csv holding one good 6-wheeler plus `row`; return its path."""
        return self.write("trucks.csv", TRUCK_HEADER + "6-wheeler,8,5.0,6.00,1,1,false\n" + row)

    def test_bad_truck_values(self):
        bad_rows = {
            "payload_tons": "X,0,3.5,9,1,2,false\n",
            "km_per_liter": "X,15,-1,9,1,2,false\n",
            "maintenance_php_per_km": "X,15,3.5,0,1,2,false\n",
            "drivers": "X,15,3.5,9,1.5,2,false\n",        # not whole
            "helpers": "X,15,3.5,9,1,-1,false\n",
        }
        for column, row in bad_rows.items():
            with self.assertRaises(DataError, msg=column) as context:
                load_trucks(self.trucks_with(row))
            self.assertIn(column, str(context.exception))
            self.assertIn("trucks.csv line 3", str(context.exception))

    def test_zero_drivers_rejected_and_zero_helpers_allowed(self):
        with self.assertRaises(DataError):
            load_trucks(self.trucks_with("X,15,3.5,9,0,2,false\n"))
        trucks = load_trucks(self.trucks_with("X,15,3.5,9,1,0,false\n"))
        self.assertEqual(trucks[1].helpers, 0)

    def test_whole_number_written_as_decimal_is_fine(self):
        trucks = load_trucks(self.trucks_with("X,15,3.5,9,1.0,2.0,true\n"))
        self.assertEqual((trucks[1].drivers, trucks[1].helpers), (1, 2))
        self.assertTrue(trucks[1].verified)

    def test_duplicate_and_empty_trucks(self):
        with self.assertRaises(DataError) as context:
            load_trucks(self.trucks_with("6-WHEELER,9,4,9,1,1,false\n"))
        self.assertIn("duplicate", str(context.exception))
        with self.assertRaises(DataError):
            load_trucks(self.write("trucks.csv", TRUCK_HEADER))

    def test_missing_truck_column(self):
        path = self.write("trucks.csv", "truck_type,payload_tons,km_per_liter,drivers,helpers,"
                                        "verified\nX,1,1,1,1,false\n")
        with self.assertRaises(DataError) as context:
            load_trucks(path)
        self.assertIn("maintenance_php_per_km", str(context.exception))

    def test_bad_crew_rates(self):
        cases = [
            (CREW_HEADER + "Driver,0,300,false\nHelper,700,300,false\n", "daily_rate_php"),
            (CREW_HEADER + "Driver,1000,-5,false\nHelper,700,300,false\n",
             "meal_allowance_php_per_day"),
            (CREW_HEADER + "Driver,1000,300,false\n", "Helper"),
            (CREW_HEADER + "Driver,1000,300,false\nHelper,700,300,false\n"
             "driver,900,300,false\n", "duplicate"),
        ]
        for text, expected in cases:
            with self.assertRaises(DataError) as context:
                load_crew_rates(self.write("crew_rates.csv", text))
            self.assertIn(expected, str(context.exception))

    def test_meal_allowance_may_be_zero(self):
        crew = load_crew_rates(self.write("crew_rates.csv", CREW_HEADER
                                          + "Driver,1000,0,false\nHelper,700,0,false\n"))
        self.assertEqual(crew[0].meal_allowance_php_per_day, 0.0)


# --------------------------------------------------------------
# SECTION: corridor_fees.csv (D-050)
# --------------------------------------------------------------
# Fee rows must cover every corridor and every truck, in either direction.
class TestCorridorFees(TempFileMixin, unittest.TestCase):
    """load_corridor_fees against the two-corridor CORRIDORS list."""

    def load(self, text, trucks=None):
        """Write `text` as corridor_fees.csv and load it for `trucks`
        (default TRUCK_NAMES) and CORRIDORS."""
        return load_corridor_fees(self.write("corridor_fees.csv", text),
                                  trucks or TRUCK_NAMES, CORRIDORS)

    def test_good_file_either_direction_and_zero_fee(self):
        fees = self.load(FEE_HEADER + "A,B,100,150,estimate,false\n"
                                      "C,B,0,0,,true\n")      # reversed, fee 0, empty note
        self.assertEqual(fees[1].fees, [("6-wheeler", 0.0), ("10-wheeler", 0.0)])
        self.assertEqual(fees[1].note, "")
        self.assertTrue(fees[1].verified)

    def test_missing_fee_column_names_the_truck(self):
        with self.assertRaises(DataError) as context:
            self.load(FEE_HEADER + "A,B,100,150,estimate,false\nB,C,1,2,x,false\n",
                      trucks=TRUCK_NAMES + ["Trailer"])
        self.assertIn("Trailer", str(context.exception))
        self.assertIn("fee_trailer", str(context.exception))

    def test_missing_corridor_names_the_corridor(self):
        with self.assertRaises(DataError) as context:
            self.load(FEE_HEADER + "A,B,100,150,estimate,false\n")
        self.assertIn("'B' - 'C'", str(context.exception))

    def test_negative_fee_unknown_and_duplicate_corridor(self):
        cases = [
            (FEE_HEADER + "A,B,-1,150,e,false\nB,C,1,1,e,false\n", "fee_6_wheeler"),
            (FEE_HEADER + "A,B,1,1,e,false\nB,C,1,1,e,false\nA,C,1,1,e,false\n",
             "not in edges.csv"),
            (FEE_HEADER + "A,B,1,1,e,false\nB,C,1,1,e,false\nB,A,1,1,e,false\n", "duplicate"),
            (FEE_HEADER + "A,B,,1,e,false\nB,C,1,1,e,false\n", "empty"),
        ]
        for text, expected in cases:
            with self.assertRaises(DataError) as context:
                self.load(text)
            self.assertIn(expected, str(context.exception))
            self.assertIn("corridor_fees.csv line", str(context.exception))

    def test_missing_note_column(self):
        with self.assertRaises(DataError) as context:
            self.load("from_name,to_name,fee_6_wheeler,fee_10_wheeler,verified\n")
        self.assertIn("note", str(context.exception))


# --------------------------------------------------------------
# SECTION: mindanao_outline.json (D-055)
# --------------------------------------------------------------
# The outline is optional; when present it must be well-formed rings.
class TestLoadOutline(TempFileMixin, unittest.TestCase):
    """load_outline: missing file -> [], good rings -> (lat, lon) tuples,
    malformed rings -> DataError."""

    def test_missing_file_gives_empty_list(self):
        self.assertEqual(load_outline(os.path.join(self.temp_dir.name, "nope.json")), [])

    def test_rings_are_lat_lon_tuples(self):
        path = self.write("outline.json", json.dumps(
            {"source": "x", "rings": [[[7, 125], [7, 126], [8, 126], [7, 125]]]}))
        self.assertEqual(load_outline(path), [[(7.0, 125.0), (7.0, 126.0), (8.0, 126.0),
                                               (7.0, 125.0)]])

    def test_bad_file(self):
        for text in ("{oops", json.dumps({"source": "x"}),
                     json.dumps({"rings": [[[7, 125], [7, 126]]]}),
                     json.dumps({"rings": [[[7], [7, 126], [8, 126], [7]]]}),
                     json.dumps({"rings": 5}), json.dumps([])):
            with self.assertRaises(DataError) as context:
                load_outline(self.write("outline.json", text))
            self.assertIn("outline.json", str(context.exception))

    def test_invalid_json_names_the_line(self):
        with self.assertRaises(DataError) as context:
            load_outline(self.write("outline.json", '{"source": "x",\n oops}'))
        self.assertIn("outline.json line 2", str(context.exception))

    def test_point_that_is_not_numbers_names_the_ring(self):
        for bad_point in (["seven", 126], [None, 126]):
            path = self.write("outline.json", json.dumps(
                {"rings": [[[7, 125], bad_point, [8, 126], [7, 125]]]}))
            with self.assertRaises(DataError) as context:
                load_outline(path)
            self.assertIn("outline.json: ring 1", str(context.exception))

    def test_ring_that_is_not_closed_is_rejected(self):
        path = self.write("outline.json", json.dumps(
            {"rings": [[[7, 125], [7, 126], [8, 126], [8, 125]]]}))
        with self.assertRaises(DataError) as context:
            load_outline(path)
        self.assertIn("not closed", str(context.exception))


if __name__ == "__main__":
    unittest.main()
