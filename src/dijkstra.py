# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/dijkstra.py
# Description: Dijkstra's single-source cheapest paths with the
#              hand-built MinHeap (lazy deletion), plus path rebuild.
# Group members: Feevol Into
# ==============================================================

import math

from src.min_heap import MinHeap


# --------------------------------------------------------------
# SECTION: Result class
# --------------------------------------------------------------
class PathResult:
    def __init__(self, node_indices, edges, total_cost, total_distance_km):
        self.node_indices = node_indices      # source ... target
        self.edges = edges                    # edges in travel order
        self.total_cost = total_cost          # PHP/ton
        self.total_distance_km = total_distance_km


# --------------------------------------------------------------
# SECTION: Dijkstra
# --------------------------------------------------------------
def dijkstra(graph, source):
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
            new_cost = dist[u] + edge.weight
            if new_cost < dist[v]:
                dist[v] = new_cost
                prev[v] = u
                heap.push(new_cost, v)
    return dist, prev


# --------------------------------------------------------------
# SECTION: Path reconstruction
# --------------------------------------------------------------
def _cheapest_edge_between(graph, u, v):
    best = None
    for neighbor, edge in graph.neighbors(u):
        if neighbor == v and (best is None or edge.weight < best.weight):
            best = edge
    return best


def reconstruct_path(graph, prev, dist, source, target):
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
    dist, prev = dijkstra(graph, source)
    return reconstruct_path(graph, prev, dist, source, target)
