# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_rates.py
# Description: Unit tests for src/rates.py (D-050, D-054): corridor key,
#              hash-table lookups, crew cost per day, what-if overrides.
# Group members: Feevol Into
# ==============================================================
"""Tests for the rate tables in src/rates.py (D-050, D-054).

They check the direction-free corridor key, hash-table lookups of trucks,
crew and fees on the real data, the daily crew cost, that with_overrides
returns a new validated object, and that rates.py uses no dict or set.
"""

import ast
import dataclasses
import os
import unittest

from src.data_loader import CorridorFee, CrewRate, DataError, TruckType
from src.hash_table import HashTable
from src.rates import RateTables, build_rate_tables, corridor_key

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")


# --------------------------------------------------------------
# SECTION: Corridor key
# --------------------------------------------------------------
# The same road must give the same key from either end.
class TestCorridorKey(unittest.TestCase):
    """corridor_key ignores name order, case and extra spaces."""

    def test_order_does_not_matter(self):
        self.assertEqual(corridor_key("B", "a"), corridor_key("a", "B"))
        self.assertEqual(corridor_key("Tagum Branch", "Davao Main Supply"),
                         "davao main supply|tagum branch")

    def test_case_and_spaces_do_not_matter(self):
        self.assertEqual(corridor_key("  davao   MAIN supply ", "TAGUM branch"),
                         corridor_key("Davao Main Supply", "Tagum Branch"))


# --------------------------------------------------------------
# SECTION: Real rate tables
# --------------------------------------------------------------
# Lookups on the tables built from data/.
class TestRateTablesRealData(unittest.TestCase):
    """truck / crew_rate / fee lookups and daily crew cost on real data."""

    @classmethod
    def setUpClass(cls):
        cls.rates = build_rate_tables(DATA_DIR)

    def test_tables_are_our_hash_tables(self):
        self.assertIsInstance(self.rates.trucks, HashTable)
        self.assertIsInstance(self.rates.crew, HashTable)
        self.assertIsInstance(self.rates.fees, HashTable)
        self.assertEqual(self.rates.trucks.size(), 3)
        self.assertEqual(self.rates.crew.size(), 2)
        self.assertEqual(self.rates.fees.size(), 22)

    def test_truck_lookup_and_unknown_truck(self):
        self.assertEqual(self.rates.truck("  10-WHEELER ").payload_tons, 15.0)
        with self.assertRaises(DataError) as context:
            self.rates.truck("Jeepney")
        self.assertIn("Jeepney", str(context.exception))

    def test_truck_names_in_file_order(self):
        self.assertEqual(self.rates.truck_names(), ["6-wheeler", "10-wheeler", "Trailer"])

    def test_daily_crew_cost(self):
        # 10-wheeler: 1 driver + 2 helpers = 1×(1000+300) + 2×(700+300) = 3300
        self.assertEqual(self.rates.daily_crew_cost(self.rates.truck("10-wheeler")), 3300.0)
        # 6-wheeler: 1×1300 + 1×1000 = 2300
        self.assertEqual(self.rates.daily_crew_cost(self.rates.truck("6-wheeler")), 2300.0)

    def test_fee_either_direction(self):
        forward = self.rates.fee("Davao Main Supply", "Tagum Branch", "10-wheeler")
        backward = self.rates.fee("tagum branch", "DAVAO MAIN SUPPLY", "10-wheeler")
        self.assertEqual(forward, 150.0)
        self.assertEqual(forward, backward)
        self.assertEqual(self.rates.fee("Davao Main Supply", "Tagum Branch", "Trailer"), 250.0)

    def test_fee_unknown_corridor_or_truck(self):
        with self.assertRaises(DataError):
            self.rates.fee("Davao Main Supply", "Zamboanga Branch", "10-wheeler")
        with self.assertRaises(DataError):
            self.rates.fee("Davao Main Supply", "Tagum Branch", "Jeepney")

    def test_rows_keep_file_order(self):
        self.assertEqual([t.truck_type for t in self.rates.truck_rows()],
                         self.rates.truck_names())
        self.assertEqual([c.role for c in self.rates.crew_rows()], ["Driver", "Helper"])
        first = self.rates.fee_rows()[0]
        self.assertEqual((first.from_name, first.to_name), ("Davao Main Supply", "Tagum Branch"))


# --------------------------------------------------------------
# SECTION: with_overrides (what-if edits from the UI)
# --------------------------------------------------------------
# Edited tables come back as a NEW object and are re-validated.
class TestWithOverrides(unittest.TestCase):
    """with_overrides never changes the original and rejects bad rows."""

    def setUp(self):
        self.rates = build_rate_tables(DATA_DIR)

    def test_returns_new_object_and_keeps_original(self):
        crew = [CrewRate("Driver", 1200, 300, False), CrewRate("Helper", 700, 300, False)]
        new_rates = self.rates.with_overrides(crew=crew)
        self.assertIsNot(new_rates, self.rates)
        truck = self.rates.truck("10-wheeler")
        self.assertEqual(new_rates.daily_crew_cost(truck), 3500.0)
        self.assertEqual(self.rates.daily_crew_cost(truck), 3300.0)

    def test_fee_override(self):
        fees = self.rates.fee_rows()
        first = fees[0]
        fees[0] = CorridorFee(first.from_name, first.to_name,
                              [("6-wheeler", 0.0), ("10-wheeler", 9999.0), ("Trailer", 0.0)],
                              "known toll", True)
        new_rates = self.rates.with_overrides(fees=fees)
        self.assertEqual(new_rates.fee(first.from_name, first.to_name, "10-wheeler"), 9999.0)
        self.assertEqual(self.rates.fee(first.from_name, first.to_name, "10-wheeler"), 150.0)

    def test_truck_override_is_validated(self):
        trucks = self.rates.truck_rows()
        trucks[0] = dataclasses.replace(trucks[0], payload_tons=0)
        with self.assertRaises(DataError):
            self.rates.with_overrides(trucks=trucks)
        trucks = self.rates.truck_rows()
        trucks[0] = dataclasses.replace(trucks[0], drivers=1.5)
        with self.assertRaises(DataError):
            self.rates.with_overrides(trucks=trucks)

    def test_whole_float_crew_counts_become_ints(self):
        trucks = self.rates.truck_rows()
        trucks[1] = dataclasses.replace(trucks[1], helpers=3.0)
        new_rates = self.rates.with_overrides(trucks=trucks)
        self.assertEqual(new_rates.truck("10-wheeler").helpers, 3)
        self.assertIsInstance(new_rates.truck("10-wheeler").helpers, int)

    def test_new_truck_needs_fees_on_every_corridor(self):
        trucks = self.rates.truck_rows() + [TruckType("Mini truck", 3, 8, 4, 1, 0, False)]
        with self.assertRaises(DataError) as context:
            self.rates.with_overrides(trucks=trucks)
        self.assertIn("Mini truck", str(context.exception))

    def test_dropping_a_corridor_or_a_crew_role_is_an_error(self):
        with self.assertRaises(DataError) as context:
            self.rates.with_overrides(fees=self.rates.fee_rows()[1:])
        self.assertIn("Davao Main Supply", str(context.exception))
        with self.assertRaises(DataError) as context:
            self.rates.with_overrides(crew=self.rates.crew_rows()[:1])
        self.assertIn("Helper", str(context.exception))

    def test_negative_fee_rejected_zero_fee_allowed(self):
        fees = self.rates.fee_rows()
        first = fees[0]
        fees[0] = CorridorFee(first.from_name, first.to_name,
                              [("6-wheeler", -1.0), ("10-wheeler", 0.0), ("Trailer", 0.0)])
        with self.assertRaises(DataError):
            self.rates.with_overrides(fees=fees)
        fees[0] = CorridorFee(first.from_name, first.to_name,
                              [("6-wheeler", 0.0), ("10-wheeler", 0.0), ("Trailer", 0.0)])
        self.assertEqual(self.rates.with_overrides(fees=fees)
                         .fee(first.from_name, first.to_name, "6-wheeler"), 0.0)


# --------------------------------------------------------------
# SECTION: Course rule - no dict / set in rates.py (D-054)
# --------------------------------------------------------------
# Read rates.py's syntax tree to prove it uses our HashTable only.
class TestNoDictOrSet(unittest.TestCase):
    """rates.py contains no dict/set syntax or calls, and builds from plain lists."""

    def test_rates_py_uses_no_dict_or_set(self):
        with open(os.path.join(PROJECT_ROOT, "src", "rates.py"), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        for node in ast.walk(tree):
            self.assertNotIsInstance(node, (ast.Dict, ast.DictComp, ast.Set, ast.SetComp))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, ("dict", "set", "frozenset", "hash"))

    def test_constructor_from_plain_lists(self):
        rates = RateTables([TruckType("T", 10, 4, 5, 1, 1, False)],
                           [CrewRate("Driver", 1000, 0, False), CrewRate("Helper", 500, 0, False)],
                           [CorridorFee("A", "B", [("T", 50.0)], "", False)])
        self.assertEqual(rates.fee("b", "a", "t"), 50.0)
        self.assertEqual(rates.daily_crew_cost(rates.truck("T")), 1500.0)


if __name__ == "__main__":
    unittest.main()
