# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_graph.py
# Description: Unit tests for src/graph.py (adjacency lists, copy, subgraph, BFS).
# Group members: Feevol Into
# ==============================================================
"""Tests for the adjacency-list Graph in src/graph.py.

They build a small 4-node square with one diagonal and check counts,
canonical edges (u < v), shared Edge objects, rejected bad edges,
BFS connectivity, subgraphs and deep copies.
"""

import unittest

from src.graph import Graph


# --------------------------------------------------------------
# SECTION: Test graph
# --------------------------------------------------------------
# A tiny graph small enough to check every answer by hand.
def make_square():
    """0-1-2-3 cycle plus diagonal 0-2."""
    graph = Graph()
    for name in ("A", "B", "C", "D"):
        graph.add_node(name)
    graph.add_edge(0, 1, 10.0, 5.0)
    graph.add_edge(1, 2, 20.0, 6.0)
    graph.add_edge(2, 3, 30.0, 7.0)
    graph.add_edge(3, 0, 40.0, 8.0)
    graph.add_edge(0, 2, 50.0, 9.0)
    return graph


# --------------------------------------------------------------
# SECTION: Graph tests
# --------------------------------------------------------------
# Building, querying, copying and connectivity of the graph.
class TestGraph(unittest.TestCase):
    """Every public Graph method, on the square from make_square()."""

    def test_counts_names_and_indices(self):
        graph = make_square()
        self.assertEqual(graph.node_count(), 4)
        self.assertEqual(graph.edge_count(), 5)
        self.assertEqual(graph.name_of(2), "C")
        self.assertEqual(Graph().add_node("X"), 0)

    def test_edge_is_normalized_u_less_than_v(self):
        graph = make_square()
        edge = graph.edge_list()[3]           # added as (3, 0)
        self.assertEqual((edge.u, edge.v), (0, 3))

    def test_neighbors_share_edge_object(self):
        graph = make_square()
        neighbor_indices = sorted(n for n, _ in graph.neighbors(0))
        self.assertEqual(neighbor_indices, [1, 2, 3])
        edge_from_0 = [e for n, e in graph.neighbors(0) if n == 1][0]
        edge_from_1 = [e for n, e in graph.neighbors(1) if n == 0][0]
        self.assertIs(edge_from_0, edge_from_1)

    def test_duplicates_and_self_loops_rejected(self):
        graph = make_square()
        with self.assertRaises(ValueError):
            graph.add_edge(1, 0, 1.0, 1.0)
        with self.assertRaises(ValueError):
            graph.add_edge(2, 2, 1.0, 1.0)
        with self.assertRaises(IndexError):
            graph.add_edge(0, 9, 1.0, 1.0)

    def test_connectivity(self):
        graph = make_square()
        self.assertTrue(graph.is_connected())
        graph.add_node("Lonely")
        self.assertFalse(graph.is_connected())
        self.assertTrue(Graph().is_connected())

    def test_subgraph_keeps_nodes_and_only_given_edges(self):
        graph = make_square()
        chosen = graph.edge_list()[:2]
        sub = graph.subgraph_from_edges(chosen)
        self.assertEqual(sub.node_count(), 4)
        self.assertEqual(sub.edge_count(), 2)
        self.assertEqual(sub.name_of(3), "D")
        self.assertFalse(sub.is_connected())
        self.assertEqual(graph.edge_count(), 5)

    def test_copy_is_deep(self):
        graph = make_square()
        clone = graph.copy()
        self.assertEqual(clone.edge_count(), graph.edge_count())
        for original, copied in zip(graph.edge_list(), clone.edge_list()):
            self.assertIsNot(original, copied)
            self.assertEqual((original.u, original.v, original.weight),
                             (copied.u, copied.v, copied.weight))
        clone.set_weight(clone.edge_list()[0], 999.0)
        self.assertEqual(graph.edge_list()[0].weight, 10.0)
        # The changed weight is seen through the copy's adjacency lists.
        self.assertEqual([e for n, e in clone.neighbors(1) if n == 0][0].weight, 999.0)

    def test_set_weight_rejects_foreign_edge(self):
        graph = make_square()
        with self.assertRaises(ValueError):
            graph.set_weight(graph.copy().edge_list()[0], 1.0)


if __name__ == "__main__":
    unittest.main()
