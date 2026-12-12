# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_metrics.py
# Description: Unit tests for src/metrics.py (R3), run on FakeGraph,
#              the real Graph, and the real data set.
# Group members: Feevol Into
# ==============================================================
"""Unit tests for the dashboard KPIs (src/metrics.py).

Small graphs with hand-checked numbers (FakeGraph, then real Graph),
plus consistency checks on the real data set.
"""

import os
import unittest

from src.graph import Graph
from src.kruskal import kruskal_mst
from src.metrics import compute_kpis
from src.network import build_network
from tests.fake_graph import FakeGraph, build_graph, demo_graph

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


# --------------------------------------------------------------
# SECTION: Small graphs (FakeGraph, then real Graph)
# --------------------------------------------------------------
class TestMetrics(unittest.TestCase):
    """KPI values and zero/empty guards on small FakeGraph graphs."""

    graph_class = FakeGraph

    def test_demo_graph_by_hand(self):
        # All corridors: 100+120+150+250+260+400+500 = 1780
        # MST (Kruskal): 100+120+150+250 = 620, km 40+48+60+100 = 248
        # Savings 1780-620 = 1160 = 65.17 %; average 1780/7 = 254.29
        graph = demo_graph(self.graph_class)
        kpis = compute_kpis(graph, kruskal_mst(graph))
        self.assertEqual(kpis.node_count, 5)
        self.assertEqual(kpis.corridor_count, 7)
        self.assertEqual(kpis.all_corridors_cost, 1780.0)
        self.assertEqual(kpis.contracted_cost, 620.0)
        self.assertEqual(kpis.savings, 1160.0)
        self.assertEqual(kpis.savings_percent, 65.17)
        self.assertEqual(kpis.average_cost_per_ton, 254.29)
        self.assertEqual(kpis.contracted_km, 248.0)

    def test_tree_has_no_savings(self):
        # A graph that is already a tree: MST = every corridor.
        graph = build_graph(["a", "b", "c"], [(0, 1, 10, 4), (1, 2, 30, 12)], self.graph_class)
        kpis = compute_kpis(graph, kruskal_mst(graph))
        self.assertEqual(kpis.savings, 0.0)
        self.assertEqual(kpis.savings_percent, 0.0)
        self.assertEqual(kpis.average_cost_per_ton, 20.0)

    def test_zero_cost_guard(self):
        graph = build_graph(["a", "b", "c"], [(0, 1, 0, 1), (1, 2, 0, 1), (0, 2, 0, 1)],
                            self.graph_class)
        kpis = compute_kpis(graph, kruskal_mst(graph))
        self.assertEqual(kpis.all_corridors_cost, 0.0)
        self.assertEqual(kpis.savings, 0.0)
        self.assertEqual(kpis.savings_percent, 0.0)

    def test_single_node_no_corridors(self):
        graph = build_graph(["a"], [], self.graph_class)
        kpis = compute_kpis(graph, kruskal_mst(graph))
        self.assertEqual(kpis.corridor_count, 0)
        self.assertEqual(kpis.average_cost_per_ton, 0.0)
        self.assertEqual(kpis.savings_percent, 0.0)

    def test_graph_not_modified(self):
        graph = demo_graph(self.graph_class)
        before = [(e.u, e.v, e.weight) for e in graph.edge_list()]
        compute_kpis(graph, kruskal_mst(graph))
        self.assertEqual([(e.u, e.v, e.weight) for e in graph.edge_list()], before)


class TestMetricsRealGraph(TestMetrics):
    """Same tests, run on the real src.graph.Graph."""

    graph_class = Graph


# --------------------------------------------------------------
# SECTION: Real data
# --------------------------------------------------------------
class TestMetricsRealData(unittest.TestCase):
    """KPIs on the real data/ files agree with Kruskal and with each other."""

    def setUp(self):
        self.network = build_network(DATA_DIR)
        self.graph = self.network.graph
        self.mst = kruskal_mst(self.graph)
        self.kpis = compute_kpis(self.graph, self.mst)

    def test_counts(self):
        self.assertEqual(self.kpis.node_count, len(self.network.nodes))
        self.assertEqual(self.kpis.corridor_count, len(self.network.edges))

    def test_contracted_matches_kruskal(self):
        self.assertEqual(self.kpis.contracted_cost, self.mst.total_cost)
        self.assertEqual(self.kpis.contracted_km, self.mst.total_distance_km)

    def test_savings_consistent(self):
        self.assertGreaterEqual(self.kpis.savings, 0)
        self.assertAlmostEqual(self.kpis.savings,
                               self.kpis.all_corridors_cost - self.kpis.contracted_cost, places=2)
        self.assertAlmostEqual(self.kpis.savings_percent,
                               self.kpis.savings / self.kpis.all_corridors_cost * 100, places=1)


if __name__ == "__main__":
    unittest.main()
