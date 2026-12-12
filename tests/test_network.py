# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_network.py
# Description: Unit tests for src/network.py (real data build, lookup, reweighted).
# Group members: Feevol Into
# ==============================================================

import dataclasses
import os
import shutil
import tempfile
import unittest

from src.cost_model import cost_per_ton
from src.data_loader import CostConfig, DataError, config_for_truck
from src.kruskal import kruskal_mst
from src.network import NodeInfo, build_network

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


class TestBuildNetworkRealData(unittest.TestCase):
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
        for edge in self.network.graph.edge_list():
            self.assertEqual(edge.weight, cost_per_ton(edge.distance_km, self.network.config))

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
            self.assertEqual(new_edge.weight, cost_per_ton(new_edge.distance_km, dearer))
        self.assertIs(new_network.find("Butuan Branch").record,
                      self.network.find("Butuan Branch").record)


# --------------------------------------------------------------
# SECTION: Split rates and truck types (D-042)
# --------------------------------------------------------------
class TestTruckTypesAndRates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.network = build_network(DATA_DIR)

    def test_default_rates_keep_every_weight_and_the_mst_total(self):
        # Before D-042 the config had one other rate of 25.0; the three split
        # rates (12 + 5 + 8) must give the same ₱/ton everywhere.
        weights = [e.weight for e in self.network.graph.edge_list()]
        self.assertEqual(weights, [154.52, 421.43, 309.05, 435.48, 309.05, 688.33,
                                   927.14, 323.1, 547.86, 252.86, 323.1, 407.38,
                                   646.19, 421.43, 772.62, 927.14, 646.19, 309.05,
                                   351.19, 154.52, 505.71, 463.57])
        self.assertEqual(kruskal_mst(self.network.graph).total_cost, 5071.21)

    def test_network_has_truck_types(self):
        names = [truck.name for truck in self.network.truck_types]
        self.assertEqual(names, ["6-wheeler", "10-wheeler", "Trailer"])
        self.assertEqual(self.network.config.truck_name, "10-wheeler")

    def test_reweighted_keeps_truck_types(self):
        trailer = self.network.truck_types[2]
        new_network = self.network.reweighted(config_for_truck(self.network.config, trailer))
        self.assertEqual(new_network.truck_types, self.network.truck_types)
        self.assertEqual(new_network.config.truck_name, "Trailer")
        self.assertEqual(self.network.config.truck_name, "10-wheeler")
        for edge in new_network.graph.edge_list():
            self.assertEqual(edge.weight, cost_per_ton(edge.distance_km, new_network.config))

    def test_config_is_a_costconfig(self):
        self.assertIsInstance(self.network.config, CostConfig)


class TestBuildNetworkBadData(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        for file_name in ("nodes.csv", "edges.csv", "config.json"):
            shutil.copy(os.path.join(DATA_DIR, file_name), self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def append_edge(self, line):
        with open(os.path.join(self.temp_dir, "edges.csv"), "a", encoding="utf-8") as handle:
            handle.write(line)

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


if __name__ == "__main__":
    unittest.main()
