# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/routing.py
# Description: Route services: cheapest vs contracted-only route
#              (D-002), cheapest supplier finder (D-014), order total.
# Group members: Feevol Into
# ==============================================================

from src.dijkstra import PathResult, dijkstra, reconstruct_path, shortest_path


# --------------------------------------------------------------
# SECTION: Route comparison (D-002)
# --------------------------------------------------------------
class RouteComparison:
    def __init__(self, cheapest, contracted_only, extra_cost, extra_percent):
        self.cheapest = cheapest                  # PathResult on the full graph
        self.contracted_only = contracted_only    # PathResult on MST corridors only
        self.extra_cost = extra_cost              # contracted - cheapest (>= 0)
        self.extra_percent = extra_percent


def compare_routes(graph, mst, source, target):
    cheapest = shortest_path(graph, source, target)
    contracted_graph = graph.subgraph_from_edges(mst.edges)
    contracted = shortest_path(contracted_graph, source, target)
    if cheapest is None or contracted is None:
        raise ValueError("no route between the chosen nodes")

    extra_cost = round(contracted.total_cost - cheapest.total_cost, 2)
    if cheapest.total_cost > 0:
        extra_percent = round(extra_cost / cheapest.total_cost * 100, 2)
    else:
        extra_percent = 0.0                       # source == target
    return RouteComparison(cheapest, contracted, extra_cost, extra_percent)


# --------------------------------------------------------------
# SECTION: Cheapest supplier (D-014)
# --------------------------------------------------------------
def _reversed_path(path):
    """Turn a destination->supplier path into supplier->destination."""
    nodes = list(path.node_indices)
    nodes.reverse()
    edges = list(path.edges)
    edges.reverse()
    return PathResult(nodes, edges, path.total_cost, path.total_distance_km)


def _path_cost(pair):
    return (pair[1].total_cost, pair[0])


def cheapest_supplier(graph, destination, supplier_indices):
    # The graph is undirected, so one Dijkstra run from the destination
    # gives the cheapest cost from every supplier to it.
    dist, prev = dijkstra(graph, destination)
    results = []
    for supplier in supplier_indices:
        path = reconstruct_path(graph, prev, dist, destination, supplier)
        if path is not None:                      # unreachable suppliers are left out
            results.append((supplier, _reversed_path(path)))
    # Cheapest first; ties broken by supplier index.
    return sorted(results, key=_path_cost)


# --------------------------------------------------------------
# SECTION: Order total
# --------------------------------------------------------------
def order_total(path, tons):
    if tons <= 0:
        raise ValueError("tons must be positive")
    return round(path.total_cost * tons, 2)
