# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/fake_graph.py
# Description: Small stand-in for src.graph (Graph/Edge) so the
#              algorithm tests run before the real graph exists.
# Group members: Feevol Into
# ==============================================================


# --------------------------------------------------------------
# SECTION: Edge
# --------------------------------------------------------------
class FakeEdge:
    """Undirected weighted edge. u < v always."""

    def __init__(self, u, v, weight, distance_km, edge_id=-1):
        self.u = u
        self.v = v
        self.weight = weight
        self.distance_km = distance_km
        self.edge_id = edge_id    # position in the original edge_list() (D-030)

    def __repr__(self):
        return f"FakeEdge({self.u}, {self.v}, {self.weight})"


# --------------------------------------------------------------
# SECTION: Graph
# --------------------------------------------------------------
class FakeGraph:
    """Adjacency-list graph with the same methods as src.graph.Graph."""

    def __init__(self):
        self._names = []
        self._adjacency = []      # _adjacency[u] = list of (neighbor, edge)
        self._edges = []

    def add_node(self, name):
        self._names.append(name)
        self._adjacency.append([])
        return len(self._names) - 1

    def add_edge(self, u, v, weight, distance_km, edge_id=None):
        if edge_id is None:
            edge_id = len(self._edges)   # new edge: its position in edge_list()
        if u == v:
            raise ValueError("self-loop not allowed")
        if u > v:
            u, v = v, u
        for neighbor, _ in self._adjacency[u]:
            if neighbor == v:
                raise ValueError("duplicate edge")
        edge = FakeEdge(u, v, weight, distance_km, edge_id)
        self._adjacency[u].append((v, edge))
        self._adjacency[v].append((u, edge))
        self._edges.append(edge)
        return edge

    def node_count(self):
        return len(self._names)

    def edge_count(self):
        return len(self._edges)

    def name_of(self, index):
        return self._names[index]

    def neighbors(self, u):
        return list(self._adjacency[u])

    def edge_list(self):
        return list(self._edges)

    def is_connected(self):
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
def build_graph(names, edge_rows, graph_class=FakeGraph):
    """edge_rows: list of (u, v, weight, distance_km). Works with any
    class that has add_node/add_edge (FakeGraph now, Graph in A7)."""
    graph = graph_class()
    for name in names:
        graph.add_node(name)
    for u, v, weight, distance_km in edge_rows:
        graph.add_edge(u, v, weight, distance_km)
    return graph


# Worked demo example (weight = 2.5 PHP/ton per km).
#   0 Supplier S, 1 Depot D, 2 Branch B, 3 Site P, 4 Supplier T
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
    return build_graph(DEMO_NAMES, DEMO_EDGES, graph_class)


# --------------------------------------------------------------
# SECTION: edge_id lookup for tests (D-030)
# --------------------------------------------------------------
def full_edge_id(graph, u, v):
    """edge_id of the full-graph edge joining u and v (either direction)."""
    for edge in graph.edge_list():
        if (edge.u == u and edge.v == v) or (edge.u == v and edge.v == u):
            return edge.edge_id
    return None
