# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_routing.py
# Description: Unit tests for src/routing.py (A6, SP3), run on FakeGraph and the real Graph (A7).
# Group members: Feevol Into
# ==============================================================
"""Unit tests for the route services (src/routing.py).

Part 1 runs on the demo graph (FakeGraph, then real Graph): cheapest
vs contracted-only, cheapest supplier, order total, via-depot routing.
Part 2 runs on the real data/ files.
"""

import os
import unittest

from src.kruskal import kruskal_mst
from src.network import build_network
from src.dijkstra import shortest_path
from src.routing import (cheapest_supplier, compare_routes, compare_routes_via,
                         order_total, route_via)
from src.graph import Graph
from tests.fake_graph import FakeGraph, build_graph, demo_graph, full_edge_id


# --------------------------------------------------------------
# SECTION: Helper
# --------------------------------------------------------------
class _Corridors:
    """Stand-in for MSTResult when the test graph is disconnected."""

    def __init__(self, edges):
        """Hold the corridor list, the only MSTResult field routing reads."""
        self.edges = edges


# --------------------------------------------------------------
# SECTION: Route services on the demo graph
# --------------------------------------------------------------
# graph_class is swapped in the subclass to rerun every test.
class TestRouting(unittest.TestCase):
    """compare_routes, cheapest_supplier, order_total and via-depot routes."""

    graph_class = FakeGraph

    def setUp(self):
        self.graph = demo_graph(self.graph_class)
        self.mst = kruskal_mst(self.graph)

    def test_compare_routes_differs(self):
        result = compare_routes(self.graph, self.mst, 0, 3)     # S -> P
        self.assertEqual(result.cheapest.node_indices, [0, 1, 3])
        self.assertEqual(result.contracted_only.node_indices, [0, 1, 2, 3])
        self.assertEqual(result.cheapest.total_cost, 360.0)
        self.assertEqual(result.contracted_only.total_cost, 370.0)
        self.assertEqual(result.extra_cost, 10.0)
        self.assertEqual(result.extra_percent, 2.78)

    def test_contracted_never_cheaper(self):
        count = self.graph.node_count()
        for s in range(count):
            for t in range(count):
                result = compare_routes(self.graph, self.mst, s, t)
                self.assertGreaterEqual(result.contracted_only.total_cost,
                                        result.cheapest.total_cost)
                self.assertGreaterEqual(result.extra_cost, 0)

    def test_same_node(self):
        result = compare_routes(self.graph, self.mst, 1, 1)
        self.assertEqual(result.extra_cost, 0.0)
        self.assertEqual(result.extra_percent, 0.0)

    def test_cheapest_supplier_order_and_direction(self):
        ranking = cheapest_supplier(self.graph, 3, [0, 4])     # to Site P
        self.assertEqual([s for s, _ in ranking], [4, 0])
        self.assertEqual(ranking[0][1].total_cost, 250.0)
        self.assertEqual(ranking[1][1].total_cost, 360.0)
        # Paths read supplier -> destination.
        self.assertEqual(ranking[1][1].node_indices, [0, 1, 3])
        self.assertEqual(ranking[0][1].node_indices, [4, 3])

    def test_cheapest_supplier_skips_unreachable(self):
        graph = build_graph(["a", "b", "c"], [(0, 1, 5, 1)], self.graph_class)
        ranking = cheapest_supplier(graph, 0, [1, 2])
        self.assertEqual([s for s, _ in ranking], [1])

    def test_order_total(self):
        path = compare_routes(self.graph, self.mst, 0, 3).cheapest
        self.assertEqual(order_total(path, 10), 3600.0)
        self.assertEqual(order_total(path, 1), 360.0)
        with self.assertRaises(ValueError):
            order_total(path, 0)

    def test_edge_ids_survive_subgraph(self):
        count = self.graph.node_count()
        for s in range(count):
            for t in range(count):
                result = compare_routes(self.graph, self.mst, s, t)
                for path in (result.cheapest, result.contracted_only):
                    for edge in path.edges:
                        self.assertEqual(edge.edge_id,
                                         full_edge_id(self.graph, edge.u, edge.v))
        # cheapest_supplier reverses paths; ids must still match.
        for _, path in cheapest_supplier(self.graph, 3, [0, 4]):
            for edge in path.edges:
                self.assertEqual(edge.edge_id, full_edge_id(self.graph, edge.u, edge.v))

    # ---------------- via depot (D-041, SP3) ----------------
    def test_route_via_concatenates_halves(self):
        path = route_via(self.graph, 0, 2, 3)            # S via B to P
        self.assertEqual(path.node_indices, [0, 1, 2, 3])  # B not repeated
        self.assertEqual(path.total_cost, 370.0)           # 250 + 120
        self.assertEqual(path.total_distance_km, 148.0)    # 100 + 48

    def test_route_via_totals_are_sum_of_halves(self):
        count = self.graph.node_count()
        for s in range(count):
            for v in range(count):
                for t in range(count):
                    path = route_via(self.graph, s, v, t)
                    first = shortest_path(self.graph, s, v)
                    second = shortest_path(self.graph, v, t)
                    if v in (s, t):
                        direct = shortest_path(self.graph, s, t)
                        self.assertEqual(path.node_indices, direct.node_indices)
                        self.assertEqual(path.total_cost, direct.total_cost)
                        continue
                    self.assertAlmostEqual(path.total_cost,
                                           first.total_cost + second.total_cost)
                    self.assertAlmostEqual(path.total_distance_km,
                                           first.total_distance_km
                                           + second.total_distance_km)
                    self.assertEqual(len(path.edges), len(path.node_indices) - 1)
                    self.assertEqual(path.node_indices[0], s)
                    self.assertEqual(path.node_indices[-1], t)
                    self.assertIn(v, path.node_indices)
                    self.assertAlmostEqual(path.total_cost,
                                           sum(e.weight for e in path.edges))

    def test_route_via_may_revisit(self):
        path = route_via(self.graph, 0, 4, 3)            # S via T back to P
        self.assertEqual(path.node_indices, [0, 1, 3, 4, 3])
        self.assertEqual(path.total_cost, 860.0)         # 610 + 250

    def test_route_via_equal_to_endpoint(self):
        direct = shortest_path(self.graph, 0, 3)
        for via in (0, 3):
            path = route_via(self.graph, 0, via, 3)
            self.assertEqual(path.node_indices, direct.node_indices)
            self.assertEqual(path.total_cost, direct.total_cost)
        result = compare_routes_via(self.graph, self.mst, 0, 0, 3)
        self.assertEqual(result.extra_cost, 10.0)

    def test_route_via_unreachable(self):
        graph = build_graph(["a", "b", "c"], [(0, 1, 5, 1)], self.graph_class)
        self.assertIsNone(route_via(graph, 0, 2, 1))
        self.assertIsNone(route_via(graph, 2, 0, 1))
        # The graph is disconnected, so Kruskal has no tree; use its edges as "corridors".
        corridors = _Corridors(graph.edge_list())
        with self.assertRaises(ValueError):
            compare_routes_via(graph, corridors, 0, 2, 1)

    def test_compare_routes_via_none_equals_compare_routes(self):
        count = self.graph.node_count()
        for s in range(count):
            for t in range(count):
                a = compare_routes(self.graph, self.mst, s, t)
                b = compare_routes_via(self.graph, self.mst, s, None, t)
                self.assertEqual(a.cheapest.node_indices, b.cheapest.node_indices)
                self.assertEqual(a.contracted_only.node_indices,
                                 b.contracted_only.node_indices)
                self.assertEqual(a.extra_cost, b.extra_cost)
                self.assertEqual(a.extra_percent, b.extra_percent)

    def test_compare_routes_via_depot(self):
        result = compare_routes_via(self.graph, self.mst, 0, 4, 3)
        self.assertEqual(result.cheapest.total_cost, 860.0)
        self.assertEqual(result.contracted_only.node_indices, [0, 1, 2, 3, 4, 3])
        self.assertEqual(result.contracted_only.total_cost, 870.0)
        self.assertEqual(result.extra_cost, 10.0)
        self.assertEqual(result.extra_percent, 1.16)
        for path in (result.cheapest, result.contracted_only):
            for edge in path.edges:
                self.assertEqual(edge.edge_id, full_edge_id(self.graph, edge.u, edge.v))

    def test_via_does_not_modify_graph(self):
        before = [(e.u, e.v, e.weight) for e in self.graph.edge_list()]
        compare_routes_via(self.graph, self.mst, 0, 4, 3)
        self.assertEqual([(e.u, e.v, e.weight) for e in self.graph.edge_list()], before)


class TestRoutingRealGraph(TestRouting):
    """Same tests, run on the real src.graph.Graph (A7)."""
    graph_class = Graph


# --------------------------------------------------------------
# SECTION: Real data set
# --------------------------------------------------------------
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


class TestRealNetwork(unittest.TestCase):
    """Kruskal and compare_routes on the real data/ files (A7)."""

    def setUp(self):
        self.network = build_network(DATA_DIR)
        self.graph = self.network.graph
        self.mst = kruskal_mst(self.graph)

    def test_mst_spans_every_node(self):
        self.assertEqual(self.graph.node_count(), 15)
        self.assertEqual(len(self.mst.edges), 14)
        self.assertEqual(self.mst.total_cost, sum(e.weight for e in self.mst.edges))

    def test_contracted_never_cheaper_for_every_supplier(self):
        suppliers = self.network.indices_of_type("Supplier")
        self.assertTrue(suppliers)
        for s in suppliers:
            for t in range(self.graph.node_count()):
                if t == s:
                    continue
                result = compare_routes(self.graph, self.mst, s, t)
                self.assertIsNotNone(result.cheapest)
                self.assertIsNotNone(result.contracted_only)
                self.assertGreaterEqual(result.contracted_only.total_cost + 1e-9,
                                        result.cheapest.total_cost)
                self.assertGreaterEqual(result.extra_cost, 0)
                # Contracted path may only use MST corridors.
                for edge in result.contracted_only.edges:
                    self.assertTrue(any(edge.u == m.u and edge.v == m.v
                                        for m in self.mst.edges))

    def test_contracted_edge_ids_are_mst_edge_ids(self):
        mst_ids = [e.edge_id for e in self.mst.edges]
        for edge in self.mst.edges:
            self.assertEqual(edge.edge_id, full_edge_id(self.graph, edge.u, edge.v))
        count = self.graph.node_count()
        for s in range(count):
            for t in range(count):
                result = compare_routes(self.graph, self.mst, s, t)
                for edge in result.contracted_only.edges:
                    self.assertIn(edge.edge_id, mst_ids)
                    self.assertEqual(edge.edge_id,
                                     full_edge_id(self.graph, edge.u, edge.v))
                for edge in result.cheapest.edges:
                    self.assertEqual(edge.edge_id,
                                     full_edge_id(self.graph, edge.u, edge.v))

    def test_graph_not_modified(self):
        before = [(e.u, e.v, e.weight) for e in self.graph.edge_list()]
        kruskal_mst(self.graph)
        compare_routes(self.graph, self.mst, 0, self.graph.node_count() - 1)
        self.assertEqual([(e.u, e.v, e.weight) for e in self.graph.edge_list()], before)

    def test_real_via_depot_example(self):
        source = self.network.find("Cagayan de Oro Supply Hub").index
        via = self.network.find("Valencia Depot").index
        target = self.network.find("Koronadal Branch").index
        result = compare_routes_via(self.graph, self.mst, source, via, target)
        first = shortest_path(self.graph, source, via)
        second = shortest_path(self.graph, via, target)
        self.assertAlmostEqual(result.cheapest.total_cost,
                               first.total_cost + second.total_cost)
        self.assertEqual(result.cheapest.node_indices[0], source)
        self.assertEqual(result.cheapest.node_indices[-1], target)
        self.assertIn(via, result.cheapest.node_indices)
        self.assertIn(via, result.contracted_only.node_indices)
        self.assertGreaterEqual(result.extra_cost, 0)
        mst_ids = [e.edge_id for e in self.mst.edges]
        for edge in result.contracted_only.edges:
            self.assertIn(edge.edge_id, mst_ids)


if __name__ == "__main__":
    unittest.main()
