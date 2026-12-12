# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/graph.py
# Description: Undirected weighted graph stored as adjacency lists
#              (a list of lists, indexed by node number).
# Group members: Feevol Into
# ==============================================================


# --------------------------------------------------------------
# SECTION: Edge
# --------------------------------------------------------------
class Edge:
    """One undirected road corridor. u < v always, so each corridor has a
    single canonical form. weight = ₱/ton, distance_km = road distance.
    edge_id = position in the full graph's edge_list(); copies keep it, so
    the map can find the road shape of any edge in any result (D-030)."""

    def __init__(self, u, v, weight, distance_km, edge_id=-1):
        if u > v:
            u, v = v, u
        self.u = u
        self.v = v
        self.weight = weight
        self.distance_km = distance_km
        self.edge_id = edge_id

    def other(self, index):
        """The endpoint that is not `index`."""
        return self.v if index == self.u else self.u

    def __repr__(self):
        return (f"Edge({self.u}, {self.v}, weight={self.weight}, "
                f"km={self.distance_km}, id={self.edge_id})")


# --------------------------------------------------------------
# SECTION: Graph
# --------------------------------------------------------------
class Graph:
    def __init__(self):
        self._names = []          # _names[i] = display name of node i
        self._adjacency = []      # _adjacency[i] = list of (neighbor_index, Edge)
        self._edges = []          # every edge once, in insertion order

    # ---------- building ----------
    def add_node(self, name):
        self._names.append(name)
        self._adjacency.append([])
        return len(self._names) - 1

    def add_edge(self, u, v, weight, distance_km):
        """New edge; its edge_id is its position in edge_list()."""
        return self._add_edge_with_id(u, v, weight, distance_km, len(self._edges))

    def _add_edge_with_id(self, u, v, weight, distance_km, edge_id):
        """Shared by add_edge and subgraph_from_edges. A subgraph keeps the
        ORIGINAL edge_id, so an MST edge still points at its road shape."""
        self._check_index(u)
        self._check_index(v)
        if u == v:
            raise ValueError(f"self-loop on node {u} is not allowed")
        if self._find_edge(u, v) is not None:
            raise ValueError(f"duplicate edge between {u} and {v}")
        edge = Edge(u, v, weight, distance_km, edge_id)
        # The same Edge object goes in both lists, so a weight change is
        # seen from both ends.
        self._adjacency[u].append((v, edge))
        self._adjacency[v].append((u, edge))
        self._edges.append(edge)
        return edge

    # ---------- queries ----------
    def node_count(self):
        return len(self._names)

    def edge_count(self):
        return len(self._edges)

    def name_of(self, index):
        self._check_index(index)
        return self._names[index]

    def neighbors(self, u):
        self._check_index(u)
        return list(self._adjacency[u])   # copy so callers cannot change the graph

    def edge_list(self):
        return list(self._edges)

    def set_weight(self, edge, new_weight):
        """Change one edge's weight. Only used on a fresh copy (D-018)."""
        if not self._owns_edge(edge):
            raise ValueError("edge does not belong to this graph")
        edge.weight = new_weight

    # ---------- copies ----------
    def copy(self):
        """Deep copy: same node indices, brand-new Edge objects."""
        return self.subgraph_from_edges(self._edges)

    def subgraph_from_edges(self, edges):
        """Same nodes and indices, but only the given edges (copied).
        Each copy keeps the edge_id of the edge it was copied from (D-030)."""
        result = Graph()
        for name in self._names:
            result.add_node(name)
        for edge in edges:
            result._add_edge_with_id(edge.u, edge.v, edge.weight, edge.distance_km,
                                     edge.edge_id)
        return result

    # ---------- connectivity ----------
    def is_connected(self):
        """Breadth-first search from node 0. A list is the queue; `head`
        moves forward instead of popping from the front (no deque)."""
        total = self.node_count()
        if total == 0:
            return True
        visited = [False] * total
        queue = [0]
        visited[0] = True
        head = 0
        reached = 1
        while head < len(queue):
            current = queue[head]
            head += 1
            for neighbor, _edge in self._adjacency[current]:
                if not visited[neighbor]:
                    visited[neighbor] = True
                    reached += 1
                    queue.append(neighbor)
        return reached == total

    # ---------- internals ----------
    def _check_index(self, index):
        if not isinstance(index, int) or index < 0 or index >= len(self._names):
            raise IndexError(f"node index {index} out of range")

    def _find_edge(self, u, v):
        for neighbor, edge in self._adjacency[u]:
            if neighbor == v:
                return edge
        return None

    def _owns_edge(self, edge):
        for own_edge in self._edges:
            if own_edge is edge:
                return True
        return False
