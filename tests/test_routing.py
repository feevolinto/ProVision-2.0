# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_routing.py
# Description: Unit tests for src/routing.py (A6), run on FakeGraph and the real Graph (A7).
# Group members: Feevol Into
# ==============================================================

import os
import unittest

from src.kruskal import kruskal_mst
from src.network import build_network
from src.routing import cheapest_supplier, compare_routes, order_total
from src.graph import Graph
from tests.fake_graph import FakeGraph, build_graph, demo_graph


class TestRouting(unittest.TestCase):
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


class TestRoutingRealGraph(TestRouting):
    """Same tests, run on the real src.graph.Graph (A7)."""
    graph_class = Graph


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

    def test_graph_not_modified(self):
        before = [(e.u, e.v, e.weight) for e in self.graph.edge_list()]
        kruskal_mst(self.graph)
        compare_routes(self.graph, self.mst, 0, self.graph.node_count() - 1)
        self.assertEqual([(e.u, e.v, e.weight) for e in self.graph.edge_list()], before)


if __name__ == "__main__":
    unittest.main()
