# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/kruskal.py
# Description: Kruskal's minimum spanning tree = the set of corridors
#              put under long-term contract (D-002, D-009).
# Group members: Feevol Into
# ==============================================================

from src.union_find import UnionFind


# --------------------------------------------------------------
# SECTION: Result classes
# --------------------------------------------------------------
class KruskalStep:
    """One edge Kruskal looked at, for the GUI step-through."""

    def __init__(self, edge, accepted, reason, running_total):
        self.edge = edge
        self.accepted = accepted
        self.reason = reason                  # "added" | "would form a cycle"
        self.running_total = running_total


class MSTResult:
    def __init__(self, edges, total_cost, total_distance_km, steps):
        self.edges = edges
        self.total_cost = total_cost          # sum of weights (PHP/ton)
        self.total_distance_km = total_distance_km
        self.steps = steps


# --------------------------------------------------------------
# SECTION: Edge ordering (D-012)
# --------------------------------------------------------------
def edge_sort_key(edge):
    return (edge.weight, edge.u, edge.v)


def order_edges(edges):
    """Return edges in ascending (weight, u, v) order.
    D-012: uses built-in sorted(); replace only this function with a
    merge sort if the instructor rejects sorted()."""
    return sorted(edges, key=edge_sort_key)


# --------------------------------------------------------------
# SECTION: Kruskal
# --------------------------------------------------------------
def kruskal_mst(graph):
    node_count = graph.node_count()
    sets = UnionFind(node_count)
    mst_edges = []
    steps = []
    total_cost = 0.0
    total_distance = 0.0

    for edge in order_edges(graph.edge_list()):
        # union() is False when u and v are already connected by chosen edges.
        if sets.union(edge.u, edge.v):
            mst_edges.append(edge)
            total_cost += edge.weight
            total_distance += edge.distance_km
            steps.append(KruskalStep(edge, True, "added", round(total_cost, 2)))
        else:
            steps.append(KruskalStep(edge, False, "would form a cycle", round(total_cost, 2)))

    # A spanning tree of n nodes has exactly n - 1 edges.
    if node_count > 0 and len(mst_edges) != node_count - 1:
        raise ValueError("graph is not connected: no spanning tree exists")

    return MSTResult(mst_edges, round(total_cost, 2), round(total_distance, 2), steps)
