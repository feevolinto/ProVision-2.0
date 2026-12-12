# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_kruskal.py
# Description: Unit tests for src/kruskal.py (A3), run on FakeGraph and the real Graph (A7).
# Group members: Feevol Into
# ==============================================================
"""Unit tests for Kruskal's MST (src/kruskal.py).

Uses the CLRS textbook graph (known MST weight 37) and the 5-node demo
graph from tests/fake_graph.py. Every test runs twice: on FakeGraph
and on the real src.graph.Graph.
"""

import unittest

from src.kruskal import kruskal_mst, order_edges
from src.graph import Graph
from tests.fake_graph import FakeGraph, build_graph, demo_graph, full_edge_id

# --------------------------------------------------------------
# SECTION: Test data
# --------------------------------------------------------------
# Rows are (u, v, weight, distance_km); distances are unused here.
# CLRS Figure 23.4 (a..i = 0..8); known MST weight 37.
CLRS_NAMES = ["a", "b", "c", "d", "e", "f", "g", "h", "i"]
CLRS_EDGES = [
    (0, 1, 4, 1), (0, 7, 8, 1), (1, 2, 8, 1), (1, 7, 11, 1),
    (2, 3, 7, 1), (2, 5, 4, 1), (2, 8, 2, 1), (3, 4, 9, 1),
    (3, 5, 14, 1), (4, 5, 10, 1), (5, 6, 2, 1), (6, 7, 1, 1),
    (6, 8, 6, 1), (7, 8, 7, 1),
]


# --------------------------------------------------------------
# SECTION: Kruskal tests (FakeGraph, then real Graph)
# --------------------------------------------------------------
# graph_class is swapped in the subclass to rerun every test.
class TestKruskal(unittest.TestCase):
    """MST totals, step log, tie-breaking, errors and edge_id on FakeGraph."""

    graph_class = FakeGraph

    def test_textbook_total(self):
        graph = build_graph(CLRS_NAMES, CLRS_EDGES, self.graph_class)
        mst = kruskal_mst(graph)
        self.assertEqual(mst.total_cost, 37)
        self.assertEqual(len(mst.edges), 8)
        self.assertEqual(len(mst.steps), 14)

    def test_demo_graph(self):
        mst = kruskal_mst(demo_graph(self.graph_class))
        self.assertEqual(mst.total_cost, 620.0)
        self.assertEqual(mst.total_distance_km, 248.0)
        chosen = [(e.u, e.v) for e in mst.edges]
        self.assertEqual(chosen, [(0, 1), (2, 3), (1, 2), (3, 4)])

    def test_steps_record_rejections(self):
        mst = kruskal_mst(demo_graph(self.graph_class))
        accepted = [s.accepted for s in mst.steps]
        self.assertEqual(accepted, [True, True, True, True, False, False, False])
        self.assertEqual(mst.steps[4].reason, "would form a cycle")
        self.assertEqual(mst.steps[0].reason, "added")
        self.assertEqual([s.running_total for s in mst.steps],
                         [100.0, 220.0, 370.0, 620.0, 620.0, 620.0, 620.0])

    def test_tie_break_by_u_v(self):
        graph = build_graph(["a", "b", "c", "d"],
                            [(2, 3, 5, 1), (0, 1, 5, 1), (1, 2, 5, 1), (0, 2, 5, 1)],
                            self.graph_class)
        ordered = [(e.u, e.v) for e in order_edges(graph.edge_list())]
        self.assertEqual(ordered, [(0, 1), (0, 2), (1, 2), (2, 3)])
        mst = kruskal_mst(graph)
        self.assertEqual([(e.u, e.v) for e in mst.edges], [(0, 1), (0, 2), (2, 3)])

    def test_disconnected_raises(self):
        graph = build_graph(["a", "b", "c"], [(0, 1, 1, 1)], self.graph_class)
        with self.assertRaises(ValueError):
            kruskal_mst(graph)

    def test_graph_not_modified(self):
        graph = demo_graph(self.graph_class)
        before = [(e.u, e.v, e.weight) for e in graph.edge_list()]
        kruskal_mst(graph)
        self.assertEqual([(e.u, e.v, e.weight) for e in graph.edge_list()], before)

    def test_edge_ids_match_full_graph(self):
        graph = build_graph(CLRS_NAMES, CLRS_EDGES, self.graph_class)
        mst = kruskal_mst(graph)
        for edge in mst.edges:
            self.assertEqual(edge.edge_id, full_edge_id(graph, edge.u, edge.v))
        for step in mst.steps:
            self.assertEqual(step.edge.edge_id,
                             full_edge_id(graph, step.edge.u, step.edge.v))
        # Every edge is considered once, so the step ids are exactly 0..13.
        self.assertEqual(sorted(s.edge.edge_id for s in mst.steps), list(range(14)))


class TestKruskalRealGraph(TestKruskal):
    """Same tests, run on the real src.graph.Graph (A7)."""
    graph_class = Graph


if __name__ == "__main__":
    unittest.main()
