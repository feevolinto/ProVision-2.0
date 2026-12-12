# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_serializers.py
# Description: Unit tests for src/serializers.py: every output must pass
#              json.dumps; tested on the real network and real results.
# Group members: Feevol Into
# ==============================================================
"""Tests for the JSON-ready output of src/serializers.py.

Every function is run on the real network and real MST / route results,
and its output must survive json.dumps -> json.loads unchanged (D-018).
Also checks the plan export and the rate-table rows with CSV headers.
"""

import dataclasses
import json
import os
import unittest

from src.data_loader import CostConfig
from src.dijkstra import shortest_path
from src.kruskal import kruskal_mst
from src.network import build_network
from src.cost_model import trip_breakdown
from src.routing import compare_routes, compare_routes_via
from src.serializers import (breakdown_to_json, comparison_to_json, edge_to_json,
                             lookup_to_json, mst_to_json, network_to_json,
                             node_to_json, path_to_json, plan_to_json,
                             rate_tables_to_json)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


# --------------------------------------------------------------
# SECTION: Tests on the real dataset
# --------------------------------------------------------------
# Nodes, edges, network, MST, paths, comparisons and hash-table lookups.
class TestSerializersRealData(unittest.TestCase):
    """Each *_to_json function on real data: JSON-safe and correct fields."""

    @classmethod
    def setUpClass(cls):
        cls.network = build_network(DATA_DIR)
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)
        cls.source = cls.network.find("Davao Main Supply").index
        cls.target = cls.network.find("Dipolog Project Site").index

    def assert_json_round_trip(self, data):
        """Fail unless `data` turns into JSON text and back without change."""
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
        self.assertEqual(data["config"]["planning_truck"], "10-wheeler")
        self.assertEqual(data["truck"], "10-wheeler")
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
        cheaper = dataclasses.replace(
            config, diesel_price_php_per_liter=config.diesel_price_php_per_liter / 2)
        data = network_to_json(self.network.reweighted(cheaper))
        self.assert_json_round_trip(data)
        self.assertEqual(data["config"]["diesel_price_php_per_liter"],
                         cheaper.diesel_price_php_per_liter)


# --------------------------------------------------------------
# SECTION: CostConfig keyword construction (used by the UI)
# --------------------------------------------------------------
# The UI builds CostConfig with keywords and uses it as a cache key.
class TestCostConfigKeywords(unittest.TestCase):
    """CostConfig accepts keyword arguments and is hashable (frozen)."""

    def test_keyword_arguments(self):
        config = CostConfig(diesel_price_php_per_liter=60.0, average_speed_kph=40.0,
                            driving_hours_per_day=10.0, planning_truck="10-wheeler")
        self.assertEqual(config.diesel_price_php_per_liter, 60.0)
        self.assertEqual(config.average_speed_kph * config.driving_hours_per_day, 400.0)
        hash(config)   # frozen: the UI can use it as a cache key


# --------------------------------------------------------------
# SECTION: Delivery plan export (D-050)
# --------------------------------------------------------------
# The full plan dict the UI offers as a download.
class TestPlanToJson(unittest.TestCase):
    """plan_to_json: route, legs that sum to the breakdown, comparison, via."""

    @classmethod
    def setUpClass(cls):
        cls.network = build_network(DATA_DIR)
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)
        cls.source = cls.network.find("Davao Main Supply").index
        cls.via = cls.network.find("Valencia Depot").index
        cls.target = cls.network.find("Dipolog Project Site").index

    def test_breakdown_to_json_has_every_field(self):
        network = self.network
        breakdown = trip_breakdown(self.graph.edge_list()[:2], network, 20.0, "10-wheeler",
                                   network.rates, network.config)
        data = breakdown_to_json(breakdown)
        json.dumps(data)
        fields = ["truck_type", "tons", "trips", "route_km", "trip_days", "fuel_liters",
                  "fuel_cost", "driver_cost", "helper_cost", "meal_cost", "crew_cost",
                  "maintenance_cost", "tolls_fees_cost", "total_cost", "cost_per_ton"]
        self.assertEqual(sorted(data), sorted(fields))
        for name in fields:
            self.assertEqual(data[name], getattr(breakdown, name), msg=name)
        self.assertIsInstance(data["trips"], int)
        self.assertIsInstance(data["trip_days"], int)

    def test_plan_without_via(self):
        comparison = compare_routes(self.graph, self.mst, self.source, self.target)
        data = plan_to_json(self.network, comparison, 20)
        self.assertEqual(json.loads(json.dumps(data)), data)
        self.assertEqual(data["source"], "Davao Main Supply")
        self.assertIsNone(data["via"])
        self.assertEqual(data["target"], "Dipolog Project Site")
        self.assertEqual(data["truck"], "10-wheeler")
        self.assertEqual(data["config"], {"diesel_price_php_per_liter": 60.0,
                                          "average_speed_kph": 40.0,
                                          "driving_hours_per_day": 10.0,
                                          "planning_truck": "10-wheeler"})
        route_nodes = data["route"]["nodes"]
        self.assertEqual(len(data["legs"]), len(route_nodes) - 1)
        for position, leg in enumerate(data["legs"]):
            self.assertEqual(leg["from"], route_nodes[position])
            self.assertEqual(leg["to"], route_nodes[position + 1])
            self.assertEqual(leg["trips"], 2)
        for name in ("route_km", "fuel_cost", "crew_cost", "maintenance_cost",
                     "tolls_fees_cost", "total_cost"):
            self.assertAlmostEqual(sum(leg[name] for leg in data["legs"]),
                                   data["breakdown"][name], places=6, msg=name)
        self.assertAlmostEqual(data["breakdown"]["route_km"],
                               data["route"]["total_distance_km"], places=2)
        contracted = data["comparison"]["contracted_breakdown"]
        self.assertAlmostEqual(contracted["route_km"],
                               data["comparison"]["contracted_only"]["total_distance_km"],
                               places=2)

    def test_plan_with_via(self):
        comparison = compare_routes_via(self.graph, self.mst, self.source, self.via, self.target)
        data = plan_to_json(self.network, comparison, 16, via=self.via)
        json.dumps(data)
        self.assertEqual(data["via"], "Valencia Depot")
        self.assertIn("Valencia Depot", data["route"]["nodes"])
        self.assertAlmostEqual(sum(leg["total_cost"] for leg in data["legs"]),
                               data["breakdown"]["total_cost"], places=6)

    def test_plan_source_equals_target(self):
        comparison = compare_routes(self.graph, self.mst, self.source, self.source)
        data = plan_to_json(self.network, comparison, 20)
        json.dumps(data)
        self.assertEqual(data["legs"], [])
        self.assertEqual(data["breakdown"]["total_cost"], 0)

    def test_plan_for_another_truck_uses_its_name_and_rates(self):
        trailer = self.network.reweighted(self.network.config, truck_name="Trailer")
        comparison = compare_routes(trailer.graph, self.mst, self.source, self.target)
        data = plan_to_json(trailer, comparison, 20)
        json.dumps(data)
        self.assertEqual(data["truck"], "Trailer")
        self.assertEqual(data["breakdown"]["truck_type"], "Trailer")
        self.assertEqual(data["breakdown"]["trips"], 1)


# --------------------------------------------------------------
# SECTION: Rate tables export (D-050)
# --------------------------------------------------------------
# Downloaded rate rows must use the exact headers of the CSV files.
class TestRateTablesToJson(unittest.TestCase):
    """rate_tables_to_json rows match trucks.csv, crew_rates.csv and
    corridor_fees.csv headers."""

    def test_rows_have_exact_csv_headers(self):
        rates = build_network(DATA_DIR).rates
        data = rate_tables_to_json(rates)
        self.assertEqual(json.loads(json.dumps(data)), data)
        for key, file_name in (("trucks", "trucks.csv"), ("crew", "crew_rates.csv"),
                               ("fees", "corridor_fees.csv")):
            with open(os.path.join(DATA_DIR, file_name), encoding="utf-8") as handle:
                header = handle.readline().strip().split(",")
            for row in data[key]:
                self.assertEqual(list(row), header, msg=file_name)
        self.assertEqual(len(data["trucks"]), 3)
        self.assertEqual(len(data["crew"]), 2)
        self.assertEqual(len(data["fees"]), 22)
        self.assertEqual(data["trucks"][1]["truck_type"], "10-wheeler")
        self.assertEqual(data["trucks"][1]["helpers"], 2)
        self.assertEqual(data["fees"][0]["fee_10_wheeler"], 150.0)
        self.assertEqual(data["fees"][0]["verified"], "false")


if __name__ == "__main__":
    unittest.main()
