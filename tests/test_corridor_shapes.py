# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_corridor_shapes.py
# Description: Tests for road shapes (D-030): load_corridor_shapes, the
#              optional 'via' column, Edge.edge_id, Network.shape_of and
#              the serializer "edge_id"/"shape" fields.
# Group members: Feevol Into
# ==============================================================
"""Tests for the road shapes used to draw corridors (D-030).

They check the real corridor_shapes.geojson (one shape per corridor, ends
near the facilities, inside Mindanao), GeoJSON parsing and its errors, the
optional 'via' column of edges.csv, edge_id surviving copies, and
Network.shape_of with its straight-line fallback.
"""

import json
import math
import os
import shutil
import tempfile
import unittest

from src.data_loader import CorridorShape, DataError, load_corridor_shapes, load_edges
from src.graph import Graph
from src.network import build_network
from src.serializers import edge_to_json, network_to_json

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
SHAPES_PATH = os.path.join(DATA_DIR, "corridor_shapes.geojson")


# --------------------------------------------------------------
# SECTION: Helpers
# --------------------------------------------------------------
# A distance check for shape endpoints and a data-folder copy with no shapes.
def distance_km(a, b):
    """Haversine distance between two (lat, lon) points."""
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def copy_data_without_shapes(target_dir):
    """Copy every data file except corridor_shapes.geojson into `target_dir`,
    so build_network there must fall back to straight lines."""
    for name in ("nodes.csv", "edges.csv", "config.json", "trucks.csv",
                 "crew_rates.csv", "corridor_fees.csv"):
        shutil.copy(os.path.join(DATA_DIR, name), os.path.join(target_dir, name))


# --------------------------------------------------------------
# SECTION: Loading the shapes file
# --------------------------------------------------------------
# The real file (skipped if not fetched yet) and small hand-written files.
@unittest.skipUnless(os.path.isfile(SHAPES_PATH), "corridor_shapes.geojson not fetched yet")
class TestRealShapesFile(unittest.TestCase):
    """The fetched data/corridor_shapes.geojson matches the 22 corridors."""

    @classmethod
    def setUpClass(cls):
        cls.shapes = load_corridor_shapes(SHAPES_PATH)
        cls.network = build_network(DATA_DIR)

    def test_loads_one_shape_per_corridor(self):
        self.assertEqual(len(self.shapes), 22)
        for shape in self.shapes:
            self.assertIsInstance(shape, CorridorShape)
            self.assertGreaterEqual(len(shape.coordinates), 2)
            self.assertIsInstance(shape.coordinates[0], tuple)
            self.assertGreater(shape.source_km, 0)

    def test_every_edge_has_a_real_shape(self):
        for edge in self.network.graph.edge_list():
            self.assertIsNotNone(self.network.shapes[edge.edge_id])

    def test_shape_endpoints_match_node_coordinates_within_1_km(self):
        for edge in self.network.graph.edge_list():
            points = self.network.shape_of(edge)
            start = self.network.nodes[edge.u]
            end = self.network.nodes[edge.v]
            self.assertLess(distance_km(points[0], (start.lat, start.lon)), 1.0)
            self.assertLess(distance_km(points[-1], (end.lat, end.lon)), 1.0)

    def test_shapes_are_in_mindanao(self):
        for shape in self.shapes:
            for lat, lon in shape.coordinates:
                self.assertTrue(5.0 < lat < 10.5 and 121.5 < lon < 127.0)


class TestLoadCorridorShapes(unittest.TestCase):
    """load_corridor_shapes on temp files: missing, good, and malformed."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp_dir.name, "shapes.geojson")

    def tearDown(self):
        self.temp_dir.cleanup()

    def write(self, data):
        """Write `data` (a str, or a dict saved as JSON) to the temp shapes file."""
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(data if isinstance(data, str) else json.dumps(data))

    def test_missing_file_gives_empty_list(self):
        self.assertEqual(load_corridor_shapes(os.path.join(self.temp_dir.name, "nope")), [])

    def test_converts_lon_lat_to_lat_lon(self):
        self.write({"type": "FeatureCollection", "features": [{
            "type": "Feature",
            "properties": {"from_name": "A", "to_name": "B", "source_km": 12.5},
            "geometry": {"type": "LineString",
                         "coordinates": [[125.6, 7.0], [125.7, 7.1], [125.8, 7.4]]}}]})
        shapes = load_corridor_shapes(self.path)
        self.assertEqual(len(shapes), 1)
        self.assertEqual(shapes[0].coordinates[0], (7.0, 125.6))
        self.assertEqual(shapes[0].coordinates[-1], (7.4, 125.8))
        self.assertEqual(shapes[0].source_km, 12.5)

    def test_invalid_json_raises(self):
        self.write("{not json")
        with self.assertRaises(DataError):
            load_corridor_shapes(self.path)

    def test_non_linestring_raises(self):
        self.write({"type": "FeatureCollection", "features": [{
            "type": "Feature", "properties": {"from_name": "A", "to_name": "B"},
            "geometry": {"type": "Point", "coordinates": [125.6, 7.0]}}]})
        with self.assertRaises(DataError):
            load_corridor_shapes(self.path)


# --------------------------------------------------------------
# SECTION: Optional 'via' column
# --------------------------------------------------------------
# Waypoints that steer the road fetch tool; costs ignore them.
class TestViaColumn(unittest.TestCase):
    """load_edges parses 'lat,lon;lat,lon', allows it empty or absent,
    and rejects malformed text."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp_dir.name, "edges.csv")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_via_absent_means_no_waypoints(self):
        for edge in load_edges(os.path.join(DATA_DIR, "edges.csv")):
            self.assertIsInstance(edge.via, list)

    def test_via_parsed_and_empty_allowed(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write('from_name,to_name,distance_km,verified,via\n'
                         'A,B,10,false,"7.1,125.2;7.2,125.3"\n'
                         'B,C,20,false,\n')
        edges = load_edges(self.path)
        self.assertEqual(edges[0].via, [(7.1, 125.2), (7.2, 125.3)])
        self.assertEqual(edges[1].via, [])
        self.assertEqual(edges[0].distance_km, 10)

    def test_bad_via_raises(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write('from_name,to_name,distance_km,verified,via\n'
                         'A,B,10,false,7.1\n')
        with self.assertRaises(DataError):
            load_edges(self.path)


# --------------------------------------------------------------
# SECTION: edge_id
# --------------------------------------------------------------
# edge_id is how any copied edge finds its road shape again.
class TestEdgeId(unittest.TestCase):
    """edge_id equals edge_list() position and survives copy and subgraph."""

    def setUp(self):
        self.graph = Graph()
        for name in "ABCD":
            self.graph.add_node(name)
        self.graph.add_edge(0, 1, 5.0, 10.0)
        self.graph.add_edge(1, 2, 6.0, 12.0)
        self.graph.add_edge(2, 3, 7.0, 14.0)

    def test_edge_id_is_position_in_edge_list(self):
        for position, edge in enumerate(self.graph.edge_list()):
            self.assertEqual(edge.edge_id, position)

    def test_copy_keeps_edge_ids(self):
        ids = [edge.edge_id for edge in self.graph.copy().edge_list()]
        self.assertEqual(ids, [0, 1, 2])

    def test_subgraph_keeps_original_edge_ids(self):
        original = self.graph.edge_list()
        subgraph = self.graph.subgraph_from_edges([original[2], original[0]])
        self.assertEqual([edge.edge_id for edge in subgraph.edge_list()], [2, 0])


# --------------------------------------------------------------
# SECTION: Network.shape_of and serializers
# --------------------------------------------------------------
# What the map actually draws for each edge.
class TestShapeOf(unittest.TestCase):
    """shape_of: straight-line fallback, u -> v order, kept by reweighted,
    and exposed through edge_to_json / network_to_json."""

    def test_fallback_is_straight_line_when_file_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            copy_data_without_shapes(temp_dir)
            network = build_network(temp_dir)
        self.assertEqual(network.shapes, [None] * 22)
        edge = network.graph.edge_list()[0]
        start, end = network.nodes[edge.u], network.nodes[edge.v]
        self.assertEqual(network.shape_of(edge),
                         [(start.lat, start.lon), (end.lat, end.lon)])

    def test_reversed_shape_is_returned_in_u_to_v_order(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            copy_data_without_shapes(temp_dir)
            probe = build_network(temp_dir)
            edge = probe.graph.edge_list()[0]
            u_record, v_record = probe.nodes[edge.u], probe.nodes[edge.v]
            middle = [(u_record.lon + v_record.lon) / 2, (u_record.lat + v_record.lat) / 2]
            # Stored from v to u on purpose.
            feature = {"type": "Feature",
                       "properties": {"from_name": v_record.name, "to_name": u_record.name,
                                      "source_km": 50.0},
                       "geometry": {"type": "LineString", "coordinates": [
                           [v_record.lon, v_record.lat], middle, [u_record.lon, u_record.lat]]}}
            with open(os.path.join(temp_dir, "corridor_shapes.geojson"), "w") as handle:
                json.dump({"type": "FeatureCollection", "features": [feature]}, handle)
            network = build_network(temp_dir)
        points = network.shape_of(edge)
        self.assertEqual(len(points), 3)
        self.assertEqual(points[0], (u_record.lat, u_record.lon))
        self.assertEqual(points[-1], (v_record.lat, v_record.lon))
        # Other corridors fall back to straight lines.
        self.assertIsNone(network.shapes[1])
        self.assertEqual(len(network.shape_of(network.graph.edge_list()[1])), 2)

    def test_reweighted_keeps_shapes_and_edge_ids(self):
        network = build_network(DATA_DIR)
        cheaper = network.reweighted(network.config)
        self.assertIs(cheaper.shapes, network.shapes)
        for old, new in zip(network.graph.edge_list(), cheaper.graph.edge_list()):
            self.assertEqual(old.edge_id, new.edge_id)
            self.assertEqual(network.shape_of(old), cheaper.shape_of(new))

    def test_edge_to_json_adds_edge_id_and_shape(self):
        network = build_network(DATA_DIR)
        edge = network.graph.edge_list()[3]
        with_network = edge_to_json(network.graph, edge, network)
        self.assertEqual(with_network["edge_id"], 3)
        self.assertGreaterEqual(len(with_network["shape"]), 2)
        self.assertEqual(len(with_network["shape"][0]), 2)
        self.assertEqual(edge_to_json(network.graph, edge)["shape"], [])
        whole = network_to_json(network)
        self.assertEqual([item["edge_id"] for item in whole["edges"]], list(range(22)))
        self.assertTrue(all(len(item["shape"]) >= 2 for item in whole["edges"]))
        json.dumps(whole)


if __name__ == "__main__":
    unittest.main()
