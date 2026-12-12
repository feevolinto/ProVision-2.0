# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/routing.py
# Description: Route services: cheapest vs contracted-only route
#              (D-002), optional via-depot routing (D-041),
#              cheapest supplier finder (D-014), order total.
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

    return _comparison(cheapest, contracted)


def _comparison(cheapest, contracted):
    extra_cost = round(contracted.total_cost - cheapest.total_cost, 2)
    if cheapest.total_cost > 0:
        extra_percent = round(extra_cost / cheapest.total_cost * 100, 2)
    else:
        extra_percent = 0.0                       # source == target
    return RouteComparison(cheapest, contracted, extra_cost, extra_percent)


# --------------------------------------------------------------
# SECTION: Routing via a depot (D-041)
# --------------------------------------------------------------
def route_via(graph, source, via, target):
    # Depot equal to an endpoint adds nothing: plain cheapest path.
    if via == source or via == target:
        return shortest_path(graph, source, target)
    first = shortest_path(graph, source, via)       # Dijkstra half 1
    second = shortest_path(graph, via, target)      # Dijkstra half 2
    if first is None or second is None:
        return None                                 # depot cut off from an endpoint
    # second.node_indices starts with via, so skip it to avoid repeating the depot.
    nodes = list(first.node_indices) + list(second.node_indices)[1:]
    edges = list(first.edges) + list(second.edges)  # same Edge objects: edge_id kept
    total_cost = round(first.total_cost + second.total_cost, 2)
    total_km = round(first.total_distance_km + second.total_distance_km, 2)
    return PathResult(nodes, edges, total_cost, total_km)


def compare_routes_via(graph, mst, source, via, target):
    if via is None:
        return compare_routes(graph, mst, source, target)
    cheapest = route_via(graph, source, via, target)
    contracted_graph = graph.subgraph_from_edges(mst.edges)
    contracted = route_via(contracted_graph, source, via, target)
    if cheapest is None or contracted is None:
        raise ValueError("no route between the chosen nodes")
    return _comparison(cheapest, contracted)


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
