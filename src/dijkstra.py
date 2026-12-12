# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/dijkstra.py
# Description: Dijkstra's single-source cheapest paths with the
#              hand-built MinHeap (lazy deletion), plus path rebuild.
# Group members: Feevol Into
# ==============================================================
"""Dijkstra's cheapest-path algorithm and path reconstruction.

Layer: core (standard library only, no dict/set).
Called by: src/routing.py (route comparison, via-depot routing,
cheapest supplier) and tests.

Key idea: grow a region of nodes whose cheapest cost from the source is
known for sure. Each round, the unfinished node with the lowest tentative
cost is taken from the min-heap; since all weights are >= 0, no later
route can beat it, so its cost is final. Its neighbours' costs are then
"relaxed" (lowered if going through it is cheaper).
The graph is never modified; plain lists and a new PathResult are returned.
"""

import math

from src.min_heap import MinHeap


# --------------------------------------------------------------
# SECTION: Result class
# --------------------------------------------------------------
# Plain attributes only so src/serializers.py can convert it.
class PathResult:
    """One route from a source to a target.

    Attributes:
      node_indices      - node indices in travel order, source first.
      edges             - Edge objects in travel order
                          (len(edges) == len(node_indices) - 1).
      total_cost        - sum of edge weights (PHP/ton), rounded to 2 dp.
      total_distance_km - sum of road lengths, rounded to 2 dp.
    """

    def __init__(self, node_indices, edges, total_cost, total_distance_km):
        """Store the route's nodes, edges and totals as plain attributes."""
        self.node_indices = node_indices      # source ... target
        self.edges = edges                    # edges in travel order
        self.total_cost = total_cost          # PHP/ton
        self.total_distance_km = total_distance_km


# --------------------------------------------------------------
# SECTION: Dijkstra
# --------------------------------------------------------------
# One run from a source gives the cheapest cost to every node (dist)
# and the previous hop on that cheapest route (prev).
def dijkstra(graph, source):
    """Single-source cheapest paths from `source` to every node.

    How (lazy-deletion version, no decrease-key):
      1. dist[] = infinity everywhere except dist[source] = 0;
         push (0, source) on the min-heap.
      2. Pop the entry with the lowest cost. If the node is already done,
         or the popped cost is larger than dist[node], the entry is stale
         (a cheaper one was pushed later): skip it.
      3. Otherwise mark the node done; its dist is now final.
      4. Relax every edge u-v: if dist[u] + weight < dist[v], store the
         new lower cost in dist[v], set prev[v] = u and push (cost, v).
         The old, higher entry for v stays in the heap and is skipped in
         step 2 later.
      5. Repeat until the heap is empty.

    Invariant: when a node is popped and not skipped, dist[node] is the
    true cheapest cost (needs non-negative weights).

    Parameters: graph - object with node_count() and neighbors(u)
        returning (v, edge) pairs; source - start node index.
    Returns: (dist, prev). dist[v] is the cheapest cost or math.inf if
        unreachable; prev[v] is the node before v on that route, or -1
        for the source and unreachable nodes.
    Raises: IndexError if source is out of range.
    Time: O((V + E) log E), each edge can push at most one heap entry.
    """
    node_count = graph.node_count()
    if source < 0 or source >= node_count:
        raise IndexError("source index out of range")

    dist = [math.inf] * node_count     # best known cost from source
    prev = [-1] * node_count           # previous node on that best path
    done = [False] * node_count        # True once dist[v] is final
    dist[source] = 0.0

    heap = MinHeap()
    heap.push(0.0, source)
    while not heap.is_empty():
        cost, u = heap.pop()
        # Lazy deletion: skip stale entries (a cheaper one was already used).
        if done[u] or cost > dist[u]:
            continue
        done[u] = True                 # dist[u] is final once u is popped
        for v, edge in graph.neighbors(u):
            # Relaxation: is going through u a cheaper way to reach v?
            new_cost = dist[u] + edge.weight
            if new_cost < dist[v]:
                dist[v] = new_cost
                prev[v] = u
                heap.push(new_cost, v)
    return dist, prev


# --------------------------------------------------------------
# SECTION: Path reconstruction
# --------------------------------------------------------------
# Turn the prev[] links from dijkstra() into an actual route with its
# Edge objects and totals.
def _cheapest_edge_between(graph, u, v):
    """Return the lowest-weight edge joining u and v, or None if none.

    The graph has at most one edge per pair, so this normally just finds
    that edge; picking the cheapest keeps the result correct even if a
    graph ever had parallel edges.
    """
    best = None
    for neighbor, edge in graph.neighbors(u):
        if neighbor == v and (best is None or edge.weight < best.weight):
            best = edge
    return best


def reconstruct_path(graph, prev, dist, source, target):
    """Build the PathResult from source to target using dijkstra()'s output.

    How:
      1. If target is unreachable (dist is infinity), return None.
      2. Follow prev[] from target back to source, collecting nodes.
      3. Reverse the list so it reads source -> target.
      4. For each consecutive pair, look up the edge and add its weight
         and km to the totals.

    Parameters: graph - the graph dijkstra() ran on; prev, dist - its
        output; source - the source it ran from; target - node index.
    Returns: PathResult, or None if no route exists or prev[] does not
        lead back to `source`.
    Time: O(path length x node degree).
    """
    if dist[target] == math.inf:
        return None
    # Walk prev[] back from target to source, then reverse.
    node_indices = [target]
    current = target
    while current != source:
        current = prev[current]
        if current == -1:
            return None               # prev[] was not built from this source
        node_indices.append(current)
    node_indices.reverse()

    edges = []
    total_cost = 0.0
    total_distance = 0.0
    for i in range(len(node_indices) - 1):
        edge = _cheapest_edge_between(graph, node_indices[i], node_indices[i + 1])
        edges.append(edge)
        total_cost += edge.weight
        total_distance += edge.distance_km
    return PathResult(node_indices, edges, round(total_cost, 2), round(total_distance, 2))


def shortest_path(graph, source, target):
    """Cheapest route from source to target: dijkstra() then reconstruct_path().

    Returns: PathResult, or None if target cannot be reached.
    Raises: IndexError if source is out of range.
    """
    dist, prev = dijkstra(graph, source)
    return reconstruct_path(graph, prev, dist, source, target)
