# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_routing.py
# Description: Unit tests for src/routing.py (A6), run on FakeGraph.
# Group members: Feevol Into
# ==============================================================

import unittest

from src.kruskal import kruskal_mst
from src.routing import cheapest_supplier, compare_routes, order_total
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


if __name__ == "__main__":
    unittest.main()
