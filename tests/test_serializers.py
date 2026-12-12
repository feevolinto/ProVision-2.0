# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_serializers.py
# Description: Unit tests for src/serializers.py: every output must pass
#              json.dumps; tested on the real network and real results.
# Group members: Feevol Into
# ==============================================================

import json
import os
import unittest

from src.data_loader import CostConfig
from src.dijkstra import shortest_path
from src.kruskal import kruskal_mst
from src.network import build_network
from src.routing import compare_routes
from src.serializers import (comparison_to_json, edge_to_json, lookup_to_json,
                             mst_to_json, network_to_json, node_to_json,
                             path_to_json)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


# --------------------------------------------------------------
# SECTION: Tests on the real dataset
# --------------------------------------------------------------
class TestSerializersRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.network = build_network(DATA_DIR)
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)
        cls.source = cls.network.find("Davao Main Supply").index
        cls.target = cls.network.find("Dipolog Project Site").index

    def assert_json_round_trip(self, data):
        text = json.dumps(data)
        self.assertEqual(json.loads(text), data)

    def test_node_to_json(self):
        data = node_to_json(self.network.find("Valencia Depot"))
        self.assert_json_round_trip(data)
        self.assertEqual(data["name"], "Valencia Depot")
        self.assertEqual(data["type"], "Depot")
        self.assertIsInstance(data["materials"], list)
        for key in ("city", "province", "lat", "lon", "stock_capacity_tons", "index"):
            self.assertIn(key, data)

    def test_edge_to_json(self):
        edge = self.graph.edge_list()[0]
        data = edge_to_json(self.graph, edge)
        self.assert_json_round_trip(data)
        self.assertEqual(data["from"], self.graph.name_of(edge.u))
        self.assertEqual(data["weight_php_per_ton"], edge.weight)
        self.assertEqual(data["distance_km"], edge.distance_km)

    def test_network_to_json(self):
        data = network_to_json(self.network)
        self.assert_json_round_trip(data)
        self.assertEqual(len(data["nodes"]), 15)
        self.assertEqual(len(data["edges"]), 22)
        self.assertEqual(data["config"]["payload_tons"], self.network.config.payload_tons)
        for index, node in enumerate(data["nodes"]):
            self.assertEqual(node["index"], index)

    def test_mst_to_json(self):
        data = mst_to_json(self.graph, self.mst)
        self.assert_json_round_trip(data)
        self.assertEqual(len(data["edges"]), 14)
        self.assertEqual(len(data["steps"]), len(self.mst.steps))
        self.assertAlmostEqual(data["total_cost"], self.mst.total_cost)

    def test_path_to_json(self):
        path = shortest_path(self.graph, self.source, self.target)
        data = path_to_json(self.graph, path)
        self.assert_json_round_trip(data)
        self.assertEqual(data["nodes"][0], "Davao Main Supply")
        self.assertEqual(data["nodes"][-1], "Dipolog Project Site")
        self.assertEqual(len(data["edges"]), len(data["nodes"]) - 1)

    def test_comparison_to_json(self):
        comparison = compare_routes(self.graph, self.mst, self.source, self.target)
        data = comparison_to_json(self.graph, comparison)
        self.assert_json_round_trip(data)
        self.assertIn("cheapest", data)
        self.assertIn("contracted_only", data)
        self.assertGreaterEqual(data["extra_cost"], 0)

    def test_lookup_to_json_known_name(self):
        data = lookup_to_json(self.network, "  butuan   BRANCH ")
        self.assert_json_round_trip(data)
        self.assertEqual(data["name"], "Butuan Branch")
        self.assertIn("bucket_index", data)
        self.assertIn("chain_position", data)
        self.assertEqual((data["bucket_index"], data["chain_position"]),
                         self.network.lookup.locate("Butuan Branch"))

    def test_lookup_to_json_matched_key_kind(self):
        facility = lookup_to_json(self.network, "  butuan   BRANCH ")
        self.assertEqual(facility["matched_key_kind"], "facility")
        city = lookup_to_json(self.network, " DAVAO ")
        self.assert_json_round_trip(city)
        self.assertEqual(city["matched_key_kind"], "city")
        self.assertEqual(city["name"], "Davao Main Supply")
        self.assertEqual(city["normalized_key"], "davao")
        self.assertEqual((city["bucket_index"], city["chain_position"]),
                         self.network.lookup.locate(" DAVAO "))
        self.assertNotEqual((city["bucket_index"], city["chain_position"]),
                            self.network.lookup.locate("Davao Main Supply"))

    def test_lookup_to_json_unknown_name(self):
        self.assertIsNone(lookup_to_json(self.network, "Nowhere Depot"))

    def test_reweighted_network_serializes(self):
        config = self.network.config
        cheaper = type(config)(diesel_price_php_per_liter=config.diesel_price_php_per_liter / 2,
                               truck_km_per_liter=config.truck_km_per_liter,
                               other_cost_php_per_km=config.other_cost_php_per_km,
                               payload_tons=config.payload_tons)
        data = network_to_json(self.network.reweighted(cheaper))
        self.assert_json_round_trip(data)
        self.assertEqual(data["config"]["diesel_price_php_per_liter"],
                         cheaper.diesel_price_php_per_liter)


# --------------------------------------------------------------
# SECTION: CostConfig keyword construction (used by the GUI)
# --------------------------------------------------------------
class TestCostConfigKeywords(unittest.TestCase):
    def test_keyword_arguments(self):
        config = CostConfig(diesel_price_php_per_liter=60.0, truck_km_per_liter=3.5,
                            other_cost_php_per_km=25.0, payload_tons=10.0)
        self.assertEqual(config.payload_tons, 10.0)
        self.assertEqual(config.diesel_price_php_per_liter, 60.0)


if __name__ == "__main__":
    unittest.main()
