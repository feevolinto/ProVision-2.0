# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_cost_model.py
# Description: Hand-computed checks for src/cost_model.py (D-050..D-052):
#              crew ₱/km, the per-truck corridor weight, the trip
#              breakdown and the per-leg breakdowns that add up to it.
# Group members: Feevol Into
# ==============================================================
"""Tests for the delivery cost formulas in src/cost_model.py.

Every expected number is worked out by hand in the test (e.g. crew ₱/km
for a 10-wheeler = 3300 / 400 = 8.25), on a small A-B-C network, and one
test checks the per-leg costs add up to the route cost on the real data.
"""

import os
import unittest

from src.cost_model import (CostBreakdown, crew_cost_per_km, edge_cost_per_ton,
                            leg_breakdowns, trip_breakdown, trip_days_for, trips_needed)
from src.data_loader import CorridorFee, CostConfig, CrewRate, DataError, TruckType
from src.graph import Graph
from src.network import build_network
from src.rates import RateTables

# --------------------------------------------------------------
# SECTION: Shared settings
# --------------------------------------------------------------
# Real data folder, the placeholder cost config, and the CostBreakdown
# fields that must add up across legs.
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
CONFIG = CostConfig(diesel_price_php_per_liter=60.0, average_speed_kph=40.0,
                    driving_hours_per_day=10.0, planning_truck="10-wheeler")
SUMMED_FIELDS = ["route_km", "fuel_liters", "fuel_cost", "driver_cost", "helper_cost",
                 "meal_cost", "crew_cost", "maintenance_cost", "tolls_fees_cost",
                 "total_cost", "cost_per_ton"]


# --------------------------------------------------------------
# SECTION: Small hand-made fixture
# --------------------------------------------------------------
# A -- 100 km -- B -- 350 km -- C, the rate tables from the data files
# (placeholders) except the B-C fee for the 10-wheeler is 200.
def make_rates():
    """Return RateTables with two trucks, Driver/Helper pay and fees for the
    A-B and B-C corridors of SmallNetwork."""
    trucks = [TruckType("6-wheeler", 8.0, 5.0, 6.0, 1, 1, False),
              TruckType("10-wheeler", 15.0, 3.5, 9.0, 1, 2, False)]
    crew = [CrewRate("Driver", 1000.0, 300.0, False), CrewRate("Helper", 700.0, 300.0, False)]
    fees = [CorridorFee("A", "B", [("6-wheeler", 100.0), ("10-wheeler", 150.0)], "", False),
            CorridorFee("B", "C", [("6-wheeler", 100.0), ("10-wheeler", 200.0)], "", False)]
    return RateTables(trucks, crew, fees)


class SmallNetwork:
    """Only .graph is used by trip_breakdown / leg_breakdowns."""

    def __init__(self):
        """Build A-B (100 km) and B-C (350 km); keep both edges as .ab / .bc."""
        self.graph = Graph()
        for name in ("A", "B", "C"):
            self.graph.add_node(name)
        self.ab = self.graph.add_edge(0, 1, 1.0, 100.0)
        self.bc = self.graph.add_edge(1, 2, 1.0, 350.0)


# --------------------------------------------------------------
# SECTION: Crew ₱/km and the corridor weight
# --------------------------------------------------------------
# The ₱/ton graph weight that Kruskal and Dijkstra use.
class TestCorridorWeight(unittest.TestCase):
    """crew_cost_per_km and edge_cost_per_ton against hand calculations."""

    def setUp(self):
        self.rates = make_rates()

    def test_crew_cost_per_km_10_wheeler(self):
        # daily crew 3300 ÷ (40 km/h × 10 h) = 3300 ÷ 400 = 8.25
        truck = self.rates.truck("10-wheeler")
        self.assertAlmostEqual(crew_cost_per_km(truck, self.rates, CONFIG), 8.25)

    def test_edge_cost_per_ton_by_hand(self):
        # per km = 60 ÷ 3.5 + 9 + 8.25 = 34.392857...
        # (100 × 34.392857 + 150) ÷ 15 = 3589.2857 ÷ 15 = 239.2857 -> 239.29
        self.assertEqual(edge_cost_per_ton(100.0, "A", "B", "10-wheeler", self.rates, CONFIG),
                         239.29)
        # 6-wheeler: per km = 12 + 6 + 2300/400 = 23.75; (100 × 23.75 + 100) ÷ 8 = 309.375
        self.assertEqual(edge_cost_per_ton(100.0, "B", "A", "6-wheeler", self.rates, CONFIG),
                         309.38)

    def test_fee_changes_the_weight(self):
        cheap = edge_cost_per_ton(100.0, "A", "B", "10-wheeler", self.rates, CONFIG)
        dear = edge_cost_per_ton(100.0, "B", "C", "10-wheeler", self.rates, CONFIG)
        self.assertAlmostEqual(dear - cheap, 50.0 / 15.0, places=1)

    def test_zero_fee_is_allowed(self):
        rates = self.rates.with_overrides(fees=[
            CorridorFee("A", "B", [("6-wheeler", 0.0), ("10-wheeler", 0.0)]),
            CorridorFee("B", "C", [("6-wheeler", 0.0), ("10-wheeler", 0.0)])])
        self.assertEqual(edge_cost_per_ton(100.0, "A", "B", "10-wheeler", rates, CONFIG),
                         round(3439.2857142857 / 15, 2))

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            edge_cost_per_ton(0, "A", "B", "10-wheeler", self.rates, CONFIG)
        with self.assertRaises(ValueError):
            edge_cost_per_ton(10, "A", "B", "10-wheeler", self.rates,
                              CostConfig(0.0, 40.0, 10.0, "10-wheeler"))
        with self.assertRaises(ValueError):
            edge_cost_per_ton(10, "A", "B", "10-wheeler", self.rates,
                              CostConfig(60.0, 40.0, 0.0, "10-wheeler"))
        with self.assertRaises(DataError):
            edge_cost_per_ton(10, "A", "B", "Jeepney", self.rates, CONFIG)
        with self.assertRaises(DataError):
            edge_cost_per_ton(10, "A", "C", "10-wheeler", self.rates, CONFIG)


# --------------------------------------------------------------
# SECTION: Trips and days
# --------------------------------------------------------------
# Whole trucks and whole days, including exact-fit float edge cases.
class TestTripsAndDays(unittest.TestCase):
    """trips_needed and trip_days_for round up correctly."""

    def test_trips(self):
        self.assertEqual(trips_needed(16, 8), 2)
        self.assertEqual(trips_needed(15, 15), 1)
        self.assertEqual(trips_needed(15.01, 15), 2)
        self.assertEqual(trips_needed(0.3, 0.1), 3)   # float noise must not add a trip

    def test_trip_days(self):
        self.assertEqual(trip_days_for(0, CONFIG), 0)
        self.assertEqual(trip_days_for(1, CONFIG), 1)
        self.assertEqual(trip_days_for(400, CONFIG), 1)
        self.assertEqual(trip_days_for(401, CONFIG), 2)
        self.assertEqual(trip_days_for(450, CONFIG), 2)


# --------------------------------------------------------------
# SECTION: Trip breakdown and legs
# --------------------------------------------------------------
# The peso breakdown of an order, and the per-leg split that sums to it.
class TestTripBreakdown(unittest.TestCase):
    """trip_breakdown and leg_breakdowns on SmallNetwork and real data."""

    def setUp(self):
        self.rates = make_rates()
        self.network = SmallNetwork()
        self.path = [self.network.ab, self.network.bc]

    def test_hand_computed_20_tons_10_wheeler(self):
        b = trip_breakdown(self.path, self.network, 20.0, "10-wheeler", self.rates, CONFIG)
        self.assertIsInstance(b, CostBreakdown)
        self.assertEqual(b.truck_type, "10-wheeler")
        self.assertEqual(b.trips, 2)                       # ceil(20 ÷ 15)
        self.assertEqual(b.route_km, 450.0)
        self.assertEqual(b.trip_days, 2)                   # ceil(450 ÷ 400)
        self.assertAlmostEqual(b.fuel_liters, 2 * 450 / 3.5)            # 257.14
        self.assertAlmostEqual(b.fuel_cost, 2 * 450 / 3.5 * 60)          # 15428.57
        self.assertAlmostEqual(b.maintenance_cost, 2 * 450 * 9)          # 8100
        self.assertAlmostEqual(b.driver_cost, 2 * 2 * 1 * 1000)          # 4000
        self.assertAlmostEqual(b.helper_cost, 2 * 2 * 2 * 700)           # 5600
        self.assertAlmostEqual(b.meal_cost, 2 * 2 * (300 + 2 * 300))     # 3600
        self.assertAlmostEqual(b.crew_cost, 13200)
        self.assertAlmostEqual(b.tolls_fees_cost, 2 * (150 + 200))       # 700
        self.assertAlmostEqual(b.total_cost, 15428.571428571 + 13200 + 8100 + 700, places=5)
        self.assertAlmostEqual(b.cost_per_ton, b.total_cost / 20)

    def test_16_tons_on_8_ton_truck_is_two_trips(self):
        b = trip_breakdown(self.path, self.network, 16.0, "6-wheeler", self.rates, CONFIG)
        self.assertEqual(b.trips, 2)
        self.assertAlmostEqual(b.tolls_fees_cost, 2 * (100 + 100))

    def test_empty_route_costs_nothing(self):
        b = trip_breakdown([], self.network, 5.0, "10-wheeler", self.rates, CONFIG)
        self.assertEqual((b.route_km, b.trip_days, b.total_cost), (0, 0, 0))

    def test_tons_must_be_positive(self):
        for tons in (0, -1):
            with self.assertRaises(ValueError):
                trip_breakdown(self.path, self.network, tons, "10-wheeler", self.rates, CONFIG)
            with self.assertRaises(ValueError):
                leg_breakdowns(self.path, self.network, tons, "10-wheeler", self.rates, CONFIG)

    def test_legs_add_up_to_the_trip(self):
        for truck, tons in (("10-wheeler", 20.0), ("6-wheeler", 7.0), ("10-wheeler", 45.0)):
            total = trip_breakdown(self.path, self.network, tons, truck, self.rates, CONFIG)
            legs = leg_breakdowns(self.path, self.network, tons, truck, self.rates, CONFIG)
            self.assertEqual(len(legs), 2)
            for leg in legs:
                self.assertEqual((leg.trips, leg.trip_days, leg.tons, leg.truck_type),
                                 (total.trips, total.trip_days, total.tons, total.truck_type))
            for name in SUMMED_FIELDS:
                self.assertAlmostEqual(sum(getattr(leg, name) for leg in legs),
                                       getattr(total, name), places=6, msg=name)

    def test_crew_is_split_by_km_share(self):
        legs = leg_breakdowns(self.path, self.network, 20.0, "10-wheeler", self.rates, CONFIG)
        self.assertAlmostEqual(legs[0].crew_cost, 13200 * 100 / 450)
        self.assertAlmostEqual(legs[1].crew_cost, 13200 * 350 / 450)
        self.assertAlmostEqual(legs[1].tolls_fees_cost, 2 * 200)

    def test_real_network_legs_add_up(self):
        network = build_network(DATA_DIR)
        path = network.graph.edge_list()[:4]   # any edges work for the sum check
        for truck in network.rates.truck_names():
            total = trip_breakdown(path, network, 33.0, truck, network.rates, network.config)
            legs = leg_breakdowns(path, network, 33.0, truck, network.rates, network.config)
            for name in SUMMED_FIELDS:
                self.assertAlmostEqual(sum(getattr(leg, name) for leg in legs),
                                       getattr(total, name), places=6, msg=name)


if __name__ == "__main__":
    unittest.main()
