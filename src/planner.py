# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/planner.py
# Description: Delivery planner for one truck type (D-052) and the
#              "Recommend truck" comparison over every truck (D-053).
#              Reweights the network per truck, routes with our own
#              Dijkstra (cheapest vs contracted-only), and prices the
#              cheapest route with cost_model.trip_breakdown.
# Group members: Feevol Into
# ==============================================================

from src import cost_model
from src.kruskal import MSTResult, kruskal_mst
from src.routing import compare_routes_via


# --------------------------------------------------------------
# SECTION: Result class
# --------------------------------------------------------------
class TruckOption:
    """One priced delivery plan for one truck type (plain attributes only)."""

    def __init__(self, truck_type, comparison, breakdown):
        self.truck_type = truck_type      # e.g. "10-wheeler"
        self.comparison = comparison      # RouteComparison, weights for this truck
        self.breakdown = breakdown        # CostBreakdown of comparison.cheapest

    def __repr__(self):
        return (f"TruckOption({self.truck_type!r}, trips={self.breakdown.trips}, "
                f"total={self.breakdown.total_cost:.2f})")


# --------------------------------------------------------------
# SECTION: Contracted corridors (planning truck MST, D-052)
# --------------------------------------------------------------
def planning_mst(base_network, config, rates):
    """MST of the network weighted for the fleet's planning truck.
    The contracted network does not change with the truck the user picks."""
    planning_network = base_network.reweighted(config, rates, config.planning_truck)
    return kruskal_mst(planning_network.graph)


def map_onto_graph(mst, truck_graph):
    """Same corridors as `mst`, but the Edge objects of `truck_graph`.
    edge_id is the edge's position in edge_list(), so a list index finds it.
    Needed because subgraph_from_edges copies the weights it is given:
    without this the contracted route would be priced for the planning truck."""
    truck_edges = truck_graph.edge_list()
    edges = []
    total_cost = 0.0
    total_km = 0.0
    for planning_edge in mst.edges:
        edge = truck_edges[planning_edge.edge_id]
        edges.append(edge)
        total_cost += edge.weight
        total_km += edge.distance_km
    # Same corridors, so no Kruskal steps to replay here.
    return MSTResult(edges, round(total_cost, 2), round(total_km, 2), [])


# --------------------------------------------------------------
# SECTION: Plan one delivery
# --------------------------------------------------------------
def _plan_with_mst(base_network, config, rates, mst, source, via, target,
                   tons, truck_name):
    # Weights for the chosen truck on a NEW network; base_network is unchanged (D-018).
    truck_network = base_network.reweighted(config, rates, truck_name)
    contracted = map_onto_graph(mst, truck_network.graph)
    comparison = compare_routes_via(truck_network.graph, contracted, source, via, target)
    breakdown = cost_model.trip_breakdown(comparison.cheapest.edges, truck_network,
                                          tons, truck_name, rates, config)
    return TruckOption(truck_name, comparison, breakdown)


def _resolve_rates(base_network, rates):
    # rates None -> the tables the network was built with.
    if rates is None:
        return base_network.rates
    return rates


def plan_delivery(base_network, config, rates, source, via, target, tons, truck_name):
    if tons <= 0:
        raise ValueError("tons must be positive")
    rates = _resolve_rates(base_network, rates)
    mst = planning_mst(base_network, config, rates)
    return _plan_with_mst(base_network, config, rates, mst, source, via, target,
                          tons, truck_name)


# --------------------------------------------------------------
# SECTION: Recommend a truck (D-053)
# --------------------------------------------------------------
def option_order(option):
    """Sort key: cheapest total first; on a tie, fewer trips first."""
    return (option.breakdown.total_cost, option.breakdown.trips)


def recommend_truck(base_network, config, rates, source, via, target, tons):
    if tons <= 0:
        raise ValueError("tons must be positive")
    rates = _resolve_rates(base_network, rates)
    mst = planning_mst(base_network, config, rates)   # one MST shared by every truck
    options = []
    for truck_name in rates.truck_names():            # file order
        options.append(_plan_with_mst(base_network, config, rates, mst, source, via,
                                      target, tons, truck_name))
    # sorted() is stable: equal (total, trips) keep file order.
    return sorted(options, key=option_order)
