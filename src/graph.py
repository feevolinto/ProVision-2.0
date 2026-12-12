# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/graph.py
# Description: Undirected weighted graph stored as adjacency lists
#              (a list of lists, indexed by node number).
# Group members: Feevol Into
# ==============================================================
"""Undirected weighted graph of the supply network.

Layer: core (`src/`), standard library only, and no Python dict or set.
Called by: `src/network.py` (builds it), Kruskal and Dijkstra (read it),
and the serializers (turn it into plain data for the map).

Key idea: nodes are numbered 0, 1, 2, ... in the order they are added.
`_adjacency[i]` is a list of (neighbor_index, Edge) pairs for node i, so
"who is next to node i?" is answered by reading one list. Each corridor is
one Edge object shared by both endpoints' lists, and is also kept once in
`_edges` so Kruskal can sort every edge.
"""


# --------------------------------------------------------------
# SECTION: Edge
# --------------------------------------------------------------
# One road corridor between two node indices, with its cost weight (₱/ton)
# and its road distance (km).
class Edge:
    """One undirected road corridor. u < v always, so each corridor has a
    single canonical form. weight = ₱/ton, distance_km = road distance.
    edge_id = position in the full graph's edge_list(); copies keep it, so
    the map can find the road shape of any edge in any result (D-030)."""

    def __init__(self, u, v, weight, distance_km, edge_id=-1):
        """Create an edge; the two endpoints are swapped if needed so u < v.

        Args:
            u, v: node indices of the two ends.
            weight: delivery cost in ₱ per ton (what MST/Dijkstra minimise).
            distance_km: road distance in km.
            edge_id: position in the full graph's edge list (-1 = not set).
        """
        if u > v:
            u, v = v, u
        self.u = u
        self.v = v
        self.weight = weight
        self.distance_km = distance_km
        self.edge_id = edge_id

    def other(self, index):
        """The endpoint that is not `index`.

        Args:
            index: one endpoint of this edge.
        Returns:
            int, the opposite endpoint.
        """
        return self.v if index == self.u else self.u

    def __repr__(self):
        """Readable text form for debugging and test failure messages."""
        return (f"Edge({self.u}, {self.v}, weight={self.weight}, "
                f"km={self.distance_km}, id={self.edge_id})")


# --------------------------------------------------------------
# SECTION: Graph
# --------------------------------------------------------------
# The adjacency-list graph: add nodes and edges, ask for neighbours, copy
# the graph, and check that every node can be reached.
class Graph:
    """Undirected weighted graph stored as adjacency lists.

    Time: add_node O(1); add_edge O(degree of u) because of the duplicate
    check; neighbors O(degree); edge_list O(E); is_connected O(V + E).
    """

    def __init__(self):
        """Create an empty graph with no nodes and no edges."""
        self._names = []          # _names[i] = display name of node i
        self._adjacency = []      # _adjacency[i] = list of (neighbor_index, Edge)
        self._edges = []          # every edge once, in insertion order

    # ---------- building ----------
    def add_node(self, name):
        """Add a node and return its index (0 for the first, 1 for the next...).

        Args:
            name: display name of the node.
        Returns:
            int index of the new node.
        """
        self._names.append(name)
        self._adjacency.append([])      # new node starts with no neighbours
        return len(self._names) - 1

    def add_edge(self, u, v, weight, distance_km):
        """New edge; its edge_id is its position in edge_list().

        Args:
            u, v: node indices (must exist and differ).
            weight: ₱ per ton.
            distance_km: road distance in km.
        Returns:
            the new Edge.
        Raises:
            IndexError for an unknown node index; ValueError for a self-loop
            or a second edge between the same two nodes.
        """
        return self._add_edge_with_id(u, v, weight, distance_km, len(self._edges))

    def _add_edge_with_id(self, u, v, weight, distance_km, edge_id):
        """Shared by add_edge and subgraph_from_edges. A subgraph keeps the
        ORIGINAL edge_id, so an MST edge still points at its road shape.

        Args and errors are the same as add_edge, plus `edge_id` to store.
        Returns:
            the new Edge.
        """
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
        """Return the number of nodes (int)."""
        return len(self._names)

    def edge_count(self):
        """Return the number of edges (int)."""
        return len(self._edges)

    def name_of(self, index):
        """Return the display name of node `index`.

        Raises:
            IndexError if the index does not exist.
        """
        self._check_index(index)
        return self._names[index]

    def neighbors(self, u):
        """Return a list of (neighbor_index, Edge) pairs for node `u`.

        Raises:
            IndexError if the index does not exist.
        Time: O(degree of u).
        """
        self._check_index(u)
        return list(self._adjacency[u])   # copy so callers cannot change the graph

    def edge_list(self):
        """Return every edge once, in insertion order (a new list).

        Position i in this list is the edge_id of that edge in the full graph.
        """
        return list(self._edges)

    def set_weight(self, edge, new_weight):
        """Change one edge's weight. Only used on a fresh copy (D-018).

        Args:
            edge: an Edge object that belongs to THIS graph.
            new_weight: the new ₱/ton value.
        Raises:
            ValueError if the edge belongs to another graph.
        """
        if not self._owns_edge(edge):
            raise ValueError("edge does not belong to this graph")
        edge.weight = new_weight

    # ---------- copies ----------
    def copy(self):
        """Deep copy: same node indices, brand-new Edge objects.

        Editing the copy never changes this graph (used for what-if costs).
        """
        return self.subgraph_from_edges(self._edges)

    def subgraph_from_edges(self, edges):
        """Same nodes and indices, but only the given edges (copied).
        Each copy keeps the edge_id of the edge it was copied from (D-030).

        Args:
            edges: Edge objects (e.g. the MST edges) to copy into the new graph.
        Returns:
            a new Graph.
        """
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
        moves forward instead of popping from the front (no deque).

        How: mark node 0 visited; repeatedly take the next node in the queue
        and add each unvisited neighbour to the end. Count how many nodes
        were reached; the graph is connected if that equals the node count.

        Returns:
            bool (an empty graph counts as connected).
        Time: O(V + E).
        """
        total = self.node_count()
        if total == 0:
            return True
        visited = [False] * total
        queue = [0]
        visited[0] = True
        head = 0          # index of the next node to take from the queue
        reached = 1
        while head < len(queue):
            current = queue[head]
            head += 1
            for neighbor, _edge in self._adjacency[current]:
                if not visited[neighbor]:
                    visited[neighbor] = True   # mark now so it is queued only once
                    reached += 1
                    queue.append(neighbor)
        return reached == total

    # ---------- internals ----------
    def _check_index(self, index):
        """Raise IndexError unless `index` is an int naming an existing node."""
        if not isinstance(index, int) or index < 0 or index >= len(self._names):
            raise IndexError(f"node index {index} out of range")

    def _find_edge(self, u, v):
        """Return the Edge between u and v, or None. Time: O(degree of u)."""
        for neighbor, edge in self._adjacency[u]:
            if neighbor == v:
                return edge
        return None

    def _owns_edge(self, edge):
        """Return True if this exact Edge object is in this graph.

        Uses `is` (identity), not ==, so an equal-looking edge copied from
        another graph is rejected. Time: O(E).
        """
        for own_edge in self._edges:
            if own_edge is edge:
                return True
        return False
