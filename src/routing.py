# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/routing.py
# Description: Route services: cheapest vs contracted-only route
#              (D-002), optional via-depot routing (D-041),
#              cheapest supplier finder (D-014), order total.
# Group members: Feevol Into
# ==============================================================
"""Route services built on top of Dijkstra.

Layer: core (standard library only, no dict/set).
Called by: src/planner.py (route comparison per truck), ui/results.py
(cheapest supplier) and main.py --selftest.

Key ideas:
  - Cheapest vs contracted-only: run Dijkstra twice, once on the full
    graph and once on a graph that holds only the MST (contracted)
    corridors, and report how much more the contracted route costs.
  - Via a depot: a route forced through a depot is two Dijkstra runs,
    source -> depot and depot -> target, joined end to end.
  - Cheapest supplier: one Dijkstra run from the destination covers
    every supplier, because roads work both ways.
No function here modifies the graph it is given.
"""

from src.dijkstra import PathResult, dijkstra, reconstruct_path, shortest_path


# --------------------------------------------------------------
# SECTION: Route comparison (D-002)
# --------------------------------------------------------------
# Compares the best possible route with the best route that uses only
# contracted (MST) corridors, so the user sees the price of contracting.
class RouteComparison:
    """Cheapest route vs contracted-only route for one order.

    Attributes:
      cheapest        - PathResult on the full graph.
      contracted_only - PathResult using MST corridors only.
      extra_cost      - contracted_only.total_cost - cheapest.total_cost
                        (PHP/ton, >= 0, rounded to 2 dp).
      extra_percent   - extra_cost as a percent of the cheapest cost.
    """

    def __init__(self, cheapest, contracted_only, extra_cost, extra_percent):
        """Store both routes and the difference as plain attributes."""
        self.cheapest = cheapest                  # PathResult on the full graph
        self.contracted_only = contracted_only    # PathResult on MST corridors only
        self.extra_cost = extra_cost              # contracted - cheapest (>= 0)
        self.extra_percent = extra_percent


def compare_routes(graph, mst, source, target):
    """Cheapest route on the full graph vs on contracted corridors only.

    How:
      1. Dijkstra on the full graph -> cheapest route.
      2. Build a new graph with the same nodes but only mst.edges
         (graph.subgraph_from_edges keeps each edge's edge_id).
      3. Dijkstra on that subgraph -> contracted-only route.
      4. Compute the difference with _comparison().
    The contracted route can never be cheaper, because it searches a
    subset of the same corridors.

    Parameters: graph - full graph; mst - MSTResult (only .edges used);
        source, target - node indices.
    Returns: RouteComparison.
    Raises: ValueError if either route does not exist;
        IndexError if source is out of range.
    """
    cheapest = shortest_path(graph, source, target)
    contracted_graph = graph.subgraph_from_edges(mst.edges)
    contracted = shortest_path(contracted_graph, source, target)
    if cheapest is None or contracted is None:
        raise ValueError("no route between the chosen nodes")

    return _comparison(cheapest, contracted)


def _comparison(cheapest, contracted):
    """Build a RouteComparison from two PathResults.

    extra_cost = contracted - cheapest; extra_percent = extra_cost as a
    percent of the cheapest cost, or 0.0 when the cheapest cost is 0
    (source == target) to avoid dividing by zero.
    """
    extra_cost = round(contracted.total_cost - cheapest.total_cost, 2)
    if cheapest.total_cost > 0:
        extra_percent = round(extra_cost / cheapest.total_cost * 100, 2)
    else:
        extra_percent = 0.0                       # source == target
    return RouteComparison(cheapest, contracted, extra_cost, extra_percent)


# --------------------------------------------------------------
# SECTION: Routing via a depot (D-041)
# --------------------------------------------------------------
# A delivery that must stop at a depot is two cheapest paths glued
# together: source -> depot, then depot -> target.
def route_via(graph, source, via, target):
    """Cheapest route from source to target that passes through `via`.

    How:
      1. If via is the source or the target, the stop adds nothing:
         return the plain cheapest path.
      2. Dijkstra source -> via, and Dijkstra via -> target.
      3. Join the node lists (dropping the repeated depot) and the edge
         lists; add up the totals.
    The result may visit a node twice (e.g. go out to the depot and come
    back the same way); that is the true cost of the forced stop.

    Parameters: graph; source, via, target - node indices.
    Returns: PathResult, or None if either half has no route.
    """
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
    """Like compare_routes(), but both routes must pass through `via`.

    How: route_via() on the full graph and route_via() on the
    contracted-only subgraph, then _comparison(). With via = None this
    is exactly compare_routes().

    Parameters: graph; mst - MSTResult (or any object with .edges);
        source, target - node indices; via - node index or None.
    Returns: RouteComparison.
    Raises: ValueError if either route does not exist.
    """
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
# Ranks suppliers by delivered cost to one destination using a single
# Dijkstra run started at the destination.
def _reversed_path(path):
    """Turn a destination->supplier path into supplier->destination.

    Returns a new PathResult with the node and edge lists reversed; the
    totals are unchanged because every corridor costs the same both ways.
    """
    nodes = list(path.node_indices)
    nodes.reverse()
    edges = list(path.edges)
    edges.reverse()
    return PathResult(nodes, edges, path.total_cost, path.total_distance_km)


def _path_cost(pair):
    """Sort key for a (supplier_index, PathResult) pair: cost, then index."""
    return (pair[1].total_cost, pair[0])


def cheapest_supplier(graph, destination, supplier_indices):
    """Rank suppliers by cheapest delivered cost to `destination`.

    How:
      1. Run Dijkstra once from the destination (valid because the
         graph is undirected: cost A->B equals cost B->A).
      2. For each supplier, rebuild the destination -> supplier path and
         reverse it so it reads supplier -> destination.
      3. Leave out unreachable suppliers; sort by cost, then index.

    Parameters: graph; destination - node index; supplier_indices -
        list of node indices.
    Returns: list of (supplier_index, PathResult), cheapest first.
    Time: one Dijkstra run, O((V + E) log E), plus one path rebuild per supplier.
    """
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
# Route weights are per ton, so an order's cost is weight x tons.
def order_total(path, tons):
    """Total cost of shipping `tons` along `path`.

    Parameters: path - PathResult; tons - order size (> 0).
    Returns: path.total_cost * tons, rounded to 2 dp (PHP).
    Raises: ValueError if tons <= 0.
    """
    if tons <= 0:
        raise ValueError("tons must be positive")
    return round(path.total_cost * tons, 2)
