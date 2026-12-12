# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_planner.py
# Description: Unit tests for src/planner.py (RM5): plan_delivery,
#              recommend_truck, TruckOption. Part 1 uses small local
#              fakes (rates, network, trip pricing) so it runs on its
#              own; part 2 runs the same checks on the real modules
#              from dev-core (skipped if they cannot load).
# Group members: Feevol Into
# ==============================================================
"""Unit tests for the delivery planner (src/planner.py).

Part 1 uses local fakes for rates, network and trip pricing, so it only
tests planner logic. Part 2 repeats the key checks on the real modules
and data (skipped if those are not available).
"""

import copy
import math
import unittest
from unittest import mock

from src import cost_model
from src.dijkstra import shortest_path
from src.graph import Graph
from src.planner import (TruckOption, map_onto_graph, option_order, plan_delivery,
                         planning_mst, recommend_truck)


# --------------------------------------------------------------
# SECTION: Local fakes (follow INTERFACES §2, §5, §14)
# --------------------------------------------------------------
class FakeTruck:
    """Truck spec with the fields the weight formula reads."""

    def __init__(self, truck_type, payload_tons, km_per_liter, maintenance_php_per_km,
                 drivers, helpers):
        """Store the truck's spec as plain attributes."""
        self.truck_type = truck_type
        self.payload_tons = payload_tons
        self.km_per_liter = km_per_liter
        self.maintenance_php_per_km = maintenance_php_per_km
        self.drivers = drivers
        self.helpers = helpers
        self.verified = False


class FakeConfig:
    """Cost settings: diesel price, speed, hours per day, planning truck."""

    def __init__(self, planning_truck="10-wheeler"):
        """Fixed test values; only the planning truck can be chosen."""
        self.diesel_price_php_per_liter = 60.0
        self.average_speed_kph = 40.0
        self.driving_hours_per_day = 10.0
        self.planning_truck = planning_truck


class FakeRates:
    """Trucks in a list; fees as (a, b, truck, fee) rows. Lists only, like rates.py."""

    def __init__(self, trucks, fee_rows, default_fee):
        """Store the truck list, fee rows and the fee used when no row matches."""
        self.trucks = trucks
        self.fee_rows = fee_rows
        self.default_fee = default_fee

    def truck(self, name):
        """Return the FakeTruck called `name`; ValueError if unknown."""
        for truck in self.trucks:
            if truck.truck_type == name:
                return truck
        raise ValueError(f"unknown truck {name}")

    def truck_names(self):
        """Return truck names in list (file) order."""
        return [truck.truck_type for truck in self.trucks]

    def daily_crew_cost(self, truck):
        """Wage + allowance per day for the truck's drivers and helpers."""
        return truck.drivers * (1000 + 300) + truck.helpers * (700 + 300)

    def fee(self, a, b, truck_name):
        """Fee for corridor a-b (either direction) and truck, else default_fee."""
        for row_a, row_b, row_truck, value in self.fee_rows:
            same_pair = (row_a == a and row_b == b) or (row_a == b and row_b == a)
            if same_pair and row_truck == truck_name:
                return value
        return self.default_fee


def fake_weight(distance_km, from_name, to_name, truck_name, rates, config):
    """INTERFACES §2 weight formula, copied so part 1 needs no dev-core code."""
    truck = rates.truck(truck_name)
    crew_per_km = rates.daily_crew_cost(truck) / (
        config.average_speed_kph * config.driving_hours_per_day)
    per_km = (config.diesel_price_php_per_liter / truck.km_per_liter
              + truck.maintenance_php_per_km + crew_per_km)
    fee = rates.fee(from_name, to_name, truck_name)
    return round((distance_km * per_km + fee) / truck.payload_tons, 2)


class FakeNetwork:
    """Minimal Network: a graph plus the rates and truck it is weighted for."""

    def __init__(self, graph, rates, truck_name):
        """Store the graph, rate tables and truck name."""
        self.graph = graph
        self.rates = rates
        self.truck_name = truck_name

    def reweighted(self, config, rates=None, truck_name=None):
        """Return a NEW FakeNetwork whose graph copy has fake_weight() weights.

        None keeps self's rates/truck; self is never modified.
        """
        rates = self.rates if rates is None else rates
        truck_name = self.truck_name if truck_name is None else truck_name
        new_graph = self.graph.copy()
        for edge in new_graph.edge_list():
            new_graph.set_weight(edge, fake_weight(
                edge.distance_km, new_graph.name_of(edge.u), new_graph.name_of(edge.v),
                truck_name, rates, config))
        return FakeNetwork(new_graph, rates, truck_name)


class FakeBreakdown:
    """Stand-in for cost_model.CostBreakdown (fields the planner and tests read)."""

    def __init__(self, truck_type, tons, trips, route_km, total_cost):
        """Store the values; cost_per_ton is derived from total and tons."""
        self.truck_type = truck_type
        self.tons = tons
        self.trips = trips
        self.route_km = route_km
        self.total_cost = total_cost
        self.cost_per_ton = total_cost / tons


def fake_trip_breakdown(path_edges, network, tons, truck_name, rates, config):
    """Simplified §2 pricing: trips = ceil(tons ÷ payload); cost per trip = the
    route's ₱/ton weight × payload (= the truck's whole cost for that route)."""
    if tons <= 0:
        raise ValueError("tons must be positive")
    truck = rates.truck(truck_name)
    trips = math.ceil(tons / truck.payload_tons)
    route_km = 0.0
    per_trip = 0.0
    for edge in path_edges:
        route_km += edge.distance_km
        per_trip += edge.weight * truck.payload_tons
    return FakeBreakdown(truck_name, tons, trips, route_km, per_trip * trips)


# Worked example. Shortest km A -> D is A-B-D (200 km);
# the other way A-C-D is 240 km.
#   0 A, 1 B, 2 C, 3 D
NAMES = ["A", "B", "C", "D"]
EDGES = [(0, 1, 100.0), (1, 3, 100.0), (0, 2, 120.0), (2, 3, 120.0), (1, 2, 30.0)]
TRUCKS = [
    FakeTruck("6-wheeler", 8, 5.0, 6.0, 1, 1),
    FakeTruck("10-wheeler", 15, 3.5, 9.0, 1, 2),
    FakeTruck("Trailer", 25, 2.5, 14.0, 1, 2),
]


def fake_network(fee_rows=None, default_fee=0.0):
    """Build the 4-node worked example, weighted for the planning truck.

    Returns: (network, rates, config).
    """
    graph = Graph()
    for name in NAMES:
        graph.add_node(name)
    for u, v, km in EDGES:
        graph.add_edge(u, v, 1.0, km)          # placeholder weight; reweighted() sets it
    rates = FakeRates(TRUCKS, fee_rows or [], default_fee)
    config = FakeConfig()
    return FakeNetwork(graph, rates, config.planning_truck).reweighted(config), rates, config


def edge_ids(path):
    """Return the edge_id of every edge on a PathResult, in travel order."""
    return [edge.edge_id for edge in path.edges]


# --------------------------------------------------------------
# SECTION: Part 1 — planner logic on fakes
# --------------------------------------------------------------
@mock.patch.object(cost_model, "trip_breakdown", fake_trip_breakdown, create=True)
class TestPlannerOnFakes(unittest.TestCase):
    """Planner logic with fake rates/network; trip_breakdown is patched."""

    def test_fees_zero_route_is_shortest_km(self):
        network, rates, config = fake_network()
        option = plan_delivery(network, config, rates, 0, None, 3, 10, "10-wheeler")
        self.assertIsInstance(option, TruckOption)
        self.assertEqual(option.comparison.cheapest.node_indices, [0, 1, 3])
        self.assertAlmostEqual(option.comparison.cheapest.total_distance_km, 200.0)

    def test_high_fee_corridor_is_avoided(self):
        # B-D (edge_id 1) gets a huge fee for every truck.
        rows = [("B", "D", name, 1_000_000.0) for name in rates_names()]
        network, rates, config = fake_network(rows)
        option = plan_delivery(network, config, rates, 0, None, 3, 10, "6-wheeler")
        self.assertNotIn(1, edge_ids(option.comparison.cheapest))
        self.assertEqual(option.comparison.cheapest.node_indices, [0, 2, 3])

    def test_sixteen_tons_on_eight_ton_truck_is_two_trips(self):
        network, rates, config = fake_network()
        option = plan_delivery(network, config, rates, 0, None, 3, 16, "6-wheeler")
        self.assertEqual(option.breakdown.trips, 2)
        self.assertEqual(option.truck_type, "6-wheeler")

    def test_recommend_returns_every_truck_sorted(self):
        network, rates, config = fake_network(default_fee=150.0)
        options = recommend_truck(network, config, rates, 0, None, 3, 16)
        self.assertEqual(sorted(o.truck_type for o in options), sorted(rates_names()))
        for before, after in zip(options, options[1:]):
            self.assertLessEqual(option_order(before), option_order(after))

    def test_tie_breaks_on_fewer_trips(self):
        cheap_many = TruckOption("X", None, FakeBreakdown("X", 16, 3, 1, 500.0))
        cheap_few = TruckOption("Y", None, FakeBreakdown("Y", 16, 1, 1, 500.0))
        dear = TruckOption("Z", None, FakeBreakdown("Z", 16, 1, 1, 400.0))
        ordered = sorted([cheap_many, cheap_few, dear], key=option_order)
        self.assertEqual([o.truck_type for o in ordered], ["Z", "Y", "X"])

    def test_contracted_route_priced_with_chosen_truck(self):
        network, rates, config = fake_network(default_fee=150.0)
        option = plan_delivery(network, config, rates, 0, None, 3, 10, "Trailer")
        truck_graph = network.reweighted(config, rates, "Trailer").graph
        mst_ids = [e.edge_id for e in planning_mst(network, config, rates).edges]
        for edge in option.comparison.contracted_only.edges:
            self.assertIn(edge.edge_id, mst_ids)               # planning-truck corridors
            self.assertEqual(edge.weight, truck_graph.edge_list()[edge.edge_id].weight)
        self.assertGreaterEqual(option.comparison.extra_cost, 0)

    def test_map_onto_graph_uses_truck_weights(self):
        network, rates, config = fake_network()
        mst = planning_mst(network, config, rates)
        truck_graph = network.reweighted(config, rates, "6-wheeler").graph
        mapped = map_onto_graph(mst, truck_graph)
        self.assertEqual([e.edge_id for e in mapped.edges], [e.edge_id for e in mst.edges])
        for edge in mapped.edges:
            self.assertIs(edge, truck_graph.edge_list()[edge.edge_id])

    def test_via_depot(self):
        network, rates, config = fake_network()
        option = plan_delivery(network, config, rates, 0, 2, 3, 10, "10-wheeler")
        # Depot C forces A-C-D (240 km) instead of the shorter A-B-D.
        self.assertEqual(option.comparison.cheapest.node_indices, [0, 2, 3])
        self.assertAlmostEqual(option.comparison.cheapest.total_distance_km, 240.0)

    def test_base_network_unchanged(self):
        network, rates, config = fake_network(default_fee=150.0)
        before = [e.weight for e in network.graph.edge_list()]
        recommend_truck(network, config, rates, 0, None, 3, 30)
        self.assertEqual([e.weight for e in network.graph.edge_list()], before)

    def test_rates_none_uses_network_rates(self):
        network, rates, config = fake_network()
        option = plan_delivery(network, config, None, 0, None, 3, 10, "6-wheeler")
        self.assertEqual(option.comparison.cheapest.node_indices, [0, 1, 3])

    def test_non_positive_tons_rejected(self):
        network, rates, config = fake_network()
        with self.assertRaises(ValueError):
            plan_delivery(network, config, rates, 0, None, 3, 0, "6-wheeler")
        with self.assertRaises(ValueError):
            recommend_truck(network, config, rates, 0, None, 3, -1)


def rates_names():
    """Names of the fake trucks, in list order."""
    return [truck.truck_type for truck in TRUCKS]


# --------------------------------------------------------------
# SECTION: Part 2 — same checks on the real modules (dev-core RM1–RM4)
# --------------------------------------------------------------
def _real_modules_ready():
    """True if the real rates, cost_model and network modules load the data."""
    try:
        from src import rates as _rates  # noqa: F401
        from src.network import build_network
        network = build_network("data")
    except Exception:
        return False
    return hasattr(cost_model, "trip_breakdown") and hasattr(network, "rates")


REAL_READY = _real_modules_ready()


def _all_fees(rates):
    """Return every fee row stored in the real rate tables."""
    return [rates.fees.get(key) for key in rates.fees.keys()]


def _with_fees(rates, change):
    """New RateTables whose fee rows are copies changed by change(row)."""
    rows = []
    for row in _all_fees(rates):
        new_row = copy.copy(row)
        new_row.fees = [(truck, change(row, truck, fee)) for truck, fee in row.fees]
        rows.append(new_row)
    return rates.with_overrides(fees=rows)


def _km_graph(graph):
    """Copy whose weights are plain km, for the shortest-km reference route."""
    km_graph = graph.copy()
    for edge in km_graph.edge_list():
        km_graph.set_weight(edge, edge.distance_km)
    return km_graph


@unittest.skipUnless(REAL_READY, "dev-core rates/cost_model/network (RM1–RM4) not landed yet")
class TestPlannerOnRealModules(unittest.TestCase):
    """The part 1 checks repeated on the real network, rates and data."""

    def setUp(self):
        from src.network import build_network
        self.network = build_network("data")
        self.rates = self.network.rates
        self.config = self.network.config
        self.source = 0
        self.target = self.network.graph.node_count() - 1

    def test_fees_zero_route_is_shortest_km(self):
        rates = _with_fees(self.rates, lambda row, truck, fee: 0.0)
        reference = shortest_path(_km_graph(self.network.graph), self.source, self.target)
        for truck in rates.truck_names():
            option = plan_delivery(self.network, self.config, rates, self.source, None,
                                   self.target, 10, truck)
            self.assertAlmostEqual(option.comparison.cheapest.total_distance_km,
                                   reference.total_distance_km, places=2)

    def test_high_fee_corridor_is_avoided(self):
        graph = self.network.graph
        route = shortest_path(_km_graph(graph), self.source, self.target)
        # Pick a corridor on the route that is not a bridge (a detour exists).
        blocked = None
        for edge in route.edges:
            others = [e for e in graph.edge_list() if e.edge_id != edge.edge_id]
            if graph.subgraph_from_edges(others).is_connected():
                blocked = edge
                break
        self.assertIsNotNone(blocked)
        a, b = graph.name_of(blocked.u), graph.name_of(blocked.v)

        def raise_fee(row, truck, fee):
            """Huge fee on the blocked corridor; other fees unchanged."""
            on_corridor = ((row.from_name == a and row.to_name == b)
                           or (row.from_name == b and row.to_name == a))
            return 10_000_000.0 if on_corridor else fee

        rates = _with_fees(self.rates, raise_fee)
        option = plan_delivery(self.network, self.config, rates, self.source, None,
                               self.target, 10, self.config.planning_truck)
        self.assertNotIn(blocked.edge_id, edge_ids(option.comparison.cheapest))

    def test_recommend_returns_every_truck_sorted(self):
        options = recommend_truck(self.network, self.config, self.rates, self.source,
                                  None, self.target, 16)
        self.assertEqual(sorted(o.truck_type for o in options),
                         sorted(self.rates.truck_names()))
        for before, after in zip(options, options[1:]):
            self.assertLessEqual(option_order(before), option_order(after))

    def test_sixteen_tons_trips(self):
        for truck in self.rates.truck_names():
            option = plan_delivery(self.network, self.config, self.rates, self.source,
                                   None, self.target, 16, truck)
            payload = self.rates.truck(truck).payload_tons
            self.assertEqual(option.breakdown.trips, math.ceil(16 / payload))
            if payload == 8:
                self.assertEqual(option.breakdown.trips, 2)

    def test_contracted_route_priced_with_chosen_truck(self):
        truck = self.rates.truck_names()[0]
        option = plan_delivery(self.network, self.config, self.rates, self.source, None,
                               self.target, 10, truck)
        truck_graph = self.network.reweighted(self.config, self.rates, truck).graph
        for edge in option.comparison.contracted_only.edges:
            self.assertEqual(edge.weight, truck_graph.edge_list()[edge.edge_id].weight)
        self.assertGreaterEqual(option.comparison.extra_cost, 0)

    def test_base_network_unchanged(self):
        before = [e.weight for e in self.network.graph.edge_list()]
        recommend_truck(self.network, self.config, self.rates, self.source, None,
                        self.target, 30)
        self.assertEqual([e.weight for e in self.network.graph.edge_list()], before)


if __name__ == "__main__":
    unittest.main()
