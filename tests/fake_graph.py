# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/fake_graph.py
# Description: Small stand-in for src.graph (Graph/Edge) so the
#              algorithm tests run before the real graph exists.
# Group members: Feevol Into
# ==============================================================
"""Test double for src.graph plus shared test data.

Layer: tests only (never imported by src/ or ui/).
Used by: tests/test_kruskal.py, test_dijkstra.py, test_routing.py and
test_metrics.py, which run every test on FakeGraph and again on the
real src.graph.Graph.

Key idea: FakeGraph has the same methods as Graph (INTERFACES.md), so
the algorithm tests check the algorithms only, not the real graph.
The file also holds the small worked demo graph used in the demo.
"""


# --------------------------------------------------------------
# SECTION: Edge
# --------------------------------------------------------------
# Same attributes as src.graph.Edge.
class FakeEdge:
    """Undirected weighted edge. u < v always."""

    def __init__(self, u, v, weight, distance_km, edge_id=-1):
        """Store the endpoints, cost (PHP/ton), length (km) and edge_id."""
        self.u = u
        self.v = v
        self.weight = weight
        self.distance_km = distance_km
        self.edge_id = edge_id    # position in the original edge_list() (D-030)

    def __repr__(self):
        """Readable form in failing-test messages, e.g. FakeEdge(0, 1, 100.0)."""
        return f"FakeEdge({self.u}, {self.v}, {self.weight})"


# --------------------------------------------------------------
# SECTION: Graph
# --------------------------------------------------------------
# Adjacency list: _adjacency[u] lists (neighbor, edge) pairs; each
# undirected edge appears in both endpoints' lists.
class FakeGraph:
    """Adjacency-list graph with the same methods as src.graph.Graph."""

    def __init__(self):
        """Create an empty graph."""
        self._names = []
        self._adjacency = []      # _adjacency[u] = list of (neighbor, edge)
        self._edges = []

    def add_node(self, name):
        """Add a node and return its index (0, 1, 2, ... in add order)."""
        self._names.append(name)
        self._adjacency.append([])
        return len(self._names) - 1

    def add_edge(self, u, v, weight, distance_km, edge_id=None):
        """Add an undirected edge u-v and return it.

        edge_id defaults to the edge's position in edge_list(); pass one
        to keep the original id when copying edges into a subgraph.
        Raises: ValueError on a self-loop or a duplicate edge.
        """
        if edge_id is None:
            edge_id = len(self._edges)   # new edge: its position in edge_list()
        if u == v:
            raise ValueError("self-loop not allowed")
        if u > v:
            u, v = v, u                  # store with u < v, like Graph
        for neighbor, _ in self._adjacency[u]:
            if neighbor == v:
                raise ValueError("duplicate edge")
        edge = FakeEdge(u, v, weight, distance_km, edge_id)
        self._adjacency[u].append((v, edge))
        self._adjacency[v].append((u, edge))
        self._edges.append(edge)
        return edge

    def node_count(self):
        """Return the number of nodes."""
        return len(self._names)

    def edge_count(self):
        """Return the number of edges."""
        return len(self._edges)

    def name_of(self, index):
        """Return the name of the node at `index`."""
        return self._names[index]

    def neighbors(self, u):
        """Return a copy of u's (neighbor, edge) list."""
        return list(self._adjacency[u])

    def edge_list(self):
        """Return a copy of all edges in the order they were added."""
        return list(self._edges)

    def is_connected(self):
        """True if every node can be reached from node 0.

        Iterative depth-first search with a stack; an empty graph counts
        as connected.
        """
        count = self.node_count()
        if count == 0:
            return True
        visited = [False] * count
        stack = [0]
        visited[0] = True
        reached = 1
        while stack:
            u = stack.pop()
            for v, _ in self._adjacency[u]:
                if not visited[v]:
                    visited[v] = True
                    reached += 1
                    stack.append(v)
        return reached == count

    def subgraph_from_edges(self, edges):
        """Return a NEW FakeGraph with all the nodes but only `edges`.

        Each copied edge keeps its original edge_id; self is not changed.
        """
        sub = FakeGraph()
        for name in self._names:
            sub.add_node(name)
        for edge in edges:
            sub.add_edge(edge.u, edge.v, edge.weight, edge.distance_km,
                         edge.edge_id)   # keep the original edge_id
        return sub


# --------------------------------------------------------------
# SECTION: Test helpers
# --------------------------------------------------------------
# Build small graphs from plain lists, on FakeGraph or the real Graph.
def build_graph(names, edge_rows, graph_class=FakeGraph):
    """Build a graph from node names and (u, v, weight, distance_km) rows.

    Works with any class that has add_node/add_edge (FakeGraph or the
    real src.graph.Graph), so the same test runs on both.
    Returns: the new graph.
    """
    graph = graph_class()
    for name in names:
        graph.add_node(name)
    for u, v, weight, distance_km in edge_rows:
        graph.add_edge(u, v, weight, distance_km)
    return graph


# Worked demo example (weight = 2.5 PHP/ton per km).
#   0 Supplier S, 1 Depot D, 2 Branch B, 3 Site P, 4 Supplier T
# MST: S-D, B-P, D-B, P-T = 620 PHP/ton. Cheapest S -> P: S-D-P = 360.
DEMO_NAMES = ["Supplier S", "Depot D", "Branch B", "Site P", "Supplier T"]
DEMO_EDGES = [
    (0, 1, 100.0, 40.0),   # S-D
    (2, 3, 120.0, 48.0),   # B-P
    (1, 2, 150.0, 60.0),   # D-B
    (3, 4, 250.0, 100.0),  # P-T
    (1, 3, 260.0, 104.0),  # D-P
    (0, 2, 400.0, 160.0),  # S-B
    (2, 4, 500.0, 200.0),  # B-T
]


def demo_graph(graph_class=FakeGraph):
    """Return the 5-node worked demo graph above, built on graph_class."""
    return build_graph(DEMO_NAMES, DEMO_EDGES, graph_class)


# --------------------------------------------------------------
# SECTION: edge_id lookup for tests (D-030)
# --------------------------------------------------------------
# Lets tests check that results carry the full graph's edge_id.
def full_edge_id(graph, u, v):
    """edge_id of the full-graph edge joining u and v (either direction).

    Returns None if no such edge exists.
    """
    for edge in graph.edge_list():
        if (edge.u == u and edge.v == v) or (edge.u == v and edge.v == u):
            return edge.edge_id
    return None
