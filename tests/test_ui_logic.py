# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_ui_logic.py
# Description: Unit tests for the pure UI helpers of the single page:
#              formatters, theme HTML, view logic (ui/logic.py) and the
#              folium map builders and the 3D pydeck deck (SP14)
#              (map tests skipped without the UI venv), plus the rate
#              table helpers (D-050..D-053): edits, filter, validation,
#              zip of 3 CSVs, recommend rows, 3D chart key (RM10).
# Group members: Feevol Into
# ==============================================================
"""Unit tests for the pure UI helpers (no browser, no Streamlit session).

Each test class covers one ui/ module: text formatters, theme HTML, view
logic on the real network (ui/logic.py), the folium 2D map builders
(ui/map_view.py), the pydeck 3D deck (ui/map3d.py), and the rate-table
helpers (edits, filter, validation, zip of 3 CSVs, recommend rows, 3D
chart key). The data under test always comes from the real core
(build_network, kruskal_mst, compare_routes, plan_delivery), so these
tests also check that the UI shows the core's numbers unchanged. Map
tests are skipped when folium / pydeck are missing (use .venv/bin/python).
"""

import csv
import importlib.util
import io
import json
import unittest
import zipfile

from src.cost_model import leg_breakdowns, trip_breakdown
from src.kruskal import kruskal_mst
from src.network import build_network
from src.planner import plan_delivery, recommend_truck
from src.routing import cheapest_supplier, compare_routes, compare_routes_via
from src.serializers import rate_tables_to_json
from ui import formatters, logic, theme

# The map tests need the UI libraries from the project venv.
HAS_FOLIUM = importlib.util.find_spec("folium") is not None
HAS_PYDECK = HAS_FOLIUM and importlib.util.find_spec("pydeck") is not None


# --------------------------------------------------------------
# SECTION: Formatters
# --------------------------------------------------------------
class FormatterTests(unittest.TestCase):
    """ui/formatters.py: money, km, percent, tons and the fixed texts."""

    def test_numbers(self):
        self.assertEqual(formatters.peso(1234.5), "₱1,234.50")
        self.assertEqual(formatters.peso(0), "₱0.00")
        self.assertEqual(formatters.km(1805), "1,805.0 km")
        self.assertEqual(formatters.percent(29.456), "29.5%")
        self.assertEqual(formatters.tons(10.0), "10 tons")
        self.assertEqual(formatters.tons(1), "1 ton")
        self.assertEqual(formatters.tons(2.5), "2.5 tons")
        self.assertEqual(formatters.number_text(15.0), "15")
        self.assertEqual(formatters.number_text(3.5), "3.5")

    def test_table_column_formatters(self):
        formats = formatters.column_formatters(["#", "From → To", "km", "Fuel ₱", "Other ₱",
                                                "Subtotal ₱", "₱/ton", "distance_km",
                                                "stock_capacity_tons", "lat"])
        self.assertEqual(set(formats), {"km", "Fuel ₱", "Other ₱", "Subtotal ₱", "₱/ton",
                                        "distance_km", "stock_capacity_tons"})
        self.assertEqual(formats["Subtotal ₱"](20650), "₱20,650.00")
        self.assertEqual(formats["Fuel ₱"](1885.714), "₱1,885.71")
        self.assertEqual(formats["km"](245), "245.0 km")
        self.assertEqual(formats["distance_km"](1805), "1,805.0 km")
        self.assertEqual(formats["stock_capacity_tons"](5000.0), "5,000")
        self.assertIsNone(formatters.column_formatter("Chain length"))

    def test_text(self):
        self.assertEqual(formatters.corridor_tooltip("A", "B", 115, 323.1),
                         "A – B · 115.0 km · ₱323.10/ton")
        self.assertEqual(formatters.kruskal_caption(3, "A", "B", 10, True, "added"),
                         "Step 3: A – B ₱10.00 — added")
        self.assertEqual(formatters.kruskal_caption(4, "A", "B", 10, False, "would form a cycle"),
                         "Step 4: A – B ₱10.00 — rejected (would form a cycle)")
        self.assertEqual(formatters.comparison_text(1727.87, 393.34, 29.47),
                         "Contracted corridors only: ₱1,727.87/ton (+₱393.34, +29.5%)")
        self.assertEqual(formatters.truck_text(15.0, 3.5), "15 t · 3.5 km/L")
        self.assertEqual(formatters.search_hit_text("X", 7, 2), "X: found in bucket 7, position 2")
        self.assertEqual(formatters.search_miss_text("  Atlantis "), 'No hub named "Atlantis"')


# --------------------------------------------------------------
# SECTION: Theme (palette, styles, HTML)
# --------------------------------------------------------------
class ThemeTests(unittest.TestCase):
    """ui/theme.py: palette, styles, CSS and the HTML builders."""

    def test_palette(self):
        self.assertEqual((theme.BG, theme.PANEL, theme.CARD, theme.BORDER),
                         ("#F4F6F1", "#E3EAE0", "#F7F9F5", "#D6DDD2"))
        self.assertEqual((theme.INK, theme.TEXT, theme.MUTED, theme.PRIMARY, theme.ACCENT),
                         ("#1E3326", "#2B3A30", "#5F6E63", "#2F5D46", "#C8742F"))

    def test_global_css_is_one_style_block_without_blank_lines(self):
        # A blank line ends a markdown HTML block, so the rest showed as text.
        css = theme.global_css()
        self.assertTrue(css.startswith("<style>"))
        self.assertTrue(css.endswith("</style>"))
        self.assertEqual(css.count("<style>"), 1)
        self.assertNotIn("<link", css)
        self.assertIn('@import url("' + theme.FONT_LINK + '")', css)
        self.assertTrue(all(line.strip() for line in css.splitlines()))

    def test_html_helpers_have_no_blank_lines(self):
        outputs = [theme.brand_html(), theme.stat_strip_html([("12", "hubs")]),
                   theme.empty_state_html(), theme.callout_html("x"), theme.footer_html(),
                   theme.stacked_bar_html([("Fuel", "₱1", 1.0, "#000")]),
                   theme.bucket_chart_html([0, 1, 2], 1), theme.section_label_html("A")]
        for html in outputs:
            self.assertTrue(all(line.strip() for line in html.splitlines()), html)
        self.assertEqual(theme.single_block_html("<div>\n\n  \n<b>x</b>\n</div>"),
                         "<div>\n<b>x</b>\n</div>")

    def test_node_styles(self):
        expected = [("Supplier", "#1F4D36", "industry"), ("Branch", "#5E8C6A", "store"),
                    ("Depot", "#A98A3C", "warehouse"), ("Project site", "#B5523B", "helmet-safety")]
        for node_type, color, icon in expected:
            style = theme.node_style(node_type)
            self.assertEqual((style["color"], style["icon"]), (color, icon))
        self.assertEqual(theme.node_style("Unknown"), theme.DEFAULT_NODE_STYLE)

    def test_line_styles(self):
        self.assertEqual(theme.corridor_style("all")["color"], "#A9B5AA")
        self.assertEqual(theme.corridor_style("mst")["color"], theme.PRIMARY)
        self.assertEqual(theme.route_style("route")["color"], theme.ACCENT)
        self.assertEqual(theme.route_style("contracted")["color"], theme.INK)
        self.assertIn("dash_array", theme.route_style("contracted"))
        self.assertIn("dash_array", theme.corridor_style("kruskal_current_rejected"))
        with self.assertRaises(ValueError):
            theme.corridor_style("rainbow")
        with self.assertRaises(ValueError):
            theme.route_style("rainbow")

    def test_branding_and_css(self):
        self.assertIn("ProVision", theme.brand_html())
        self.assertIn("2.0", theme.brand_html())
        self.assertIn("Network Mapping System", theme.brand_html())
        self.assertIn("CMSC 122 · Feevol Into", theme.footer_html())
        css = theme.global_css()
        for text in ("Inter Tight", "Source Sans 3", "max-width: 1200px", "460px",
                     "stSidebar", "0.18em"):
            self.assertIn(text, css)

    def test_header_never_covers_the_top_bar(self):
        import re
        css = theme.global_css()
        self.assertIn('header[data-testid="stHeader"] {', css)
        header_rule = css.split('header[data-testid="stHeader"] {', 1)[1].split("}", 1)[0]
        self.assertIn("pointer-events: none", header_rule)
        self.assertIn('header[data-testid="stHeader"] * { pointer-events: auto; }', css)
        block_rule = css.split(".block-container {", 1)[1].split("}", 1)[0]
        padding = re.search(r"padding-top:\s*([0-9.]+)rem", block_rule)
        self.assertIsNotNone(padding)
        self.assertGreaterEqual(float(padding.group(1)), 3.5)
        self.assertIn("pick or type", theme.SEARCH_PLACEHOLDER)

    def test_legend_per_layer(self):
        self.assertIn("Contracted corridor (MST)", theme.legend_html("contracted"))
        route = theme.legend_html("route")
        self.assertIn("Cheapest route", route)
        self.assertIn("Contracted-only route", route)
        self.assertIn("Current: rejected", theme.legend_html("kruskal"))
        for node_type in theme.NODE_TYPES:
            self.assertIn(node_type, theme.legend_html("all"))

    def test_stacked_bar_widths_follow_amounts(self):
        html = theme.stacked_bar_html([("A", "₱75", 75.0, "#111111"),
                                       ("B", "₱25", 25.0, "#222222")])
        self.assertIn("width:75.00%", html)
        self.assertIn("width:25.00%", html)
        self.assertIn("₱75", html)
        empty = theme.stacked_bar_html([("A", "₱0", 0.0, "#111111")])
        self.assertIn("width:0.00%", empty)

    def test_popup_and_bucket_chart(self):
        popup = theme.popup_html("Davao Main Supply", "Supplier", "Davao City", "Davao del Sur",
                                 ["Cement", "Steel"], "500 tons")
        for text in ("Davao Main Supply", "Cement", "Steel", "500 tons", "Set as supplier"):
            self.assertIn(text, popup)
        chart = theme.bucket_chart_html([0, 1, 2], highlight_bucket=2)
        self.assertIn(theme.ACCENT, chart)
        self.assertIn("outline:2px", chart)
        self.assertEqual(chart.count('title="bucket'), 3)

    def test_stat_strip_and_empty_state(self):
        strip = theme.stat_strip_html([("15 hubs", ""), ("0/22", "km verified")])
        self.assertIn("<b>0/22</b> km verified", strip)
        self.assertIn("Generate plan", theme.empty_state_html())


# --------------------------------------------------------------
# SECTION: View logic on the real network
# --------------------------------------------------------------
class LogicTests(unittest.TestCase):
    """ui/logic.py on the real network from data/: choices, edges, Kruskal
    view, table rows, result tiles and the hash table view."""

    @classmethod
    def setUpClass(cls):
        cls.network = build_network("data")
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)

    def index(self, name):
        """Node index of a hub, looked up through the hash table."""
        return self.network.find(name).index

    def test_plan_choices(self):
        suppliers = logic.names_of_type(self.network, "Supplier")
        self.assertEqual(suppliers, sorted(suppliers))
        self.assertEqual(len(suppliers), 3)
        self.assertNotIn("Davao", suppliers)                 # city keys never listed
        vias = logic.via_choices(self.network)
        self.assertEqual(vias[0], logic.DIRECT_LABEL)
        self.assertEqual(len(vias), 1 + len(self.network.indices_of_type("Depot")))
        self.assertIsNone(logic.via_name(logic.DIRECT_LABEL))
        self.assertIsNone(logic.via_name(None))
        self.assertEqual(logic.via_name("Cotabato Depot"), "Cotabato Depot")
        self.assertEqual(logic.pick_default(["a", "b"], "b"), "b")
        self.assertEqual(logic.pick_default(["a", "b"], "z"), "a")
        self.assertIsNone(logic.pick_default([], "z"))
        self.assertEqual(logic.layer_label("contracted"), "Contracted network")

    def test_search_options_list_every_hub_grouped_by_type(self):
        options = logic.search_options(self.network)
        self.assertEqual(len(options), 15)
        self.assertEqual(sorted(options), sorted(r.name for r in self.network.nodes))
        types = logic.hub_types(self.network)
        ranks = [logic.SEARCH_TYPE_ORDER.index(types[name]) for name in options]
        self.assertEqual(ranks, sorted(ranks))
        self.assertEqual(options[0], "Cagayan de Oro Supply Hub")
        self.assertEqual(logic.search_label("Davao Main Supply", types),
                         "Davao Main Supply · Supplier")
        self.assertEqual(logic.search_label("davao", types), "davao")

    def test_click_fills_the_matching_field(self):
        self.assertEqual(logic.plan_field_for("Supplier"), "source")
        self.assertEqual(logic.plan_field_for("Depot"), "via")
        self.assertEqual(logic.plan_field_for("Branch"), "target")
        self.assertEqual(logic.plan_field_for("Project site"), "target")
        self.assertIsNone(logic.plan_field_for("Warehouse"))

    def test_edges_matched_by_endpoints(self):
        copied = self.graph.copy().edge_list()          # new Edge objects
        self.assertEqual(logic.edges_not_in(copied, self.graph.edge_list()), [])
        rest = logic.edges_not_in(self.graph.edge_list(), self.mst.edges)
        self.assertEqual(len(rest), self.graph.edge_count() - len(self.mst.edges))

    def test_verified_counts(self):
        verified, total = logic.verified_counts(self.network.edges)
        self.assertEqual(total, 22)
        self.assertEqual(verified, len([e for e in self.network.edges if e.verified]))

    def test_kruskal_view_end_state_is_full_mst(self):
        steps = self.mst.steps
        self.assertEqual(logic.kruskal_view(steps, 0), ([], None))
        accepted, current = logic.kruskal_view(steps, len(steps))
        self.assertEqual(sorted(logic.edge_key(e) for e in accepted),
                         sorted(logic.edge_key(e) for e in self.mst.edges))
        self.assertIs(current, steps[-1])
        accepted, _ = logic.kruskal_view(steps, len(steps) + 5)   # clamped
        self.assertEqual(len(accepted), len(self.mst.edges))

    def test_bounds_of(self):
        self.assertIsNone(logic.bounds_of([]))
        self.assertEqual(logic.bounds_of([(7.0, 125.5), (9.8, 122.1), (6.1, 126.2)]),
                         [(6.1, 122.1), (9.8, 126.2)])

    def test_mst_rows_sorted_by_cost(self):
        rows = logic.mst_rows(self.graph, self.mst)
        self.assertEqual(len(rows), 14)
        costs = [row["₱/ton"] for row in rows]
        self.assertEqual(costs, sorted(costs))
        self.assertAlmostEqual(sum(costs), self.mst.total_cost, places=1)

    def default_option(self, truck_name="10-wheeler"):
        """The page's default plan (Davao Main Supply -> Butuan Branch,
        20 t) priced by plan_delivery for one truck."""
        return plan_delivery(self.network, self.network.config, self.network.rates,
                             self.index("Davao Main Supply"), None, self.index("Butuan Branch"),
                             20.0, truck_name)

    def test_leg_rows_add_up_to_the_breakdown(self):
        option = self.default_option()
        path = option.comparison.cheapest
        legs = leg_breakdowns(path.edges, self.network, 20.0, "10-wheeler", self.network.rates,
                              self.network.config)
        rows = logic.leg_rows(self.graph, path, legs)
        self.assertEqual(rows[0]["From → To"].split(" → ")[0], "Davao Main Supply")
        self.assertEqual(rows[-1]["From → To"].split(" → ")[1], "Butuan Branch")
        self.assertEqual(list(rows[0].keys()), ["#", "From → To", "km", "Fuel ₱", "Crew ₱",
                                                "Maintenance ₱", "Fees ₱", "Subtotal ₱"])
        whole = trip_breakdown(path.edges, self.network, 20.0, "10-wheeler",
                               self.network.rates, self.network.config)
        self.assertAlmostEqual(sum(row["Subtotal ₱"] for row in rows), whole.total_cost, places=1)
        self.assertAlmostEqual(sum(row["Fees ₱"] for row in rows), whole.tolls_fees_cost,
                               places=1)
        self.assertAlmostEqual(sum(row["km"] for row in rows), whole.route_km, places=1)

    def test_tiles_and_segments(self):
        breakdown = self.default_option().breakdown
        tiles = logic.result_tiles(breakdown)
        self.assertEqual([label for label, _value in tiles],
                         ["Total cost", "Fuel", "Crew", "Maintenance", "Tolls & fees",
                          "Trips × days", "₱ per ton"])
        tiles = dict(tiles)
        self.assertEqual(tiles["Total cost"], formatters.peso(breakdown.total_cost))
        self.assertEqual(tiles["Total cost"], "₱22,885.71")
        self.assertEqual(tiles["Trips × days"], "2 × 1 day")
        self.assertEqual(tiles["₱ per ton"], "₱1,144.29")
        segments = logic.breakdown_segments(breakdown)
        self.assertEqual([s[0] for s in segments],
                         ["Fuel", "Crew", "Maintenance", "Tolls & fees"])
        self.assertAlmostEqual(sum(s[2] for s in segments), breakdown.total_cost, places=2)
        self.assertEqual([s[3] for s in segments],
                         [theme.PRIMARY, "#5E8C6A", "#B5523B", "#A98A3C"])

    def test_recommend_rows(self):
        options = recommend_truck(self.network, self.network.config, self.network.rates,
                                  self.index("Davao Main Supply"), None,
                                  self.index("Butuan Branch"), 20.0)
        rows = logic.recommend_rows(options, "10-wheeler")
        self.assertEqual(len(rows), 3)
        self.assertEqual([row["recommended"] for row in rows], [True, False, False])
        self.assertEqual(rows[0]["truck"], options[0].truck_type)
        self.assertEqual([row["current"] for row in rows].count(True), 1)
        self.assertEqual(rows[0]["total"], formatters.peso(options[0].breakdown.total_cost))
        self.assertEqual(logic.option_for_truck(options, "Trailer").truck_type, "Trailer")
        self.assertIsNone(logic.option_for_truck(options, "Jeepney"))

    def test_supplier_tip(self):
        suppliers = self.network.indices_of_type("Supplier")
        target = self.index("Koronadal Branch")
        ranking = cheapest_supplier(self.graph, target, suppliers)
        tip = logic.supplier_tip(ranking, self.index("Cagayan de Oro Supply Hub"))
        self.assertIsNotNone(tip)
        self.assertEqual(self.graph.name_of(tip[0]), "General Santos Supply Yard")
        self.assertLess(tip[1].total_cost, tip[2].total_cost)
        self.assertIsNone(logic.supplier_tip(ranking, ranking[0][0]))   # already cheapest
        self.assertIsNone(logic.supplier_tip([], 0))

    def test_comparison_callout(self):
        comparison = compare_routes(self.graph, self.mst, self.index("Cagayan de Oro Supply Hub"),
                                    self.index("Koronadal Branch"))
        self.assertIn("Contracted corridors only: ₱1,460.10/ton (+₱330.99, +29.3%)",
                      logic.comparison_callout_text(comparison))

    def test_bucket_views_show_every_key(self):
        lookup = self.network.lookup
        chains = logic.bucket_chains(lookup)
        self.assertEqual(len(chains), lookup.capacity())
        self.assertEqual(sum(len(chain) for chain in chains), lookup.size())
        rows = logic.non_empty_bucket_rows(lookup, highlight_bucket=lookup.locate("Davao")[0])
        self.assertEqual(sum(row["Chain length"] for row in rows), lookup.size())
        self.assertEqual(len([row for row in rows if row["Last search"]]), 1)
        summary = logic.bucket_summary(lookup)
        self.assertEqual(summary["used"] + summary["empty"], lookup.capacity())

    def test_data_tables_and_csv_rows(self):
        from src.serializers import mst_to_json
        self.assertEqual(len(logic.node_table_rows(self.network)), 15)
        self.assertEqual(len(logic.edge_table_rows(self.network)), 22)
        rows = logic.contracted_csv_rows(mst_to_json(self.graph, self.mst))
        self.assertEqual(len(rows), 14)
        self.assertEqual(set(rows[0]), {"edge_id", "from", "to", "distance_km",
                                        "weight_php_per_ton"})

    def test_sample_route_for_selftest(self):
        supplier, destination, comparison = logic.pick_sample_route(self.network, self.mst,
                                                                    compare_routes)
        self.assertEqual(self.graph.name_of(comparison.cheapest.node_indices[0]), supplier)
        self.assertEqual(self.graph.name_of(comparison.cheapest.node_indices[-1]), destination)
        edge = comparison.cheapest.edges[0]
        shape = [(1, 1), (2, 2)]
        self.assertEqual(logic.oriented_leg_points(shape, edge.u, edge), shape)
        self.assertEqual(logic.oriented_leg_points(shape, edge.v, edge), [(2, 2), (1, 1)])


# --------------------------------------------------------------
# SECTION: Map builders (folium; skipped without the UI venv)
# --------------------------------------------------------------
@unittest.skipUnless(HAS_FOLIUM, "folium not installed (use .venv/bin/python)")
class MapViewTests(unittest.TestCase):
    """ui/map_view.py: folium maps for each layer, popups, legend, fit."""

    @classmethod
    def setUpClass(cls):
        from ui import map_view
        cls.map_view = map_view
        cls.network = build_network("data")
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)

    def plan(self, source, via, target):
        """A plan dict like the page's: compare_routes_via for the named
        hubs (via may be None) and the via index."""
        find = self.network.find
        via_index = find(via).index if via else None
        comparison = compare_routes_via(self.graph, self.mst, find(source).index, via_index,
                                        find(target).index)
        return {"comparison": comparison, "via": via_index}

    def render(self, fmap):
        """The folium map's full HTML, to search for drawn elements."""
        return fmap.get_root().render()

    def test_corridor_points_start_and_end_at_nodes(self):
        for edge in self.graph.edge_list():
            points = self.map_view.corridor_points(self.network, edge)
            u, v = self.network.nodes[edge.u], self.network.nodes[edge.v]
            self.assertAlmostEqual(points[0][0], u.lat, delta=0.05)
            self.assertAlmostEqual(points[-1][0], v.lat, delta=0.05)

    def test_all_layer(self):
        html = self.render(self.map_view.build_map(self.network, "all", None, self.mst))
        self.assertEqual(html.count("L.marker("), 15)
        self.assertEqual(html.count("L.polyline("), 22)
        self.assertIn("helmet-safety", html)
        self.assertIn("tile.openstreetmap.org", html)
        self.assertNotIn("carto", html.lower())
        self.assertIn("saturate(0.55)", html)
        self.assertNotIn("apikey", html.lower())
        self.assertIn("Legend", html)

    def test_contracted_layer(self):
        html = self.render(self.map_view.build_map(self.network, "contracted", None, self.mst))
        self.assertEqual(html.count("L.polyline("), 22)
        self.assertIn(f'"color": "{theme.PRIMARY}"', html)
        self.assertIn("Contracted corridor (MST)", html)
        route = theme.legend_html("route")
        self.assertIn("Cheapest route", route)
        self.assertIn("Contracted-only route", route)
        self.assertIn("Current: rejected", theme.legend_html("kruskal"))
        for node_type in theme.NODE_TYPES:
            self.assertIn(node_type, theme.legend_html("all"))

    def test_route_layer_with_depot(self):
        plan = self.plan("Cagayan de Oro Supply Hub", "Cotabato Depot", "Koronadal Branch")
        html = self.render(self.map_view.build_map(self.network, "route", plan, self.mst))
        self.assertIn("antPath", html)
        self.assertIn("L.circleMarker(", html)               # ring on the via depot
        self.assertIn("Cheapest route", html)

    def test_route_layer_without_plan_falls_back(self):
        html = self.render(self.map_view.build_map(self.network, "route", None, self.mst))
        self.assertNotIn("antPath", html)
        self.assertEqual(html.count("L.polyline("), 22)

    def test_first_view_fits_mindanao(self):
        points = self.map_view.network_points(self.network)
        (south, west), (north, east) = logic.bounds_of(points)
        for record in self.network.nodes:              # every hub inside the view
            self.assertTrue(south <= record.lat <= north and west <= record.lon <= east)
        self.assertGreater(south, 5.0)                  # Mindanao only, no Visayas/Palawan
        self.assertLess(north, 10.5)
        self.assertGreater(west, 121.5)
        self.assertLess(east, 127.0)
        for html in (self.render(self.map_view.build_map(self.network, "all", None, self.mst)),
                     self.render(self.map_view.build_kruskal_map(self.network, [], None))):
            self.assertIn("fitBounds", html)
            self.assertIn("ResizeObserver", html)
            self.assertIn('"zoomSnap": 0.25', html)

    def test_focus_opens_popup(self):
        html = self.render(self.map_view.build_map(self.network, "all", None, self.mst,
                                                   focus="  davao MAIN supply "))
        self.assertIn("L.circleMarker(", html)               # halo on the focused hub
        self.assertIn(".openPopup()", html)
        self.assertNotIn("fitBounds", html)              # focus wins over the fitted view

    def test_kruskal_map(self):
        accepted, current = logic.kruskal_view(self.mst.steps, 1)
        html = self.render(self.map_view.build_kruskal_map(self.network, accepted, current))
        self.assertEqual(html.count("L.polyline("), 22 + 1)  # all corridors + current on top
        self.assertIn("Current: added", html)


# --------------------------------------------------------------
# SECTION: 3D map (pydeck, SP14; skipped without the UI venv)
# --------------------------------------------------------------
@unittest.skipUnless(HAS_PYDECK, "pydeck not installed (use .venv/bin/python)")
class Map3DTests(unittest.TestCase):
    """ui/map3d.py: colours, model sizes, view, layers and click reading."""

    @classmethod
    def setUpClass(cls):
        from ui import map3d
        cls.map3d = map3d
        cls.network = build_network("data")
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)

    def plan(self, source, via, target):
        """A plan dict like the page's: compare_routes_via for the named
        hubs (via may be None) and the via index."""
        find = self.network.find
        via_index = find(via).index if via else None
        comparison = compare_routes_via(self.graph, self.mst, find(source).index, via_index,
                                        find(target).index)
        return {"comparison": comparison, "via": via_index}

    def layers(self, deck):
        """{layer id: layer} of a pydeck Deck."""
        return {layer.id: layer for layer in deck.layers}

    def hub_model_layers(self, deck):
        """The 3D model layers (one ScenegraphLayer per node type)."""
        return [layer for layer in deck.layers if layer.type == "ScenegraphLayer"]

    def test_colours_and_model_scaling(self):
        self.assertEqual(self.map3d.hex_to_rgba("#2F5D46"), [47, 93, 70, 255])
        self.assertEqual(self.map3d.hex_to_rgba("#C8742F", 100), [200, 116, 47, 100])
        low, high = self.map3d.MIN_SCALE, self.map3d.MAX_SCALE
        self.assertAlmostEqual(low, 0.6)
        self.assertAlmostEqual(high, 1.4)
        self.assertEqual(self.map3d.model_scale(5000, 5000), high)
        self.assertEqual(self.map3d.model_scale(0, 5000), low)
        self.assertAlmostEqual(self.map3d.model_scale(2500, 5000), (low + high) / 2)
        self.assertEqual(self.map3d.model_scale(10, 0), low)
        rows = self.map3d.hub_rows(self.network)
        self.assertEqual(len(rows), 15)
        for row in rows:
            self.assertTrue(low <= row["scale"][0] <= high)
            self.assertEqual(len(set(row["scale"])), 1)            # uniform x/y/z
        largest = max(rows, key=lambda row: row["scale"][0])
        self.assertEqual(largest["name"], "Davao Main Supply")     # 5,000 t, the largest
        self.assertEqual(largest["scale"][0], high)
        # Footprint of the biggest model stays a few tens of km (never hides the island).
        self.assertLessEqual(self.map3d.MODEL_SIZE_M * high, 30000)
        self.assertGreaterEqual(self.map3d.MODEL_SIZE_M * low, 8000)
        supplier = [row for row in rows if row["name"] == "Davao Main Supply"][0]
        self.assertEqual(supplier["color"][:3], self.map3d.hex_to_rgba(theme.SUPPLIER_COLOR)[:3])
        self.assertEqual(supplier["title"], "Davao Main Supply")
        self.assertIn("Stock capacity: 5,000 tons", supplier["line2"])
        self.assertNotIn("<", supplier["line1"] + supplier["line2"])     # plain text only

    def test_all_layer(self):
        deck = self.map3d.build_deck(self.network, "all", None, self.mst)
        layers = self.layers(deck)
        self.assertEqual(list(layers), ["corridors_all", "hubs_dots", "hubs_supplier",
                                        "hubs_branch", "hubs_depot", "hubs_project_site"])
        self.assertEqual(len(layers["corridors_all"].data), 22)
        self.assertEqual(len(layers["hubs_dots"].data), 15)               # fallback markers
        models = self.hub_model_layers(deck)
        self.assertEqual(len(models), 4)                                  # one per node type
        self.assertEqual(sum(len(layer.data) for layer in models), 15)
        self.assertEqual(deck.map_style, self.map3d.MAP_STYLE)
        self.assertIn("basemaps.cartocdn.com", deck.to_json())
        self.assertNotIn("apikey", deck.to_json().lower())
        self.assertEqual(deck.initial_view_state.pitch, self.map3d.PITCH)
        corridor = layers["corridors_all"].data[0]
        self.assertIn(" – ", corridor["title"])                  # A – B
        self.assertIn(" km · ₱", corridor["line1"])              # km · ₱/ton

    def test_hub_models_per_type(self):
        deck = self.map3d.build_deck(self.network, "all", None, self.mst)
        deck_json = json.loads(deck.to_json())
        by_id = {layer["id"]: layer for layer in deck_json["layers"]}
        for key, url in self.map3d.MODEL_URLS.items():
            self.assertEqual(url, f"app/static/models/{key}.glb")
            layer = by_id[f"hubs_{key}"]
            self.assertEqual(layer["@@type"], "ScenegraphLayer")
            self.assertEqual(layer["scenegraph"], url)            # a literal, not an accessor
            self.assertEqual(layer["getColor"], [255, 255, 255, 255])   # colours are baked in
            self.assertEqual(layer["getOrientation"], [0, 0, 90])       # Y-up model stands up
            self.assertEqual(layer["_lighting"], "pbr")
            self.assertEqual(layer["sizeScale"], self.map3d.MODEL_SIZE_M)
            self.assertTrue(layer["pickable"])
            for row in layer["data"]:
                record = self.network.find(row["name"]).record    # exact name for click-to-fill
                self.assertEqual(self.map3d.type_key(record.node_type), key)
        self.assertTrue(by_id["hubs_dots"]["pickable"])

    def test_contracted_layer(self):
        layers = self.layers(self.map3d.build_deck(self.network, "contracted", None, self.mst))
        self.assertEqual(list(layers)[:2], ["corridors_other", "corridors_mst"])
        self.assertIn("hubs_supplier", layers)
        self.assertEqual(len(layers["corridors_mst"].data), len(self.mst.edges))
        self.assertEqual(len(layers["corridors_other"].data) + len(self.mst.edges), 22)
        self.assertEqual(layers["corridors_mst"].data[0]["color"][:3],
                         self.map3d.hex_to_rgba(theme.PRIMARY)[:3])

    def test_route_layer_floats_above_roads(self):
        plan = self.plan("Cagayan de Oro Supply Hub", "Cotabato Depot", "Koronadal Branch")
        layers = self.layers(self.map3d.build_deck(self.network, "route", plan, self.mst))
        self.assertIn("route_cheapest", layers)
        self.assertIn("via_ring", layers)
        route = layers["route_cheapest"].data[0]
        self.assertEqual(route["color"][:3], self.map3d.hex_to_rgba(theme.ACCENT)[:3])
        heights = [point[2] for point in route["path"]]
        self.assertEqual(set(heights), {float(self.map3d.ROUTE_Z_M)})
        self.assertTrue(all(len(point) == 3 for point in route["path"]))
        road_heights = [point[2] for row in layers["corridors_other"].data for point in row["path"]]
        self.assertTrue(max(road_heights) < self.map3d.ROUTE_Z_M)
        plan = self.plan("Cagayan de Oro Supply Hub", None, "Koronadal Branch")
        layers = self.layers(self.map3d.build_deck(self.network, "route", plan, self.mst))
        self.assertIn("route_contracted", layers)                # differs from the cheapest
        self.assertNotIn("via_ring", layers)

    def test_route_layer_without_plan_falls_back(self):
        layers = self.layers(self.map3d.build_deck(self.network, "route", None, self.mst))
        self.assertEqual(list(layers)[:2], ["corridors_all", "hubs_dots"])
        self.assertNotIn("route_cheapest", layers)

    def test_focus_changes_the_view(self):
        whole = self.map3d.build_deck(self.network, "all", None, self.mst).initial_view_state
        focused = self.map3d.build_deck(self.network, "all", None, self.mst,
                                        focus="  davao MAIN supply ")
        view = focused.initial_view_state
        record = self.network.find("Davao Main Supply").record
        self.assertEqual((view.latitude, view.longitude), (record.lat, record.lon))
        self.assertGreater(view.zoom, whole.zoom)
        self.assertIn("focus_ring", self.layers(focused))
        missing = self.map3d.build_deck(self.network, "all", None, self.mst, focus="Atlantis")
        self.assertEqual(missing.initial_view_state.zoom, whole.zoom)

    def test_fit_zoom_and_selected_hub(self):
        bounds = logic.bounds_of(self.map3d.network_points(self.network))
        zoom = self.map3d.fit_zoom(bounds)
        self.assertTrue(5.5 < zoom < 7.5)
        self.assertGreater(self.map3d.fit_zoom([(7.0, 125.0), (7.5, 125.5)]), zoom)
        state = {"selection": {"indices": {"hubs_branch": [0]},
                               "objects": {"hubs_branch": [{"name": "Butuan Branch"}]}}}
        self.assertEqual(self.map3d.selected_hub_name(state), "Butuan Branch")
        dots = {"selection": {"objects": {"hubs_dots": [{"name": "Mati Project Site"}]}}}
        self.assertEqual(self.map3d.selected_hub_name(dots), "Mati Project Site")
        corridor = {"selection": {"objects": {"corridors_all": [{"title": "A – B"}]}}}
        self.assertIsNone(self.map3d.selected_hub_name(corridor))
        self.assertIsNone(self.map3d.selected_hub_name({"selection": {"objects": {}}}))
        self.assertIsNone(self.map3d.selected_hub_name(None))

    def test_legend_3d(self):
        html = theme.legend_3d_html("route")
        self.assertIn("Cheapest route", html)
        self.assertIn(theme.LEGEND_3D_NOTE, html)
        self.assertIn("rotate", html)
        self.assertNotIn("position:fixed", html)
        self.assertNotIn("\n\n", html)



# --------------------------------------------------------------
# SECTION: Rate tables, recommend and RM10 helpers (D-050..D-053)
# --------------------------------------------------------------
class RateTableHelperTests(unittest.TestCase):
    """Rate-table helpers in ui/logic.py and the newer formatters."""

    @classmethod
    def setUpClass(cls):
        cls.network = build_network("data")
        cls.tables = rate_tables_to_json(cls.network.rates)

    def rows(self):
        """Fresh copies of the (truck, crew, fee) rows loaded from data/."""
        return ([dict(r) for r in self.tables["trucks"]], [dict(r) for r in self.tables["crew"]],
                [dict(r) for r in self.tables["fees"]])

    def problems(self, trucks, crew, fees, diesel=60.0, speed=40.0, hours=10.0):
        """validate_rate_tables with valid default diesel/speed/hours."""
        return logic.validate_rate_tables(trucks, crew, fees, diesel, speed, hours)

    def test_new_formatters(self):
        self.assertEqual(formatters.trips_days_text(2, 1), "2 × 1 day")
        self.assertEqual(formatters.trips_days_text(1, 3), "1 × 3 days")
        self.assertEqual(formatters.planning_caption("10-wheeler"),
                         "Planned for: 10-wheeler (fleet planning truck)")
        self.assertEqual(formatters.crew_line_text("10-wheeler", 1, 2, 3300, 8.25),
                         "10-wheeler crew: 1 driver + 2 helpers = ₱3,300.00/day ≈ ₱8.25/km")
        self.assertEqual(formatters.plural(0, "helper"), "0 helpers")
        self.assertEqual(formatters.column_formatter("Route km"), formatters.km)

    def test_fee_column_names(self):
        self.assertEqual(logic.fee_column("10-wheeler"), "fee_10_wheeler")
        self.assertEqual(logic.fee_column("6-wheeler"), "fee_6_wheeler")
        self.assertEqual(logic.fee_column("Trailer"), "fee_trailer")
        for name in self.network.rates.truck_names():
            self.assertIn(logic.fee_column(name), self.tables["fees"][0])

    def test_apply_edits_returns_new_rows(self):
        trucks, _crew, fees = self.rows()
        edited = logic.apply_edits(trucks, {0: {"payload_tons": 9.5, "unknown": 1}})
        self.assertEqual(edited[0]["payload_tons"], 9.5)
        self.assertNotIn("unknown", edited[0])
        self.assertEqual(trucks[0]["payload_tons"], 8.0)              # original unchanged
        # Filtered view: shown position 1 is corridor index 5.
        edited = logic.apply_edits(fees, {"1": {"fee_trailer": 999.0, "status": "x"}}, [2, 5])
        self.assertEqual(edited[5]["fee_trailer"], 999.0)
        self.assertEqual(edited[2], fees[2])
        self.assertEqual(logic.apply_edits(fees, {7: {"fee_trailer": 1.0}}, [2, 5]), fees)
        self.assertEqual(logic.apply_edits(fees, None), fees)

    def test_fee_filter(self):
        _trucks, _crew, fees = self.rows()
        self.assertEqual(logic.fee_row_indices(fees, ""), list(range(22)))
        davao = logic.fee_row_indices(fees, "  DAVAO  main ")
        self.assertTrue(davao)
        for index in davao:
            row = fees[index]
            self.assertIn("Davao Main", row["from_name"] + " " + row["to_name"])
        self.assertEqual(logic.fee_row_indices(fees, "atlantis"), [])

    def test_file_tables_are_valid(self):
        self.assertEqual(self.problems(*self.rows()), [])

    def test_validation_rules(self):
        trucks, crew, fees = self.rows()
        trucks[0]["payload_tons"] = -5
        trucks[1]["drivers"] = 0
        trucks[2]["helpers"] = 1.5
        crew[0]["daily_rate_php"] = None
        crew[1]["meal_allowance_php_per_day"] = 0          # meal may be 0
        fees[0]["fee_trailer"] = -1
        fees[1]["fee_trailer"] = 0                         # fee may be 0
        problems = self.problems(trucks, crew, fees, diesel=0)
        tabs = [tab for tab, _message in problems]
        self.assertEqual(sorted(tabs), sorted(["Trucks", "Trucks", "Trucks", "Crew pay",
                                               "Tolls & fees", "Cost rates"]))
        text = " ".join(message for _tab, message in problems)
        self.assertIn("6-wheeler: Truck capacity (tons) must be more than 0.", text)
        self.assertIn("10-wheeler: Drivers must be a whole number, at least 1.", text)
        self.assertIn("Trailer: Helpers must be a whole number, 0 or more.", text)
        self.assertIn("Daily pay (₱) is missing", text)
        self.assertIn("Trailer fee must be 0 or more.", text)
        self.assertEqual(len(logic.problems_for(problems, "Trucks")), 3)
        trucks, crew, fees = self.rows()
        trucks[2]["helpers"] = 0                           # helpers may be 0
        self.assertEqual(self.problems(trucks, crew, fees), [])
        trucks[0]["km_per_liter"] = "abc"
        self.assertIn("is missing or not a number", self.problems(trucks, crew, fees)[0][1])
        self.assertEqual(len(self.problems(*self.rows(), speed=float("nan"))), 1)

    def test_rows_key_round_trip_and_records(self):
        trucks, crew, fees = self.rows()
        key = logic.rows_key(trucks)
        self.assertEqual(hash(key), hash(logic.rows_key(trucks)))
        self.assertEqual(logic.rows_from_key(key), trucks)
        truck = logic.truck_from_row(trucks[1])
        self.assertEqual(truck, self.network.rates.truck("10-wheeler"))
        self.assertEqual(logic.crew_from_row(crew[0]).daily_rate_php, crew[0]["daily_rate_php"])
        names = self.network.rates.truck_names()
        fee = logic.fee_from_row(fees[0], names)
        self.assertEqual([name for name, _value in fee.fees], names)
        self.assertFalse(logic.as_bool("false"))
        self.assertTrue(logic.as_bool("true"))

    def test_overrides_from_rows_change_the_fee(self):
        _trucks, _crew, fees = self.rows()
        fees[0]["fee_10_wheeler"] = 5000.0
        names = self.network.rates.truck_names()
        rates = self.network.rates.with_overrides(
            fees=[logic.fee_from_row(row, names) for row in fees])
        self.assertEqual(rates.fee(fees[0]["to_name"], fees[0]["from_name"], "10-wheeler"),
                         5000.0)
        self.assertNotEqual(self.network.rates.fee(fees[0]["from_name"], fees[0]["to_name"],
                                                   "10-wheeler"), 5000.0)

    def test_zip_holds_three_csvs_with_file_headers(self):
        data = logic.rate_tables_zip_bytes(self.tables)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(archive.namelist(),
                             ["trucks.csv", "crew_rates.csv", "corridor_fees.csv"])
            texts = [archive.read(name).decode("utf-8") for name in archive.namelist()]
        headers = [text.splitlines()[0] for text in texts]
        self.assertEqual(headers[0], "truck_type,payload_tons,km_per_liter,"
                                     "maintenance_php_per_km,drivers,helpers,verified")
        self.assertEqual(headers[1], "role,daily_rate_php,meal_allowance_php_per_day,verified")
        self.assertEqual(headers[2], "from_name,to_name,fee_6_wheeler,fee_10_wheeler,"
                                     "fee_trailer,note,verified")
        fee_rows = list(csv.DictReader(io.StringIO(texts[2])))
        self.assertEqual(len(fee_rows), 22)
        self.assertIn(fee_rows[0]["verified"], ("true", "false"))

    def test_maintenance_items_and_chart(self):
        trucks, _crew, _fees = self.rows()
        items = logic.maintenance_items(trucks)
        self.assertEqual([item[0] for item in items], ["6-wheeler", "10-wheeler", "Trailer"])
        html = theme.hbar_chart_html(items, " / km")
        self.assertIn("width:100.0%", html)                 # largest bar is full width
        self.assertIn("₱14.00 / km", html)
        self.assertNotIn("\n\n", html)
        self.assertIn("Recommended", theme.tag_html("Recommended", "accent"))

    def test_legend_planning_truck_caption(self):
        caption = "Planned for: 10-wheeler (fleet planning truck)"
        self.assertIn(caption, theme.legend_html("contracted", "10-wheeler"))
        self.assertIn(caption, theme.legend_3d_html("contracted", "10-wheeler"))
        self.assertNotIn("Planned for", theme.legend_html("route", "10-wheeler"))
        self.assertNotIn("Planned for", theme.legend_html("contracted"))

    @unittest.skipUnless(HAS_PYDECK, "pydeck not installed (use .venv/bin/python)")
    def test_3d_chart_key_changes_per_remount(self):
        from ui import map3d
        self.assertEqual(map3d.chart_key(0), "main_map_3d")
        self.assertEqual(map3d.chart_key(None), "main_map_3d")
        self.assertEqual(map3d.chart_key(2), "main_map_3d_2")
        self.assertNotEqual(map3d.chart_key(1), map3d.chart_key(2))


if __name__ == "__main__":
    unittest.main()
