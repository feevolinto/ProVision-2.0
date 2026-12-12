# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        main.py
# Description: Command-line headless self-test (--selftest): builds
#              the network, runs Kruskal, one route comparison and the
#              cheapest-supplier finder, prints them, exits 0 or 1.
#              The dashboard itself runs with: streamlit run streamlit_app.py
# Group members: Feevol Into
# ==============================================================
#
# Usage (from the project root):
#   python3 main.py --selftest      headless check, exit code 0 (ok) / 1 (error)

import argparse
import sys
import traceback

from src.kruskal import kruskal_mst
from src.network import build_network
from src.routing import cheapest_supplier, compare_routes, order_total
from ui.formatters import comparison_text, km, peso, percent, tons
from ui.logic import pick_sample_route, same_route

SAMPLE_TONS = 10.0
NODE_TYPE_PLURALS = [("Supplier", "Suppliers"), ("Branch", "Branches"),
                     ("Depot", "Depots"), ("Project site", "Project sites")]


# --------------------------------------------------------------
# SECTION: Printing helpers
# --------------------------------------------------------------
def print_path(graph, path, indent="  "):
    indices = path.node_indices
    for leg in range(len(path.edges)):
        edge = path.edges[leg]
        print(f"{indent}{leg + 1}. {graph.name_of(indices[leg])} → {graph.name_of(indices[leg + 1])}")
        print(f"{indent}    {peso(edge.weight)}/ton, {km(edge.distance_km)}")


def print_kpis(graph, mst, network):
    """KPIs from src/metrics.py (imported lazily, D-032)."""
    try:
        from src.metrics import compute_kpis
    except ImportError:
        print("KPIs: src/metrics.py not available yet")
        return
    kpis = compute_kpis(graph, mst)
    print("KPIS (Overview page)")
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
def run_selftest(data_dir):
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
    print(f"Data:       {data_dir}/")
    if not connected:
        raise RuntimeError("network is not connected")

    print()
    mst = kruskal_mst(graph)
    print(f"MST: {len(mst.edges)} contracted corridors, "
          f"total {peso(mst.total_cost)}/ton, {km(mst.total_distance_km)}")
    if len(mst.edges) != graph.node_count() - 1:
        raise RuntimeError("MST does not have n - 1 edges")

    print()
    print_kpis(graph, mst, network)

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
def parse_arguments(argv):
    parser = argparse.ArgumentParser(
        description="ProVision 2.0 self-test. Run the dashboard with: "
                    "streamlit run streamlit_app.py")
    parser.add_argument("--selftest", action="store_true",
                        help="run a headless check and exit (0 = ok, 1 = error)")
    parser.add_argument("--data-dir", default="data",
                        help="folder with nodes.csv, edges.csv, config.json")
    return parser.parse_args(argv)


def use_utf8_output():
    """So '₱' prints on consoles that default to another encoding."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def main(argv=None):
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
