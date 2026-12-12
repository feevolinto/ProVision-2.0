# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_cost_model.py
# Description: Unit tests for src/cost_model.py (hand-computed ₱/ton
#              and the trip-based cost breakdown, D-042).
# Group members: Feevol Into
# ==============================================================

import unittest

from src.cost_model import (CostBreakdown, cost_breakdown, cost_per_ton,
                            leg_breakdowns, trips_needed)
from src.data_loader import CostConfig
from src.graph import Graph


def make_config(diesel=70.0, km_per_liter=3.5, payload=15.0,
                driver=12.0, tolls=5.0, maintenance=8.0, name="10-wheeler"):
    return CostConfig(diesel_price_php_per_liter=diesel, truck_km_per_liter=km_per_liter,
                      payload_tons=payload, driver_php_per_km=driver,
                      tolls_fees_php_per_km=tolls, maintenance_php_per_km=maintenance,
                      truck_name=name)


# --------------------------------------------------------------
# SECTION: ₱/ton graph weight (D-004)
# --------------------------------------------------------------
class TestCostPerTon(unittest.TestCase):
    def setUp(self):
        self.config = make_config()

    def test_other_cost_is_sum_of_three_rates(self):
        self.assertEqual(self.config.other_cost_php_per_km, 25.0)

    def test_hand_computed_example(self):
        # 70 / 3.5 = 20 ₱/km fuel; + 25 = 45 ₱/km; × 100 km = 4500; ÷ 15 t = 300.00
        self.assertEqual(cost_per_ton(100, self.config), 300.00)

    def test_rounds_to_two_decimals(self):
        # 60 / 3.5 + 25 = 42.142857...; × 55 ÷ 15 = 154.5238... -> 154.52
        self.assertEqual(cost_per_ton(55, make_config(diesel=60.0)), 154.52)

    def test_split_rates_give_same_weight_as_one_rate(self):
        # Any split that sums to 25 gives the same ₱/ton (D-042).
        self.assertEqual(cost_per_ton(55, make_config(driver=20.0, tolls=2.0, maintenance=3.0)),
                         cost_per_ton(55, make_config()))

    def test_non_positive_inputs_raise(self):
        with self.assertRaises(ValueError):
            cost_per_ton(0, self.config)
        with self.assertRaises(ValueError):
            cost_per_ton(-5, self.config)
        with self.assertRaises(ValueError):
            cost_per_ton(10, make_config(payload=0.0))
        with self.assertRaises(ValueError):
            cost_per_ton(10, make_config(diesel=-1.0))

    def test_each_split_rate_must_be_positive(self):
        # D-025 as refined by D-042: a 0 in any one rate is rejected.
        for bad in (make_config(driver=0.0, tolls=13.0),
                    make_config(tolls=0.0, maintenance=13.0),
                    make_config(maintenance=0.0, driver=20.0)):
            with self.assertRaises(ValueError):
                cost_per_ton(10, bad)

    def test_config_is_frozen_and_hashable(self):
        with self.assertRaises(Exception):
            self.config.diesel_price_php_per_liter = 1.0
        self.assertEqual(hash(make_config()), hash(make_config()))


# --------------------------------------------------------------
# SECTION: Trip-based cost breakdown (D-042)
# --------------------------------------------------------------
class TestCostBreakdown(unittest.TestCase):
    def setUp(self):
        self.config = make_config()

    def test_hand_computed_example(self):
        # 20 t on 15 t trucks -> 2 trips; 2 × 100 km = 200 truck-km.
        # fuel: 200 / 3.5 = 57.142857 L × ₱70 = ₱4,000
        # driver 200 × 12 = 2,400; tolls 200 × 5 = 1,000; maintenance 200 × 8 = 1,600
        # other 5,000; total 9,000; per ton 9,000 / 20 = 450
        result = cost_breakdown(100, 20, self.config)
        self.assertIsInstance(result, CostBreakdown)
        self.assertEqual(result.trips, 2)
        self.assertAlmostEqual(result.fuel_liters, 200 / 3.5)
        self.assertAlmostEqual(result.fuel_cost, 4000.0)
        self.assertAlmostEqual(result.driver_cost, 2400.0)
        self.assertAlmostEqual(result.tolls_fees_cost, 1000.0)
        self.assertAlmostEqual(result.maintenance_cost, 1600.0)
        self.assertAlmostEqual(result.other_cost, 5000.0)
        self.assertAlmostEqual(result.total_cost, 9000.0)
        self.assertAlmostEqual(result.cost_per_ton, 450.0)
        self.assertEqual(result.distance_km, 100)
        self.assertEqual(result.tons, 20)

    def test_full_truck_matches_cost_per_ton(self):
        # Exactly one full truck: breakdown ₱/ton == graph weight.
        result = cost_breakdown(100, 15, self.config)
        self.assertEqual(result.trips, 1)
        self.assertAlmostEqual(result.cost_per_ton, cost_per_ton(100, self.config))

    def test_trips_round_up(self):
        self.assertEqual(cost_breakdown(10, 16, self.config).trips, 2)   # 16 t / 15 t
        self.assertEqual(cost_breakdown(10, 15, self.config).trips, 1)
        self.assertEqual(cost_breakdown(10, 30, self.config).trips, 2)
        self.assertEqual(cost_breakdown(10, 0.5, self.config).trips, 1)
        self.assertEqual(cost_breakdown(10, 31, self.config).trips, 3)

    def test_trips_ignore_float_noise(self):
        # 0.3 / 0.1 = 2.9999999999999996 in floating point -> still 3 trips.
        self.assertEqual(trips_needed(0.3, 0.1), 3)
        self.assertEqual(trips_needed(0.30000000000000004, 0.1), 3)

    def test_zero_distance_gives_zero_costs(self):
        result = cost_breakdown(0, 20, self.config)
        self.assertEqual(result.trips, 2)
        self.assertEqual(result.total_cost, 0)
        self.assertEqual(result.cost_per_ton, 0)

    def test_bad_inputs_raise(self):
        with self.assertRaises(ValueError):
            cost_breakdown(-1, 20, self.config)
        with self.assertRaises(ValueError):
            cost_breakdown(10, 0, self.config)
        with self.assertRaises(ValueError):
            cost_breakdown(10, -3, self.config)
        with self.assertRaises(ValueError):
            cost_breakdown(10, 20, make_config(tolls=0.0))
        with self.assertRaises(ValueError):
            cost_breakdown(10, 20, make_config(payload=0.0))


class TestLegBreakdowns(unittest.TestCase):
    def setUp(self):
        self.config = make_config(diesel=60.0)
        graph = Graph()
        for name in ("A", "B", "C", "D"):
            graph.add_node(name)
        self.edges = [graph.add_edge(0, 1, 1.0, 55.0),
                      graph.add_edge(1, 2, 1.0, 120.5),
                      graph.add_edge(2, 3, 1.0, 73.0)]

    def test_one_breakdown_per_leg_in_order(self):
        legs = leg_breakdowns(self.edges, 16, self.config)
        self.assertEqual([leg.distance_km for leg in legs], [55.0, 120.5, 73.0])
        self.assertTrue(all(leg.trips == 2 for leg in legs))

    def test_leg_totals_sum_to_route_total(self):
        legs = leg_breakdowns(self.edges, 16, self.config)
        whole = cost_breakdown(55.0 + 120.5 + 73.0, 16, self.config)
        for field in ("fuel_liters", "fuel_cost", "driver_cost", "tolls_fees_cost",
                      "maintenance_cost", "other_cost", "total_cost", "cost_per_ton"):
            self.assertAlmostEqual(sum(getattr(leg, field) for leg in legs),
                                   getattr(whole, field), places=6, msg=field)

    def test_empty_path(self):
        self.assertEqual(leg_breakdowns([], 20, self.config), [])


if __name__ == "__main__":
    unittest.main()
