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
"""Delivery planning per truck type, and the "Recommend truck" ranking.

Layer: core (standard library only, no dict/set).
Called by: ui/state.py (Streamlit planner page) and main.py --selftest.

Key ideas:
  - Per-truck reweight: corridor costs depend on the truck (fuel use,
    payload, crew, fees), so each truck gets its own NEW weighted network
    via base_network.reweighted(...). The base network is never edited.
  - One contracted network: the MST is built once, for the fleet's
    planning truck, and stays the same whichever truck the user picks.
    Its corridors are then mapped onto each truck's graph by edge_id so
    the contracted route is priced with that truck's weights.
"""

from src import cost_model
from src.kruskal import MSTResult, kruskal_mst
from src.routing import compare_routes_via


# --------------------------------------------------------------
# SECTION: Result class
# --------------------------------------------------------------
# One truck's priced plan; recommend_truck() returns a sorted list of these.
class TruckOption:
    """One priced delivery plan for one truck type (plain attributes only)."""

    def __init__(self, truck_type, comparison, breakdown):
        """Store the truck name, its RouteComparison and its CostBreakdown."""
        self.truck_type = truck_type      # e.g. "10-wheeler"
        self.comparison = comparison      # RouteComparison, weights for this truck
        self.breakdown = breakdown        # CostBreakdown of comparison.cheapest

    def __repr__(self):
        """Short text form for debugging, e.g. TruckOption('6-wheeler', trips=2, total=...)."""
        return (f"TruckOption({self.truck_type!r}, trips={self.breakdown.trips}, "
                f"total={self.breakdown.total_cost:.2f})")


# --------------------------------------------------------------
# SECTION: Contracted corridors (planning truck MST, D-052)
# --------------------------------------------------------------
# Builds the contracted network once (planning truck) and re-points its
# corridors at another truck's graph so prices match that truck.
def planning_mst(base_network, config, rates):
    """MST of the network weighted for the fleet's planning truck.
    The contracted network does not change with the truck the user picks.

    Parameters: base_network - Network (not modified); config - cost
        settings with .planning_truck; rates - RateTables.
    Returns: MSTResult on the planning truck's graph.
    Raises: ValueError if the network is not connected.
    """
    planning_network = base_network.reweighted(config, rates, config.planning_truck)
    return kruskal_mst(planning_network.graph)


def map_onto_graph(mst, truck_graph):
    """Same corridors as `mst`, but the Edge objects of `truck_graph`.
    edge_id is the edge's position in edge_list(), so a list index finds it.
    Needed because subgraph_from_edges copies the weights it is given:
    without this the contracted route would be priced for the planning truck.

    Parameters: mst - MSTResult from planning_mst(); truck_graph - the
        same network reweighted for another truck.
    Returns: new MSTResult with the truck's edges and totals and an empty
        step list. Time: O(V), one list lookup per MST edge.
    """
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
# Reweight for the chosen truck, compare cheapest vs contracted routes,
# then price the cheapest route as whole truck trips.
def _plan_with_mst(base_network, config, rates, mst, source, via, target,
                   tons, truck_name):
    """Plan one delivery for one truck, reusing an already built MST.

    How:
      1. Reweight the base network for `truck_name` (a new network).
      2. Map the planning-truck MST onto that truck's graph by edge_id.
      3. compare_routes_via(): cheapest vs contracted-only route, both
         with this truck's weights (via may be None).
      4. Price the cheapest route with cost_model.trip_breakdown.

    Returns: TruckOption. Raises: ValueError if no route exists.
    """
    # Weights for the chosen truck on a NEW network; base_network is unchanged (D-018).
    truck_network = base_network.reweighted(config, rates, truck_name)
    contracted = map_onto_graph(mst, truck_network.graph)
    comparison = compare_routes_via(truck_network.graph, contracted, source, via, target)
    breakdown = cost_model.trip_breakdown(comparison.cheapest.edges, truck_network,
                                          tons, truck_name, rates, config)
    return TruckOption(truck_name, comparison, breakdown)


def _resolve_rates(base_network, rates):
    """Return `rates`, or the network's own rate tables when rates is None."""
    # rates None -> the tables the network was built with.
    if rates is None:
        return base_network.rates
    return rates


def plan_delivery(base_network, config, rates, source, via, target, tons, truck_name):
    """Plan and price one delivery with the truck the user picked.

    Parameters: base_network - Network (not modified); config - cost
        settings; rates - RateTables or None (use the network's);
        source, target - node indices; via - depot index or None;
        tons - order size; truck_name - truck type name.
    Returns: TruckOption.
    Raises: ValueError if tons <= 0 or no route exists.
    """
    if tons <= 0:
        raise ValueError("tons must be positive")
    rates = _resolve_rates(base_network, rates)
    mst = planning_mst(base_network, config, rates)
    return _plan_with_mst(base_network, config, rates, mst, source, via, target,
                          tons, truck_name)


# --------------------------------------------------------------
# SECTION: Recommend a truck (D-053)
# --------------------------------------------------------------
# Plans the same delivery with every truck type and ranks the results.
def option_order(option):
    """Sort key: cheapest total first; on a tie, fewer trips first."""
    return (option.breakdown.total_cost, option.breakdown.trips)


def recommend_truck(base_network, config, rates, source, via, target, tons):
    """Plan the delivery with every truck type and rank them.

    How: build the planning MST once, call _plan_with_mst() for each
    truck in the rate file's order, then sort by option_order().

    Parameters: same as plan_delivery() without truck_name.
    Returns: list of TruckOption, best first.
    Raises: ValueError if tons <= 0 or no route exists.
    """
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
