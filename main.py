# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        main.py
# Description: Command-line headless self-test (--selftest): builds
#              the network, runs Kruskal on the planning truck (D-052),
#              one route comparison, the trip-based cost breakdown from
#              the rate tables (D-050, src.planner), Recommend truck
#              (D-053), a via-depot route (D-041) and the cheapest-
#              supplier finder, prints them, exits 0 or 1.
#              Standard library + src/ + pure ui helpers.
#              The dashboard itself runs with: streamlit run streamlit_app.py
# Group members: Feevol Into
# ==============================================================
#
# Usage (from the project root):
#   python3 main.py --selftest      headless check, exit code 0 (ok) / 1 (error)
"""Headless self-test of the whole core, run from the command line.

`python3 main.py --selftest` builds the network from data/, runs every
algorithm once and prints the results, so the core can be checked without
a browser or Streamlit (the verification gate runs it after every change).
It calls the same core functions the dashboard uses: build_network and
network.find (hash table), kruskal_mst, compare_routes and
cheapest_supplier (Dijkstra), plan_delivery / recommend_truck (rate
tables) and compute_kpis. Text is formatted with the pure ui/ helpers, so
the console shows the same numbers as the page. Any failed check raises
an error; main() turns that into exit code 1.
"""

import argparse
import sys
import traceback

from src.kruskal import kruskal_mst
from src.network import build_network
from src.planner import plan_delivery, recommend_truck
from src.routing import cheapest_supplier, compare_routes, order_total
from ui.formatters import comparison_text, km, peso, percent, tons, trips_days_text
from ui.logic import pick_sample_route, same_route

# Order size for the sample route, the Plan panel's default plan, and the
# node-type labels for the counts printed at the top.
SAMPLE_TONS = 10.0
DEFAULT_PLAN = ("Davao Main Supply", "Butuan Branch", 20.0)    # the page's defaults
NODE_TYPE_PLURALS = [("Supplier", "Suppliers"), ("Branch", "Branches"),
                     ("Depot", "Depots"), ("Project site", "Project sites")]


# --------------------------------------------------------------
# SECTION: Printing helpers
# --------------------------------------------------------------
# Print a Dijkstra path, a trip cost breakdown, the default plan and the
# KPIs. Each helper only prints values the core already computed.
def print_path(graph, path, indent="  "):
    """Print each leg of a Dijkstra path as "1. A → B" with its ₱/ton
    (the edge weight) and km."""
    indices = path.node_indices
    for leg in range(len(path.edges)):
        edge = path.edges[leg]
        print(f"{indent}{leg + 1}. {graph.name_of(indices[leg])} → {graph.name_of(indices[leg + 1])}")
        print(f"{indent}    {peso(edge.weight)}/ton, {km(edge.distance_km)}")


def print_breakdown(breakdown, indent="  "):
    """Print a CostBreakdown from src.planner: truck, trips × days, fuel,
    crew, maintenance, tolls & fees and the total."""
    print(f"{indent}Truck:        {breakdown.truck_type}")
    print(f"{indent}Trips × days: {trips_days_text(breakdown.trips, breakdown.trip_days)}")
    print(f"{indent}Fuel:         {peso(breakdown.fuel_cost)} ({breakdown.fuel_liters:,.1f} L)")
    print(f"{indent}Crew:         {peso(breakdown.crew_cost)} (driver "
          f"{peso(breakdown.driver_cost)}, helpers {peso(breakdown.helper_cost)}, "
          f"meals {peso(breakdown.meal_cost)})")
    print(f"{indent}Maintenance:  {peso(breakdown.maintenance_cost)}")
    print(f"{indent}Tolls & fees: {peso(breakdown.tolls_fees_cost)}")
    print(f"{indent}Total:        {peso(breakdown.total_cost)} "
          f"({peso(breakdown.cost_per_ton)}/ton)")


def print_default_plan(network):
    """The page's default plan priced with the planning truck (src.planner),
    the same order via the first depot, and Recommend truck."""
    source_name, target_name, order_tons = DEFAULT_PLAN
    source = network.find(source_name)
    target = network.find(target_name)
    if source is None or target is None:
        print("DEFAULT PLAN: hubs not in this data set, skipped")
        return
    config = network.config
    rates = network.rates
    truck_name = config.planning_truck
    option = plan_delivery(network, config, rates, source.index, None, target.index,
                           order_tons, truck_name)
    breakdown = option.breakdown
    # Check: the four cost parts must add up to the total (to the centavo).
    if abs(breakdown.total_cost - (breakdown.fuel_cost + breakdown.crew_cost
                                   + breakdown.maintenance_cost
                                   + breakdown.tolls_fees_cost)) > 0.01:
        raise RuntimeError("cost breakdown parts do not add up to the total")
    print(f"DEFAULT PLAN: {source_name} → {target_name}, {tons(order_tons)}, "
          f"{truck_name}, {km(breakdown.route_km)}")
    print_breakdown(breakdown)
    depots = network.indices_of_type("Depot")
    if depots:
        via = depots[0]
        via_option = plan_delivery(network, config, rates, source.index, via, target.index,
                                   order_tons, truck_name)
        print(f"  Via {network.graph.name_of(via)}: {km(via_option.breakdown.route_km)}, "
              f"{peso(via_option.breakdown.total_cost)}")
    options = recommend_truck(network, config, rates, source.index, None, target.index,
                              order_tons)
    if len(options) != len(rates.truck_names()):
        raise RuntimeError("recommend_truck did not price every truck type")
    print(f"RECOMMEND TRUCK ({tons(order_tons)}, cheapest first)")
    for option in options:
        mark = "  <- recommended" if option is options[0] else ""
        print(f"  {option.truck_type:<11} {option.breakdown.trips} trip(s), "
              f"{peso(option.breakdown.total_cost)} ({peso(option.breakdown.cost_per_ton)}/ton)"
              f"{mark}")


def print_kpis(graph, mst, network):
    """Print the KPIs from compute_kpis (src/metrics.py). The import sits
    inside the function (D-032) so the rest of the self-test still runs if
    that module cannot be imported."""
    try:
        from src.metrics import compute_kpis
    except ImportError:
        print("KPIs: src/metrics.py not available yet")
        return
    kpis = compute_kpis(graph, mst)
    print("KPIS (stat strip and Network plan)")
    print(f"  Nodes:                    {kpis.node_count}")
    print(f"  Corridors:                {kpis.corridor_count}")
    print(f"  Cost of all corridors:    {peso(kpis.all_corridors_cost)}/ton")
    print(f"  Contracted network cost:  {peso(kpis.contracted_cost)}/ton")
    print(f"  Savings:                  {peso(kpis.savings)} ({percent(kpis.savings_percent)})")
    print(f"  Average ₱/ton/corridor:   {peso(kpis.average_cost_per_ton)}/ton")
    print(f"  Contracted network km:    {km(kpis.contracted_km)}")
    print(f"  Diesel price:             {peso(network.config.diesel_price_php_per_liter)}/L")


# --------------------------------------------------------------
# SECTION: Self-test
# --------------------------------------------------------------
# Runs the checks in order: network, MST, KPIs, default plan, one route
# comparison and the cheapest-supplier ranking. Raises RuntimeError on the
# first check that fails.
def run_selftest(data_dir):
    """Build the network from data_dir and run and print every core
    algorithm once. Raises an exception if any check fails."""
    network = build_network(data_dir)
    graph = network.graph
    print("SELF-TEST")
    print("NETWORK")
    print(f"Nodes:      {graph.node_count()}")
    print(f"Corridors:  {graph.edge_count()}")
    connected = graph.is_connected()
    print(f"Connected:  {'yes' if connected else 'NO'}")
    for node_type, plural in NODE_TYPE_PLURALS:
        print(f"  {plural + ':':<15}{len(network.indices_of_type(node_type))}")
    print(f"Diesel:     {peso(network.config.diesel_price_php_per_liter)}/L")
    print(f"Trucks:     {', '.join(network.rates.truck_names())}")
    print(f"Planning truck: {network.truck_name} (contracted network weights, D-052)")
    print(f"Data:       {data_dir}/")
    if not connected:
        raise RuntimeError("network is not connected")

    # Kruskal: a spanning tree of n hubs always has n - 1 corridors.
    print()
    mst = kruskal_mst(graph)
    print(f"MST ({network.truck_name}): {len(mst.edges)} contracted corridors, "
          f"total {peso(mst.total_cost)}/ton, {km(mst.total_distance_km)}")
    if len(mst.edges) != graph.node_count() - 1:
        raise RuntimeError("MST does not have n - 1 edges")

    print()
    print_kpis(graph, mst, network)
    print()
    print_default_plan(network)

    # Sample route: names resolved through the hash table like the pages do.
    sample = pick_sample_route(network, mst, compare_routes)
    if sample is None:
        raise RuntimeError("no supplier/destination pair to test")
    supplier_name, destination_name, comparison = sample
    cheapest = comparison.cheapest
    contracted = comparison.contracted_only
    print()
    print(f"CHEAPEST ROUTE: {supplier_name} → {destination_name}")
    print_path(graph, cheapest)
    print(f"Total: {peso(cheapest.total_cost)}/ton, {km(cheapest.total_distance_km)}")
    print(f"Order: {tons(SAMPLE_TONS)} × {peso(cheapest.total_cost)}/ton"
          f" = {peso(order_total(cheapest, SAMPLE_TONS))} total")
    print()
    print(comparison_text(contracted.total_cost, comparison.extra_cost, comparison.extra_percent))
    if same_route(cheapest, contracted):
        print("  Same route: every leg is already a contracted corridor.")
    else:
        print("  Contracted-only route (dashed on map):")
        print_path(graph, contracted)
        print(f"  {km(contracted.total_distance_km)}")

    # Cheapest supplier for the same destination.
    target = network.find(destination_name).index
    ranking = cheapest_supplier(graph, target, network.indices_of_type("Supplier"))
    if not ranking:
        raise RuntimeError("no supplier reaches the sample destination")
    print()
    print(f"CHEAPEST SUPPLIER for {destination_name} (order of {tons(SAMPLE_TONS)})")
    rank = 1
    for supplier_index, path in ranking:
        print(f"  {rank}. {graph.name_of(supplier_index)}")
        print(f"      {peso(path.total_cost)}/ton, {km(path.total_distance_km)},"
              f" {peso(order_total(path, SAMPLE_TONS))} total")
        rank += 1
    print()
    print("SELF-TEST PASSED")


# --------------------------------------------------------------
# SECTION: Command line
# --------------------------------------------------------------
# Read the flags, run the self-test, and turn its result into an exit code.
def parse_arguments(argv):
    """Read --selftest and --data-dir from argv (None = the real command
    line). Returns the argparse namespace."""
    parser = argparse.ArgumentParser(
        description="ProVision 2.0 self-test. Run the dashboard with: "
                    "streamlit run streamlit_app.py")
    parser.add_argument("--selftest", action="store_true",
                        help="run a headless check and exit (0 = ok, 1 = error)")
    parser.add_argument("--data-dir", default="data",
                        help="folder with nodes.csv, edges.csv, config.json and the rate tables")
    return parser.parse_args(argv)


def use_utf8_output():
    """So '₱' prints on consoles that default to another encoding."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def main(argv=None):
    """Entry point. Without --selftest, print how to run the app. With it,
    run the self-test and return 0 if it passed, 1 (with the traceback)
    if anything failed."""
    arguments = parse_arguments(argv)
    if not arguments.selftest:
        print("ProVision 2.0 dashboard: streamlit run streamlit_app.py")
        print("Headless check:          python3 main.py --selftest")
        return 0
    use_utf8_output()
    try:
        run_selftest(arguments.data_dir)
    except Exception:
        traceback.print_exc()
        print("SELF-TEST FAILED")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
