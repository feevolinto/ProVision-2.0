# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_network.py
# Description: Unit tests for src/network.py (real data build, lookup, reweighted).
# Group members: Feevol Into
# ==============================================================

import os
import shutil
import tempfile
import unittest

from src.cost_model import cost_per_ton
from src.data_loader import CostConfig, DataError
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
        self.assertEqual(self.network.lookup.size(), 15)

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
        dearer = CostConfig(old.diesel_price_php_per_liter + 20.0, old.truck_km_per_liter,
                            old.other_cost_php_per_km, old.payload_tons)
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
