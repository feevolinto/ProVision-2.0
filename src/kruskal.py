# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/kruskal.py
# Description: Kruskal's minimum spanning tree = the set of corridors
#              put under long-term contract (D-002, D-009).
# Group members: Feevol Into
# ==============================================================
"""Kruskal's minimum spanning tree (MST) over the corridor graph.

Layer: core (standard library only, no dict/set).
Called by: ui/state.py and ui/intro.py (Streamlit), src/planner.py
and main.py --selftest; its MSTResult is then fed to src/routing.py and
src/metrics.py.

Key idea: the MST is the cheapest set of corridors that still connects
every node. Those corridors are the ones the company puts under
long-term contract. Kruskal builds it greedily: take corridors from
cheapest to most expensive and keep each one unless it would close a
loop; a union-find structure answers the loop question.
The input graph is never modified; a new MSTResult is returned.
"""

from src.union_find import UnionFind


# --------------------------------------------------------------
# SECTION: Result classes
# --------------------------------------------------------------
# Plain-attribute objects (ints, floats, strs, lists, Edge objects) so
# src/serializers.py can turn them into dicts for the web UI.
class KruskalStep:
    """One edge Kruskal looked at, for the GUI step-through.

    Attributes:
      edge          - the Edge that was considered.
      accepted      - True if it joined the MST.
      reason        - "added" or "would form a cycle".
      running_total - MST cost (PHP/ton) after this step, rounded to 2 dp.
    """

    def __init__(self, edge, accepted, reason, running_total):
        """Store one step's values as plain attributes (see class docstring)."""
        self.edge = edge
        self.accepted = accepted
        self.reason = reason                  # "added" | "would form a cycle"
        self.running_total = running_total


class MSTResult:
    """The finished spanning tree.

    Attributes:
      edges             - accepted Edge objects, in the order Kruskal added them.
      total_cost        - sum of their weights (PHP/ton), rounded to 2 dp.
      total_distance_km - sum of their road lengths, rounded to 2 dp.
      steps             - list of KruskalStep, one per edge considered.
    """

    def __init__(self, edges, total_cost, total_distance_km, steps):
        """Store the MST's edges, totals and step log as plain attributes."""
        self.edges = edges
        self.total_cost = total_cost          # sum of weights (PHP/ton)
        self.total_distance_km = total_distance_km
        self.steps = steps


# --------------------------------------------------------------
# SECTION: Edge ordering (D-023)
# --------------------------------------------------------------
# Kruskal needs the edges cheapest first. Ties are broken by the node
# indices so the MST (and the step list) is the same on every run.
def edge_sort_key(edge):
    """Sort key for one edge: (weight, u, v).

    Parameters: edge - an Edge with weight, u, v.
    Returns: a tuple; Python compares tuples left to right, so weight
        decides first and u, v only break ties.
    """
    return (edge.weight, edge.u, edge.v)


def order_edges(edges):
    """Return edges in ascending (weight, u, v) order.
    D-023 (supersedes D-012): built-in sorted() is approved by the
    instructor for Kruskal edge ordering.

    Parameters: edges - list of Edge objects (not modified).
    Returns: a new sorted list. Time: O(E log E).
    """
    return sorted(edges, key=edge_sort_key)


# --------------------------------------------------------------
# SECTION: Kruskal
# --------------------------------------------------------------
# The greedy loop: every edge is considered once, accepted edges grow
# the tree, rejected ones are logged so the UI can animate both.
def kruskal_mst(graph):
    """Build the minimum spanning tree of `graph` with Kruskal's algorithm.

    How:
      1. Put every node in its own union-find set.
      2. Sort all edges by (weight, u, v).
      3. For each edge u-v in that order:
         - if u and v are in different sets, accept the edge and union
           the two sets;
         - otherwise u and v are already connected, so the edge would
           form a cycle: reject it.
         Record a KruskalStep either way.
      4. Check the tree has node_count - 1 edges (a spanning tree of n
         nodes always has n - 1 edges); fewer means the graph is split.
    All edges are considered (no early stop at n - 1) so the step list
    shows every rejection too.

    Invariant: the accepted edges always form a forest (no cycles), and
    each union-find set is exactly one tree of that forest.

    Parameters: graph - any object with node_count() and edge_list()
        (src.graph.Graph or tests' FakeGraph). It is not modified.
    Returns: MSTResult.
    Raises: ValueError if the graph is not connected.
    Time: O(E log E) for the sort + O(E alpha(V)) for union-find.
    """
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
