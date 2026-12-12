# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_dijkstra.py
# Description: Unit tests for src/dijkstra.py (A5), run on FakeGraph and the real Graph (A7).
# Group members: Feevol Into
# ==============================================================
"""Unit tests for Dijkstra and path reconstruction (src/dijkstra.py).

Uses the 5-node demo graph from tests/fake_graph.py, whose distances
can be checked by hand. Every test runs on FakeGraph and on the real
src.graph.Graph.
"""

import math
import unittest

from src.dijkstra import dijkstra, reconstruct_path, shortest_path
from src.graph import Graph
from tests.fake_graph import FakeGraph, build_graph, demo_graph, full_edge_id


# --------------------------------------------------------------
# SECTION: Dijkstra tests (FakeGraph, then real Graph)
# --------------------------------------------------------------
# graph_class is swapped in the subclass to rerun every test.
class TestDijkstra(unittest.TestCase):
    """dist/prev values, rebuilt paths, unreachable nodes and edge_id."""

    graph_class = FakeGraph

    def test_known_graph_distances(self):
        dist, prev = dijkstra(demo_graph(self.graph_class), 0)
        self.assertEqual(dist, [0.0, 100.0, 250.0, 360.0, 610.0])
        self.assertEqual(prev, [-1, 0, 1, 1, 3])

    def test_shortest_path_uses_non_tree_edge(self):
        path = shortest_path(demo_graph(self.graph_class), 0, 3)   # S -> P
        self.assertEqual(path.node_indices, [0, 1, 3])
        self.assertEqual([(e.u, e.v) for e in path.edges], [(0, 1), (1, 3)])
        self.assertEqual(path.total_cost, 360.0)
        self.assertEqual(path.total_distance_km, 144.0)

    def test_source_equals_target(self):
        path = shortest_path(demo_graph(self.graph_class), 2, 2)
        self.assertEqual(path.node_indices, [2])
        self.assertEqual(path.edges, [])
        self.assertEqual(path.total_cost, 0.0)

    def test_unreachable(self):
        graph = build_graph(["a", "b", "c"], [(0, 1, 3, 1)], self.graph_class)
        dist, prev = dijkstra(graph, 0)
        self.assertEqual(dist[2], math.inf)
        self.assertEqual(prev[2], -1)
        self.assertIsNone(reconstruct_path(graph, prev, dist, 0, 2))
        self.assertIsNone(shortest_path(graph, 0, 2))

    def test_prefers_many_cheap_hops(self):
        graph = build_graph(["a", "b", "c", "d"],
                            [(0, 3, 10, 1), (0, 1, 1, 1), (1, 2, 1, 1), (2, 3, 1, 1)],
                            self.graph_class)
        self.assertEqual(shortest_path(graph, 0, 3).node_indices, [0, 1, 2, 3])

    def test_bad_source(self):
        with self.assertRaises(IndexError):
            dijkstra(demo_graph(self.graph_class), 99)

    def test_edge_ids_match_full_graph(self):
        graph = demo_graph(self.graph_class)
        for source in range(graph.node_count()):
            for target in range(graph.node_count()):
                path = shortest_path(graph, source, target)
                for edge in path.edges:
                    self.assertGreaterEqual(edge.edge_id, 0)
                    self.assertEqual(edge.edge_id, full_edge_id(graph, edge.u, edge.v))


class TestDijkstraRealGraph(TestDijkstra):
    """Same tests, run on the real src.graph.Graph (A7)."""
    graph_class = Graph


if __name__ == "__main__":
    unittest.main()
