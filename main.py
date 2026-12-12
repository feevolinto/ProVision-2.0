# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        main.py
# Description: Entry point. Launches the Tkinter app, or runs a
#              headless self-test with --selftest.
# Group members: Feevol Into
# ==============================================================
#
# Usage (from the project root):
#   python3 main.py                 launch the app
#   python3 main.py --fixtures      launch the app on the small fake network
#   python3 main.py --selftest      headless check, exit code 0 (ok) / 1 (error)
#   python3 main.py --selftest --fixtures

import argparse
import sys
import traceback

from src import gui

# --------------------------------------------------------------
# SECTION: Phase switch
# --------------------------------------------------------------
# Phase 2 (G7): the app uses the real core (build_network, kruskal_mst,
# compare_routes, cheapest_supplier, order_total). The small fake
# network in src/gui_fixtures.py is only used with --fixtures.
USE_REAL_CORE = True


# --------------------------------------------------------------
# SECTION: Self-test
# --------------------------------------------------------------
def run_selftest(backend):
    """Build network, MST and one sample route; print a summary."""
    network = backend.network
    graph = network.graph
    print("SELF-TEST")
    for line in gui.format_network_summary(network, backend.source_label):
        print(line)
    if not graph.is_connected():
        raise RuntimeError("network is not connected")

    print()
    mst = backend.kruskal_mst(graph)
    print(f"MST: {len(mst.edges)} contracted corridors, "
          f"total {gui.format_php(mst.total_cost)}/ton, {gui.format_km(mst.total_distance_km)}")
    if len(mst.edges) != graph.node_count() - 1:
        raise RuntimeError("MST does not have n - 1 edges")

    # Sample route: a supplier/destination pair where the contracted-only
    # route differs from the cheapest one (if any), found by name
    # through the hash table like the GUI does.
    sample = gui.pick_sample_route(network, mst, backend.compare_routes)
    if sample is None:
        raise RuntimeError("no supplier/destination pair to test")
    _supplier_name, destination_name, comparison = sample
    tons = 10.0
    total = backend.order_total(comparison.cheapest, tons)
    print()
    for line in gui.format_route_result(graph, comparison, tons, total):
        print(line)

    # Cheapest supplier for the same destination.
    target = network.find(destination_name).index
    ranking = backend.cheapest_supplier(graph, target, network.indices_of_type("Supplier"))
    if not ranking:
        raise RuntimeError("no supplier reaches the sample destination")
    print()
    for line in gui.format_supplier_ranking(graph, target, ranking, tons, backend.order_total):
        print(line)
    print()
    print("SELF-TEST PASSED")


# --------------------------------------------------------------
# SECTION: Command line
# --------------------------------------------------------------
def parse_arguments(argv):
    parser = argparse.ArgumentParser(description="Mindanao Construction Supply Network")
    parser.add_argument("--selftest", action="store_true",
                        help="run a headless check and exit (0 = ok, 1 = error)")
    parser.add_argument("--fixtures", action="store_true",
                        help="use the small fake network in src/gui_fixtures.py")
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
    use_fixtures = arguments.fixtures or not USE_REAL_CORE
    if arguments.selftest:
        use_utf8_output()
        try:
            run_selftest(gui.load_backend(arguments.data_dir, use_fixtures))
        except Exception:
            traceback.print_exc()
            print("SELF-TEST FAILED")
            return 1
        return 0
    gui.run_app(arguments.data_dir, use_fixtures)
    return 0


if __name__ == "__main__":
    sys.exit(main())
