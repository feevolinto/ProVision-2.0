# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_gui_logic.py
# Description: Headless tests for the GUI's pure logic: projection,
#              hit-testing, destination filtering, input parsing,
#              result formatting, and CanvasView on a fake canvas;
#              both on the fixtures and on the real backend (data/);
#              Kruskal step log, hash bucket view, matched lookup key
#              and the diesel recompute session (G8-G11).
# Group members: Feevol Into
# ==============================================================

import contextlib
import io
import unittest

import main

from src import gui_fixtures
from src.canvas_view import (CanvasView, compute_bounds, edge_key, edge_label_text,
                             nearest_node, project_point, shorten_segment)
from src.gui import (HIGHLIGHT_MARK, AppSession, bucket_chains, config_with_diesel,
                     destination_names, destination_type_for, format_bucket_view,
                     format_kruskal_log, format_kruskal_step, format_lookup, format_mst,
                     format_network_summary, format_route_result, format_supplier_ranking,
                     load_backend, matched_key_kind, parse_positive_number, parse_tons,
                     pick_sample_route, same_route, supplier_names)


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


# --------------------------------------------------------------
# SECTION: Real backend (data/), headless
# --------------------------------------------------------------
class RealBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = load_backend("data", use_fixtures=False)
        cls.network = cls.backend.network
        cls.graph = cls.network.graph
        cls.mst = cls.backend.kruskal_mst(cls.graph)

    def _index(self, name):
        info = self.network.find(name)
        self.assertIsNotNone(info, name)
        return info.index

    def test_real_backend_is_used(self):
        self.assertNotIn("FIXTURES", self.backend.source_label)
        self.assertNotIsInstance(self.network, gui_fixtures.FakeNetwork)

    def test_summary_counts(self):
        text = "\n".join(format_network_summary(self.network, self.backend.source_label))
        self.assertIn("Nodes:      15", text)
        self.assertIn("Corridors:  22", text)
        self.assertIn("Connected:  yes", text)
        self.assertIn("Suppliers:     3", text)
        self.assertIn("Project sites: 4", text)

    def test_dropdowns(self):
        self.assertEqual(supplier_names(self.network),
                         ["Cagayan de Oro Supply Hub", "Davao Main Supply",
                          "General Santos Supply Yard"])
        self.assertEqual(len(destination_names(self.network, "Branch restock")), 5)
        self.assertEqual(destination_names(self.network, "Project site"),
                         ["Dipolog Project Site", "Kidapawan Project Site",
                          "Mati Project Site", "Surigao Project Site"])

    def test_mst_text(self):
        lines = format_mst(self.graph, self.mst)
        self.assertIn("14 of 22", lines[0])
        text = "\n".join(lines)
        self.assertIn(f"Total network cost: ₱{self.mst.total_cost:,.2f}/ton", text)
        self.assertIn(f"{self.mst.total_distance_km:,.1f} km", text)

    def test_route_where_contracted_differs(self):
        source = self._index("Davao Main Supply")
        target = self._index("Butuan Branch")
        comparison = self.backend.compare_routes(self.graph, self.mst, source, target)
        self.assertFalse(same_route(comparison.cheapest, comparison.contracted_only))
        total = self.backend.order_total(comparison.cheapest, 10.0)
        text = "\n".join(format_route_result(self.graph, comparison, 10.0, total))
        self.assertIn("CHEAPEST ROUTE: Davao Main Supply → Butuan Branch", text)
        self.assertIn("Davao Main Supply → Tagum Branch", text)
        self.assertIn(f"= ₱{total:,.2f} total", text)
        self.assertIn("Contracted-only route (dashed on map)", text)
        self.assertIn(f"+₱{comparison.extra_cost:,.2f}", text)
        self.assertGreater(comparison.extra_cost, 0)

    def test_pick_sample_route_prefers_a_difference(self):
        supplier, destination, comparison = pick_sample_route(
            self.network, self.mst, self.backend.compare_routes)
        self.assertIsNotNone(self.network.find(supplier))
        self.assertIsNotNone(self.network.find(destination))
        self.assertFalse(same_route(comparison.cheapest, comparison.contracted_only))

    def test_supplier_ranking(self):
        target = self._index("Koronadal Branch")
        suppliers = self.network.indices_of_type("Supplier")
        ranking = self.backend.cheapest_supplier(self.graph, target, suppliers)
        self.assertEqual(len(ranking), 3)
        lines = format_supplier_ranking(self.graph, target, ranking, 2.0,
                                        self.backend.order_total)
        self.assertIn("1. General Santos Supply Yard", lines[2])
        self.assertIn("/ton", lines[3])
        self.assertIn("km", lines[3])
        # Every ranked path runs supplier -> destination.
        for supplier, path in ranking:
            self.assertEqual(path.node_indices[0], supplier)
            self.assertEqual(path.node_indices[-1], target)

    def test_order_total_rejects_zero_tons(self):
        source = self._index("Davao Main Supply")
        target = self._index("Tagum Branch")
        comparison = self.backend.compare_routes(self.graph, self.mst, source, target)
        with self.assertRaises(ValueError):
            self.backend.order_total(comparison.cheapest, 0)

    def test_lookup_messy_name(self):
        info = self.network.find("  general   SANTOS supply yard ")
        self.assertIsNotNone(info)
        location = self.network.lookup.locate(info.record.name)
        text = "\n".join(format_lookup(info, location))
        self.assertIn("General Santos, South Cotabato", text)
        self.assertIn(f"Bucket {location[0]}, position {location[1]}", text)
        self.assertIsNone(self.network.find("Nowhere Branch"))

    def test_canvas_highlights_by_edge_key(self):
        # The contracted-only route lives on a subgraph with NEW Edge
        # objects; drawing must still work (matched by indices).
        from src.canvas_view import CONTRACTED_COLOUR, MST_COLOUR
        canvas = FakeCanvas()
        view = CanvasView(canvas, self.network)
        view.draw_network()
        view.highlight_mst(self.mst)
        teal = [line for line in canvas.lines_with_colour(MST_COLOUR)
                if line[2].get("width") == 5]
        self.assertEqual(len(teal), 14 + 1)               # + legend sample
        source = self._index("Davao Main Supply")
        target = self._index("Butuan Branch")
        comparison = self.backend.compare_routes(self.graph, self.mst, source, target)
        view.clear_highlights()
        view.highlight_path(comparison.contracted_only, "contracted")
        legs = len(comparison.contracted_only.edges)
        self.assertEqual(len(canvas.lines_with_colour(CONTRACTED_COLOUR)), legs + 1)

    def test_diesel_recompute_real(self):
        config = self.network.config
        dearer = self.network.reweighted(config_with_diesel(config, config.diesel_price_php_per_liter + 20))
        self.assertIsNot(dearer, self.network)
        self.assertEqual(dearer.config.truck_km_per_liter, config.truck_km_per_liter)
        new_mst = self.backend.kruskal_mst(dearer.graph)
        self.assertGreater(new_mst.total_cost, self.mst.total_cost)
        # Original network and its MST are untouched.
        self.assertEqual(self.backend.kruskal_mst(self.graph).total_cost, self.mst.total_cost)
        self.assertIsNotNone(dearer.find("Davao Main Supply"))


# --------------------------------------------------------------
# SECTION: Kruskal step-through text (G8)
# --------------------------------------------------------------
class KruskalStepTests(unittest.TestCase):
    def setUp(self):
        self.backend = load_backend(use_fixtures=True)
        self.graph = self.backend.network.graph
        self.mst = self.backend.kruskal_mst(self.graph)

    def _first_step(self, accepted):
        for index in range(len(self.mst.steps)):
            if self.mst.steps[index].accepted == accepted:
                return index, self.mst.steps[index]
        self.fail("no such step in the fixtures MST")

    def test_added_step(self):
        index, step = self._first_step(True)
        lines = format_kruskal_step(self.graph, step, index + 1)
        name_u = self.graph.name_of(step.edge.u)
        name_v = self.graph.name_of(step.edge.v)
        self.assertIn(f"considered {name_u} – {name_v}", lines[0])
        self.assertIn(f"₱{step.edge.weight:,.2f}/ton", lines[0])
        self.assertIn("→ added", lines[1])
        self.assertIn(f"running total ₱{step.running_total:,.2f}/ton", lines[1])

    def test_rejected_step(self):
        index, step = self._first_step(False)
        lines = format_kruskal_step(self.graph, step, index + 1)
        self.assertIn("rejected (would form a cycle)", lines[1])

    def test_log_grows_one_step_at_a_time(self):
        intro = format_kruskal_log(self.graph, self.mst, -1)
        self.assertIn(f"step 0 of {len(self.mst.steps)}", intro[0])
        self.assertNotIn("considered", "\n".join(intro))
        partial = "\n".join(format_kruskal_log(self.graph, self.mst, 2))
        self.assertEqual(partial.count("considered"), 3)
        self.assertNotIn("Done:", partial)

    def test_last_step_shows_total(self):
        last = len(self.mst.steps) - 1
        text = "\n".join(format_kruskal_log(self.graph, self.mst, last))
        self.assertEqual(text.count("considered"), len(self.mst.steps))
        rejected = len(self.mst.steps) - len(self.mst.edges)
        self.assertIn(f"Done: {len(self.mst.edges)} corridors added, {rejected} rejected.", text)
        self.assertIn(f"Total network cost: ₱{self.mst.total_cost:,.2f}/ton", text)


# --------------------------------------------------------------
# SECTION: Hash bucket view (G9)
# --------------------------------------------------------------
class BucketViewTests(unittest.TestCase):
    def setUp(self):
        self.table = gui_fixtures.FakeHashTable(5)
        for name in ("Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf"):
            self.table.put(name, name.lower())

    def _bucket_lines(self, lines):
        return [line for line in lines if line[2:3] == "["]

    def test_chains_match_the_table(self):
        chains = bucket_chains(self.table)
        self.assertEqual([len(chain) for chain in chains], self.table.bucket_lengths())
        for bucket in range(len(chains)):
            for position in range(len(chains[bucket])):
                self.assertEqual(self.table.locate(chains[bucket][position]),
                                 (bucket, position))

    def test_header_and_one_line_per_bucket(self):
        lines = format_bucket_view(self.table)
        text = "\n".join(lines)
        self.assertIn("Capacity:    5 buckets", text)
        self.assertIn("Keys stored: 7", text)
        self.assertIn("Load factor: 1.40", text)
        longest = max(self.table.bucket_lengths())
        self.assertIn(f"longest chain: {longest}", text)
        bucket_lines = self._bucket_lines(lines)
        self.assertEqual(len(bucket_lines), 5)
        chains = bucket_chains(self.table)
        for index in range(5):
            self.assertTrue(bucket_lines[index].startswith(f"  [{index:>2}] ({len(chains[index])})"))
            for key in chains[index]:
                self.assertIn(key, bucket_lines[index])
        self.assertNotIn(HIGHLIGHT_MARK, text)

    def test_last_lookup_bucket_is_marked(self):
        bucket, position = self.table.locate("charlie")
        lines = format_bucket_view(self.table, "  CHARLIE ")
        marked = [line for line in lines if line.startswith(HIGHLIGHT_MARK)]
        self.assertEqual(len(marked), 1)
        self.assertTrue(marked[0].startswith(f"{HIGHLIGHT_MARK}[{bucket:>2}]"))
        self.assertIn(f"bucket {bucket}, position {position}", "\n".join(lines))

    def test_unknown_highlight_marks_nothing(self):
        lines = format_bucket_view(self.table, "Zulu")
        self.assertEqual([l for l in lines if l.startswith(HIGHLIGHT_MARK)], [])

    def test_real_lookup_counts_come_from_the_table(self):
        lookup = load_backend("data").network.lookup
        lines = format_bucket_view(lookup, "Davao Main Supply")
        bucket_lines = self._bucket_lines(lines)
        self.assertEqual(len(bucket_lines), lookup.capacity())
        self.assertIn(f"Keys stored: {lookup.size()}", "\n".join(lines))
        shown = sum(len(chain) for chain in bucket_chains(lookup))
        self.assertEqual(shown, lookup.size())


# --------------------------------------------------------------
# SECTION: Matched lookup key (G11, D-024)
# --------------------------------------------------------------
class MatchedKeyTests(unittest.TestCase):
    def setUp(self):
        self.network = load_backend(use_fixtures=True).network
        self.lookup = self.network.lookup

    def test_facility_query(self):
        query = "  davao   MAIN supply "
        info = self.network.find(query)
        location = self.lookup.locate(query)
        self.assertEqual(matched_key_kind(query, info), "facility name")
        text = "\n".join(format_lookup(info, location, matched_key=query))
        self.assertIn('Matched key: "davao MAIN supply" (facility name) → Davao Main Supply',
                      text)
        self.assertIn(f"Bucket {location[0]}, position {location[1]}", text)

    def test_city_query(self):
        for query in ("Davao", " DAVAO   city "):
            info = self.network.find(query)
            self.assertIsNotNone(info, query)
            self.assertEqual(info.record.name, "Davao Main Supply")
            location = self.lookup.locate(query)
            self.assertNotEqual(location, self.lookup.locate("Davao Main Supply"))
            self.assertEqual(matched_key_kind(query, info), "city")
            text = "\n".join(format_lookup(info, location, matched_key=query))
            self.assertIn(f'"{" ".join(query.split())}" (city) → Davao Main Supply', text)
            self.assertIn(f"Bucket {location[0]}, position {location[1]}", text)

    def test_facility_name_wins_over_city(self):
        table = gui_fixtures.FakeHashTable(7)
        table.put("Mati", "facility")
        for key in gui_fixtures.city_keys("Mati"):
            if not table.contains(key):
                table.put(key, "city")
        self.assertEqual(table.get("mati"), "facility")
        self.assertEqual(gui_fixtures.city_keys("Davao City"), ["Davao City", "Davao"])

    def test_without_matched_key_no_line(self):
        info = self.network.find("Mati Coastal Project")
        text = "\n".join(format_lookup(info, None))
        self.assertNotIn("Matched key", text)

    def test_real_city_query_if_available(self):
        network = load_backend("data").network
        info = network.find("Davao City")
        if info is None:
            self.skipTest("city keys (C11) not in the real network yet")
        location = network.lookup.locate("Davao City")
        text = "\n".join(format_lookup(info, location, matched_key="Davao City"))
        self.assertIn("(city) →", text)
        self.assertIn(f"Bucket {location[0]}, position {location[1]}", text)


# --------------------------------------------------------------
# SECTION: Diesel recompute end-to-end (G10, D-018)
# --------------------------------------------------------------
class DieselRecomputeTests(unittest.TestCase):
    def _check(self, backend, supplier, destination):
        session = AppSession(backend)
        original = session.network
        old_weights = [edge.weight for edge in original.graph.edge_list()]
        old_comparison, _lines = session.run_route(supplier, destination, 5.0)
        old_mst_total = session.mst.total_cost
        price = original.config.diesel_price_php_per_liter + 20.0

        lines, comparison = session.recompute_diesel(price)

        self.assertIsNot(session.network, original)
        self.assertEqual(session.network.config.diesel_price_php_per_liter, price)
        self.assertEqual(original.config.diesel_price_php_per_liter, price - 20.0)
        self.assertEqual([edge.weight for edge in original.graph.edge_list()], old_weights)
        self.assertGreater(session.mst.total_cost, old_mst_total)
        self.assertEqual(session.last_route, (supplier, destination, 5.0))
        self.assertIsNotNone(comparison)
        self.assertGreater(comparison.cheapest.total_cost, old_comparison.cheapest.total_cost)
        text = "\n".join(lines)
        self.assertIn(f"Diesel price set to ₱{price:,.2f}/L", text)
        self.assertIn(f"New contracted network cost: ₱{session.mst.total_cost:,.2f}/ton", text)
        self.assertIn(f"CHEAPEST ROUTE: {supplier} → {destination}", text)
        self.assertIsNotNone(session.network.find(supplier))

    def test_fixtures(self):
        self._check(load_backend(use_fixtures=True), "Davao Main Supply",
                    "Butuan Hardware Branch")

    def test_real(self):
        self._check(load_backend("data"), "Davao Main Supply", "Butuan Branch")

    def test_recompute_without_route(self):
        session = AppSession(load_backend(use_fixtures=True))
        lines, comparison = session.recompute_diesel(45.0)
        self.assertIsNone(comparison)
        self.assertIsNotNone(session.mst)
        self.assertNotIn("CHEAPEST ROUTE", "\n".join(lines))

    def test_bad_price_keeps_network(self):
        session = AppSession(load_backend(use_fixtures=True))
        original = session.network
        with self.assertRaises(ValueError):
            parse_positive_number("-3", "Diesel price")
        self.assertIs(session.network, original)


class SelftestTests(unittest.TestCase):
    def _run(self, argv):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main.main(argv)
        return code, output.getvalue()

    def test_selftest_real(self):
        code, text = self._run(["--selftest"])
        self.assertEqual(code, 0, text)
        self.assertIn("Nodes:      15", text)
        self.assertIn("Corridors:  22", text)
        self.assertIn("Contracted-only route", text)
        self.assertIn("CHEAPEST SUPPLIER", text)
        self.assertIn("SELF-TEST PASSED", text)

    def test_selftest_fixtures(self):
        code, text = self._run(["--selftest", "--fixtures"])
        self.assertEqual(code, 0, text)
        self.assertIn("FIXTURES", text)


if __name__ == "__main__":
    unittest.main()
