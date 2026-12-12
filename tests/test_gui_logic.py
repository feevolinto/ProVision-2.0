# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_gui_logic.py
# Description: Headless tests for the GUI's pure logic: projection,
#              hit-testing, destination filtering, input parsing,
#              result formatting, and CanvasView on a fake canvas.
# Group members: Feevol Into
# ==============================================================

import unittest

from src import gui_fixtures
from src.canvas_view import (CanvasView, compute_bounds, edge_key, edge_label_text,
                             nearest_node, project_point, shorten_segment)
from src.gui import (config_with_diesel, destination_names, destination_type_for,
                     format_lookup, format_mst, format_network_summary,
                     format_route_result, format_supplier_ranking, load_backend,
                     parse_positive_number, parse_tons, same_route, supplier_names)


# --------------------------------------------------------------
# SECTION: Fake canvas (records calls, no window)
# --------------------------------------------------------------
class FakeCanvas:
    def __init__(self):
        self.items = []

    def _add(self, kind, args, options):
        self.items.append((kind, args, options))
        return len(self.items)

    def create_line(self, *args, **options):
        return self._add("line", args, options)

    def create_text(self, *args, **options):
        return self._add("text", args, options)

    def create_rectangle(self, *args, **options):
        return self._add("rectangle", args, options)

    def create_oval(self, *args, **options):
        return self._add("oval", args, options)

    def create_polygon(self, *args, **options):
        return self._add("polygon", args, options)

    def bbox(self, item_id):
        x, y = self.items[item_id - 1][1][:2]
        return (x - 10, y - 5, x + 10, y + 5)

    def tag_raise(self, *args):
        pass

    def delete(self, tag):
        self.items = []

    def lines_with_colour(self, colour):
        return [item for item in self.items
                if item[0] == "line" and item[2].get("fill") == colour]


# --------------------------------------------------------------
# SECTION: Projection and hit-testing
# --------------------------------------------------------------
class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.points = [(6.0, 122.0), (10.0, 126.0), (8.0, 124.0)]
        self.bounds = compute_bounds(self.points)

    def test_bounds(self):
        self.assertEqual(self.bounds, (6.0, 10.0, 122.0, 126.0))

    def test_north_is_up_and_east_is_right(self):
        south_west = project_point(6.0, 122.0, self.bounds, 800, 600, 50)
        north_east = project_point(10.0, 126.0, self.bounds, 800, 600, 50)
        self.assertLess(south_west[0], north_east[0])
        self.assertGreater(south_west[1], north_east[1])

    def test_points_stay_inside_padding(self):
        for lat, lon in self.points:
            x, y = project_point(lat, lon, self.bounds, 800, 600, 50)
            self.assertTrue(50 - 1e-6 <= x <= 750 + 1e-6)
            self.assertTrue(50 - 1e-6 <= y <= 550 + 1e-6)

    def test_equal_scale_keeps_shape(self):
        # A square in degrees stays a square in pixels on a wide canvas.
        a = project_point(6.0, 122.0, self.bounds, 1000, 500, 50)
        b = project_point(10.0, 126.0, self.bounds, 1000, 500, 50)
        self.assertAlmostEqual(abs(b[0] - a[0]), abs(b[1] - a[1]))

    def test_map_is_centred(self):
        middle = project_point(8.0, 124.0, self.bounds, 1000, 500, 50)
        self.assertAlmostEqual(middle[0], 500.0)
        self.assertAlmostEqual(middle[1], 250.0)

    def test_nearest_node(self):
        positions = [(100, 100), (200, 200)]
        self.assertEqual(nearest_node(positions, 105, 98), 0)
        self.assertEqual(nearest_node(positions, 196, 204), 1)
        self.assertIsNone(nearest_node(positions, 150, 150))

    def test_shorten_segment(self):
        self.assertEqual(shorten_segment(0, 0, 100, 0, 10), (10, 0, 90, 0))

    def test_edge_key_and_label(self):
        edge = gui_fixtures.FakeEdge(5, 2, 123.456, 55.0)
        self.assertEqual(edge_key(edge), (2, 5))
        self.assertEqual(edge_label_text(edge, "km"), "55 km")
        self.assertEqual(edge_label_text(edge, "cost"), "₱123.46/t")


# --------------------------------------------------------------
# SECTION: Filtering and parsing
# --------------------------------------------------------------
class FilteringTests(unittest.TestCase):
    def setUp(self):
        self.network = gui_fixtures.build_fake_network()

    def test_delivery_type_mapping(self):
        self.assertEqual(destination_type_for("Branch restock"), "Branch")
        self.assertEqual(destination_type_for("Project site"), "Project site")
        with self.assertRaises(ValueError):
            destination_type_for("Depot")

    def test_supplier_names(self):
        self.assertEqual(supplier_names(self.network),
                         ["CDO North Supply", "Davao Main Supply"])

    def test_branch_destinations(self):
        self.assertEqual(destination_names(self.network, "Branch restock"),
                         ["Butuan Hardware Branch", "Tagum Hardware Branch"])

    def test_project_site_destinations(self):
        names = destination_names(self.network, "Project site")
        self.assertEqual(names, ["Kidapawan School Project", "Mati Coastal Project"])
        for name in names:
            self.assertEqual(self.network.find(name).record.node_type, "Project site")

    def test_parse_tons(self):
        self.assertEqual(parse_tons(""), 1.0)
        self.assertEqual(parse_tons(" 12.5 "), 12.5)
        self.assertEqual(parse_tons("1,000"), 1000.0)
        for bad in ("0", "-3", "abc", "nan", "inf"):
            with self.assertRaises(ValueError):
                parse_tons(bad)

    def test_parse_positive_number_without_default(self):
        with self.assertRaises(ValueError):
            parse_positive_number("", "Diesel price")

    def test_config_with_diesel_makes_new_config(self):
        old = self.network.config
        new = config_with_diesel(old, 80.0)
        self.assertIsNot(new, old)
        self.assertEqual(new.diesel_price_php_per_liter, 80.0)
        self.assertEqual(old.diesel_price_php_per_liter, 60.0)
        self.assertEqual(new.payload_tons, old.payload_tons)

    def test_reweighted_leaves_original_unchanged(self):
        before = [edge.weight for edge in self.network.graph.edge_list()]
        cheaper = self.network.reweighted(config_with_diesel(self.network.config, 30.0))
        self.assertEqual([edge.weight for edge in self.network.graph.edge_list()], before)
        self.assertLess(cheaper.graph.edge_list()[0].weight, before[0])


# --------------------------------------------------------------
# SECTION: Result formatting
# --------------------------------------------------------------
class FormattingTests(unittest.TestCase):
    def setUp(self):
        self.backend = load_backend(use_fixtures=True)
        self.network = self.backend.network
        self.graph = self.network.graph
        self.mst = self.backend.kruskal_mst(self.graph)

    def test_summary(self):
        text = "\n".join(format_network_summary(self.network))
        self.assertIn("Nodes:      7", text)
        self.assertIn("Corridors:  9", text)
        self.assertIn("Connected:  yes", text)

    def test_mst_text_has_units(self):
        text = "\n".join(format_mst(self.graph, self.mst))
        self.assertIn("/ton", text)
        self.assertIn(" km", text)
        self.assertIn(f"₱{self.mst.total_cost:,.2f}/ton", text)

    def test_route_text_has_tons_and_order_total(self):
        source = self.network.find("Davao Main Supply").index
        target = self.network.find("Butuan Hardware Branch").index
        comparison = self.backend.compare_routes(self.graph, self.mst, source, target)
        total = self.backend.order_total(comparison.cheapest, 10.0)
        text = "\n".join(format_route_result(self.graph, comparison, 10.0, total))
        self.assertIn("10 tons", text)
        self.assertIn(f"= ₱{total:,.2f} total", text)
        self.assertIn("Using contracted corridors only", text)
        self.assertIn("Davao Main Supply → Tagum Hardware Branch", text)
        self.assertFalse(same_route(comparison.cheapest, comparison.contracted_only))
        self.assertIn("Contracted-only route", text)

    def test_supplier_ranking(self):
        destination = self.network.find("Mati Coastal Project").index
        ranking = self.backend.cheapest_supplier(self.graph, destination,
                                                 self.network.indices_of_type("Supplier"))
        lines = format_supplier_ranking(self.graph, destination, ranking, 2.0,
                                        self.backend.order_total)
        self.assertIn("1. Davao Main Supply", lines[2])
        self.assertIn("total", lines[3])

    def test_lookup_goes_through_find_and_shows_bucket(self):
        info = self.network.find("  davao   MAIN supply ")
        self.assertIsNotNone(info)
        location = self.network.lookup.locate(info.record.name)
        text = "\n".join(format_lookup(info, location))
        self.assertIn("Supplier", text)
        self.assertIn("Davao City, Davao del Sur", text)
        self.assertIn(f"Bucket {location[0]}, position {location[1]}", text)


# --------------------------------------------------------------
# SECTION: CanvasView on a fake canvas
# --------------------------------------------------------------
class CanvasViewTests(unittest.TestCase):
    def setUp(self):
        self.backend = load_backend(use_fixtures=True)
        self.network = self.backend.network
        self.canvas = FakeCanvas()
        self.view = CanvasView(self.canvas, self.network)
        self.view.draw_network()

    def test_node_at_finds_every_node(self):
        for index in range(len(self.network.nodes)):
            x, y = self.view.positions[index]
            self.assertEqual(self.view.node_at(x + 3, y - 3), index)
        self.assertIsNone(self.view.node_at(-100, -100))

    def test_mst_highlight_draws_teal_edges(self):
        mst = self.backend.kruskal_mst(self.network.graph)
        self.view.highlight_mst(mst)
        from src.canvas_view import MST_COLOUR
        teal = [line for line in self.canvas.lines_with_colour(MST_COLOUR)
                if line[2].get("width") == 5]
        self.assertEqual(len(teal), len(mst.edges) + 1)   # + legend sample

    def test_route_and_clear(self):
        from src.canvas_view import ROUTE_COLOUR
        mst = self.backend.kruskal_mst(self.network.graph)
        comparison = self.backend.compare_routes(self.network.graph, mst, 0, 3)
        self.view.highlight_path(comparison.cheapest, "route")
        legs = len(comparison.cheapest.edges)
        self.assertEqual(len(self.canvas.lines_with_colour(ROUTE_COLOUR)), legs + 1)
        self.view.clear_highlights()
        self.assertEqual(len(self.canvas.lines_with_colour(ROUTE_COLOUR)), 1)

    def test_kruskal_step_marks_current_edge(self):
        from src.canvas_view import CURRENT_STEP_COLOUR
        mst = self.backend.kruskal_mst(self.network.graph)
        self.view.show_kruskal_step(2, mst)
        self.assertEqual(len(self.canvas.lines_with_colour(CURRENT_STEP_COLOUR)), 1)

    def test_set_network_after_reweight(self):
        cheaper = self.network.reweighted(config_with_diesel(self.network.config, 30.0))
        self.view.set_network(cheaper)
        self.assertIs(self.view.network, cheaper)
        self.assertEqual(len(self.view.positions), len(cheaper.nodes))


if __name__ == "__main__":
    unittest.main()
