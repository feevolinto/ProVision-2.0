# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_network.py
# Description: Unit tests for src/network.py (real data build, lookup,
#              per-truck weights D-052, reweighted).
# Group members: Feevol Into
# ==============================================================
"""Tests for build_network and the Network class in src/network.py.

On the real data they check 15 nodes / 22 corridors, that names (and
cities) are found through the hash table, the hand-computed ₱/ton weight
of the first corridor, and that reweighted() never edits the original.
On copied, deliberately broken data folders they check each DataError.
"""

import dataclasses
import os
import shutil
import tempfile
import unittest

from src.cost_model import edge_cost_per_ton
from src.data_loader import CorridorFee, CostConfig, DataError
from src.kruskal import kruskal_mst
from src.network import NodeInfo, build_network
from src.rates import RateTables

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


# --------------------------------------------------------------
# SECTION: Building from the real data
# --------------------------------------------------------------
# One network built once for the class, then inspected read-only.
class TestBuildNetworkRealData(unittest.TestCase):
    """build_network(data/): sizes, index alignment, hash-table lookup,
    city keys and road shapes."""

    @classmethod
    def setUpClass(cls):
        cls.network = build_network(DATA_DIR)

    def test_counts_and_connected(self):
        self.assertEqual(self.network.graph.node_count(), 15)
        self.assertEqual(self.network.graph.edge_count(), 22)
        self.assertTrue(self.network.graph.is_connected())

    def test_nodes_align_with_graph_indices(self):
        for index, record in enumerate(self.network.nodes):
            self.assertEqual(self.network.graph.name_of(index), record.name)

    def test_find_goes_through_hash_table(self):
        info = self.network.find("  davao MAIN   supply ")
        self.assertIsInstance(info, NodeInfo)
        self.assertEqual(info.record.node_type, "Supplier")
        self.assertIs(self.network.lookup.get("Davao Main Supply"), info)
        self.assertIsNone(self.network.find("Nowhere"))
        # 15 facility names + 15 cities + 4 short forms without " City" (D-024).
        self.assertEqual(self.network.lookup.size(), 34)

    def test_city_keys_share_the_facility_nodeinfo(self):
        davao = self.network.find("Davao Main Supply")
        self.assertIs(self.network.find("Davao City"), davao)
        self.assertIs(self.network.find("davao"), davao)
        cdo = self.network.find("Cagayan de Oro Supply Hub")
        self.assertIs(self.network.find(" CAGAYAN de oro "), cdo)
        self.assertEqual(self.network.find("Valencia").record.name, "Valencia Depot")
        self.assertIs(self.network.find("Zamboanga"), self.network.find("Zamboanga Branch"))
        self.assertIsNotNone(self.network.lookup.locate("Davao City"))
        self.assertNotEqual(self.network.lookup.locate("Davao City"),
                            self.network.lookup.locate("Davao Main Supply"))

    def test_reweighted_network_still_finds_city_keys(self):
        old = self.network.config
        dearer = dataclasses.replace(old, diesel_price_php_per_liter=old.diesel_price_php_per_liter + 5.0)
        new_network = self.network.reweighted(dearer)
        self.assertIs(new_network.find("davao").record,
                      self.network.find("Davao Main Supply").record)
        self.assertEqual(new_network.find("Valencia").record.name, "Valencia Depot")

    def test_indices_of_type(self):
        self.assertEqual(len(self.network.indices_of_type("Supplier")), 3)
        self.assertEqual(len(self.network.indices_of_type("Branch")), 5)
        self.assertEqual(len(self.network.indices_of_type("Depot")), 3)
        self.assertEqual(len(self.network.indices_of_type("Project site")), 4)

    def test_weights_follow_cost_model(self):
        self.assertEqual(self.network.truck_name, "10-wheeler")   # config.planning_truck
        assert_weights_for(self, self.network, "10-wheeler", self.network.rates,
                           self.network.config)

    def test_reweighted_returns_new_network_and_keeps_original(self):
        original_weights = [e.weight for e in self.network.graph.edge_list()]
        old = self.network.config
        dearer = dataclasses.replace(old, diesel_price_php_per_liter=old.diesel_price_php_per_liter + 20.0)
        new_network = self.network.reweighted(dearer)
        self.assertIsNot(new_network, self.network)
        self.assertIsNot(new_network.graph, self.network.graph)
        self.assertIs(new_network.config, dearer)
        self.assertIs(self.network.config, old)
        self.assertEqual([e.weight for e in self.network.graph.edge_list()], original_weights)
        for old_edge, new_edge in zip(self.network.graph.edge_list(),
                                      new_network.graph.edge_list()):
            self.assertIsNot(old_edge, new_edge)
            self.assertGreater(new_edge.weight, old_edge.weight)
        assert_weights_for(self, new_network, "10-wheeler", self.network.rates, dearer)
        self.assertIs(new_network.find("Butuan Branch").record,
                      self.network.find("Butuan Branch").record)


# --------------------------------------------------------------
# SECTION: Rate tables and per-truck weights (D-050, D-052)
# --------------------------------------------------------------
# Weights must match the cost model for the chosen truck and rates.
def assert_weights_for(test, network, truck_name, rates, config):
    """Fail `test` unless every edge weight of `network` equals
    edge_cost_per_ton for `truck_name` with `rates` and `config`."""
    graph = network.graph
    for edge in graph.edge_list():
        test.assertEqual(edge.weight, edge_cost_per_ton(
            edge.distance_km, graph.name_of(edge.u), graph.name_of(edge.v),
            truck_name, rates, config))


class TestRatesAndTrucks(unittest.TestCase):
    """Rate tables are attached, and reweighted() builds a new network for
    another truck or new rates while the original stays unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.network = build_network(DATA_DIR)

    def test_network_has_rate_tables(self):
        self.assertIsInstance(self.network.rates, RateTables)
        self.assertEqual(self.network.rates.truck_names(), ["6-wheeler", "10-wheeler", "Trailer"])
        self.assertIsInstance(self.network.config, CostConfig)
        self.assertFalse(hasattr(self.network, "truck_types"))

    def test_planning_truck_weights_and_mst_total(self):
        # Davao Main Supply - Tagum Branch, 55 km, 10-wheeler, fee 150:
        # (55 × (60/3.5 + 9 + 3300/400) + 150) ÷ 15 = 2041.607 ÷ 15 = 136.11
        first = self.network.graph.edge_list()[0]
        self.assertEqual(first.distance_km, 55)
        self.assertEqual(first.weight, 136.11)
        self.assertEqual(kruskal_mst(self.network.graph).total_cost, 4278.61)

    def test_reweighted_with_another_truck(self):
        original_weights = [e.weight for e in self.network.graph.edge_list()]
        trailer = self.network.reweighted(self.network.config, truck_name="Trailer")
        self.assertEqual(trailer.truck_name, "Trailer")
        self.assertEqual(self.network.truck_name, "10-wheeler")
        self.assertIs(trailer.rates, self.network.rates)
        self.assertEqual([e.weight for e in self.network.graph.edge_list()], original_weights)
        self.assertNotEqual([e.weight for e in trailer.graph.edge_list()], original_weights)
        assert_weights_for(self, trailer, "Trailer", self.network.rates, self.network.config)
        # truck_name None keeps the reweighted network's own truck.
        again = trailer.reweighted(trailer.config)
        self.assertEqual(again.truck_name, "Trailer")

    def test_reweighted_with_new_rates(self):
        fees = self.network.rates.fee_rows()
        first = fees[0]
        fees[0] = CorridorFee(first.from_name, first.to_name,
                              [("6-wheeler", 100.0), ("10-wheeler", 15000.0), ("Trailer", 250.0)])
        dear_rates = self.network.rates.with_overrides(fees=fees)
        new_network = self.network.reweighted(self.network.config, rates=dear_rates)
        self.assertIs(new_network.rates, dear_rates)
        self.assertEqual(new_network.truck_name, "10-wheeler")
        self.assertAlmostEqual(new_network.graph.edge_list()[0].weight
                               - self.network.graph.edge_list()[0].weight,
                               (15000 - 150) / 15, places=1)
        self.assertEqual(self.network.graph.edge_list()[0].weight, 136.11)

    def test_reweighted_unknown_truck(self):
        with self.assertRaises(DataError):
            self.network.reweighted(self.network.config, truck_name="Jeepney")


# --------------------------------------------------------------
# SECTION: Building from broken data
# --------------------------------------------------------------
# Each test copies data/ to a temp folder, breaks one thing, and expects
# build_network to fail (or, for city keys, to resolve names correctly).
class TestBuildNetworkBadData(unittest.TestCase):
    """DataError for unknown endpoints, duplicates, a disconnected graph or
    a bad planning truck; city-key priority rules."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        for file_name in ("nodes.csv", "edges.csv", "config.json", "trucks.csv",
                          "crew_rates.csv", "corridor_fees.csv"):
            shutil.copy(os.path.join(DATA_DIR, file_name), self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def append_edge(self, line):
        """Add a corridor to edges.csv and its fee row to corridor_fees.csv."""
        with open(os.path.join(self.temp_dir, "edges.csv"), "a", encoding="utf-8") as handle:
            handle.write(line)
        from_name, to_name = line.split(",")[:2]
        with open(os.path.join(self.temp_dir, "corridor_fees.csv"), "a",
                  encoding="utf-8") as handle:
            handle.write(f"{from_name},{to_name},100,150,250,estimate,false\n")

    def replace_in(self, file_name, old, new):
        """Replace text `old` with `new` inside the temp copy of `file_name`."""
        path = os.path.join(self.temp_dir, file_name)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text.replace(old, new))

    def test_unknown_node_in_edges(self):
        self.append_edge("Davao Main Supply,Atlantis Depot,10,false\n")
        with self.assertRaises(DataError) as context:
            build_network(self.temp_dir)
        self.assertIn("Atlantis Depot", str(context.exception))

    def test_city_name_is_not_a_facility_name(self):
        self.append_edge("Davao City,Mati Project Site,10,false\n")
        with self.assertRaises(DataError):
            build_network(self.temp_dir)

    def test_facility_name_wins_over_city_and_first_city_wins(self):
        # Extra nodes: one whose city equals an existing facility name, and one
        # sharing "Tagum" with Tagum Branch. Both are joined so the graph stays connected.
        nodes_path = os.path.join(self.temp_dir, "nodes.csv")
        with open(nodes_path, encoding="utf-8") as handle:
            header = handle.readline().rstrip("\n").split(",")
        def row(name, city):
            """Return one nodes.csv line for a Depot called `name` in `city`."""
            values = {"name": name, "node_type": "Depot", "city": city,
                      "province": "Davao del Norte", "lat": "7.4", "lon": "125.8",
                      "materials": "cement", "stock_capacity_tons": "100"}
            return ",".join(values.get(column, "") for column in header) + "\n"
        with open(nodes_path, "a", encoding="utf-8") as handle:
            handle.write(row("Panabo Depot", "Butuan Branch"))
            handle.write(row("Tagum North Depot", "Tagum"))
        self.append_edge("Panabo Depot,Tagum Branch,20,false\n")
        self.append_edge("Tagum North Depot,Tagum Branch,5,false\n")
        network = build_network(self.temp_dir)
        self.assertEqual(network.find("Butuan Branch").record.name, "Butuan Branch")
        self.assertEqual(network.find("Tagum").record.name, "Tagum Branch")
        self.assertEqual(network.find("Panabo Depot").record.name, "Panabo Depot")

    def test_duplicate_corridor(self):
        self.append_edge("Tagum Branch,Davao Main Supply,55,false\n")
        with self.assertRaises(DataError):
            build_network(self.temp_dir)

    def test_disconnected_graph(self):
        with open(os.path.join(self.temp_dir, "edges.csv"), "w", encoding="utf-8") as handle:
            handle.write("from_name,to_name,distance_km,verified\n"
                         "Davao Main Supply,Tagum Branch,55,false\n")
        with self.assertRaises(DataError):
            build_network(self.temp_dir)


    def test_planning_truck_must_be_in_trucks_csv(self):
        self.replace_in("config.json", '"planning_truck": "10-wheeler"',
                        '"planning_truck": "Jeepney"')
        with self.assertRaises(DataError) as context:
            build_network(self.temp_dir)
        self.assertIn("Jeepney", str(context.exception))

    def test_missing_fee_row_names_the_corridor(self):
        self.replace_in("corridor_fees.csv", "Koronadal Branch,General Santos Supply Yard,"
                        "100,150,250,estimate,false\n", "")
        with self.assertRaises(DataError) as context:
            build_network(self.temp_dir)
        self.assertIn("Koronadal Branch", str(context.exception))

    def test_missing_fee_column_names_the_truck(self):
        self.replace_in("trucks.csv", "Trailer,25,2.5,14.00,1,2,false\n",
                        "Trailer,25,2.5,14.00,1,2,false\nMini truck,3,8,4,1,0,false\n")
        with self.assertRaises(DataError) as context:
            build_network(self.temp_dir)
        self.assertIn("Mini truck", str(context.exception))
        self.assertIn("fee_mini_truck", str(context.exception))


if __name__ == "__main__":
    unittest.main()
