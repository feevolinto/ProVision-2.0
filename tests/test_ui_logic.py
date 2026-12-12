# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_ui_logic.py
# Description: Unit tests for the pure UI helpers of the single page:
#              formatters, theme HTML, view logic (ui/logic.py) and the
#              folium map builders, the 3D map payload and its files
#              (D-057 to D-060; map tests skipped without the UI venv),
#              plus the rate table helpers (D-050..D-053): edits,
#              filter, validation, zip of 3 CSVs, recommend rows.
# Group members: Feevol Into
# ==============================================================
"""Unit tests for the pure UI helpers (no browser, no Streamlit session).

Each test class covers one ui/ module: text formatters, theme HTML, view
logic on the real network (ui/logic.py), the folium 2D map builders
(ui/map_view.py), the data sent to the 3D map and the rules for its code
files (ui/map3d.py, ui/map3d.js), and the rate-table helpers (edits,
filter, validation, zip of 3 CSVs, recommend rows). The data under test
always comes from the real core (build_network, kruskal_mst,
compare_routes, plan_delivery), so these tests also check that the UI
shows the core's numbers unchanged. Map tests are skipped when
folium / Streamlit are missing (use .venv/bin/python).
"""

import csv
import importlib.util
import io
import json
import os
import unittest
import zipfile

from src.cost_model import leg_breakdowns, trip_breakdown
from src.data_loader import load_outline
from src.kruskal import kruskal_mst
from src.network import build_network
from src.planner import plan_delivery, recommend_truck
from src.routing import cheapest_supplier, compare_routes, compare_routes_via
from src.serializers import rate_tables_to_json
from ui import formatters, logic, theme

# The map tests need the UI libraries from the project venv.
HAS_FOLIUM = importlib.util.find_spec("folium") is not None
HAS_COMPONENTS_V2 = HAS_FOLIUM and importlib.util.find_spec("streamlit") is not None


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
# SECTION: 3D map payload (D-057 to D-060; needs the UI venv)
# --------------------------------------------------------------
# build_payload is pure, so the data the browser draws can be checked here:
# it must be plain, complete, and show exactly the core's peso amounts.
PAYLOAD_KEYS = ["layer", "plan_id", "hubs", "corridors", "cheapest_route", "contracted_route",
                "via", "focus", "outline", "bounds", "theme"]
THEME_KEYS = ["land", "land_edge", "sea", "corridor", "contracted", "route", "route_pulse",
              "contracted_route", "card", "border", "ink", "text", "muted", "road_major",
              "road_minor", "building", "map_label", "contracted_halo", "contracted_core",
              "route_halo", "route_core"]
HUB_KEYS = ["name", "label", "type", "color", "position", "model", "scale", "elevation",
            "on_route", "card"]
ROUTE_KEYS = ["path", "costs", "stops", "total_cost", "total_text", "rate_note", "card"]


@unittest.skipUnless(HAS_COMPONENTS_V2, "streamlit not installed (use .venv/bin/python)")
class Map3DPayloadTests(unittest.TestCase):
    """ui/map3d.py build_payload: the dict the browser draws."""

    @classmethod
    def setUpClass(cls):
        from ui import map3d
        cls.map3d = map3d
        cls.network = build_network("data")                # weights of the planning truck
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)
        cls.outline = load_outline("data/mindanao_outline.json")

    def plan(self, source, via, target, truck="10-wheeler", plan_id=1):
        """A plan like state.current_plan()'s: priced for one truck by the
        core (plan_delivery), with that truck's own network."""
        base, find = self.network, self.network.find
        via_index = find(via).index if via else None
        option = plan_delivery(base, base.config, base.rates, find(source).index, via_index,
                               find(target).index, 20.0, truck)
        return {"comparison": option.comparison, "via": via_index, "plan_id": plan_id,
                "network": base.reweighted(base.config, base.rates, truck)}

    def payload(self, layer="all", plan=None, focus=None, outline=None):
        """build_payload on the planning-truck network and its MST."""
        return self.map3d.build_payload(self.network, layer, plan, self.mst,
                                        self.outline if outline is None else outline, focus=focus)

    def test_payload_is_plain_data_with_the_agreed_keys(self):
        plan = self.plan("Cagayan de Oro Supply Hub", None, "Koronadal Branch")
        for payload in (self.payload(), self.payload("route", plan)):
            self.assertEqual(json.loads(json.dumps(payload)), payload)
            self.assertEqual(sorted(payload), sorted(PAYLOAD_KEYS))
            self.assertEqual(sorted(payload["hubs"][0]), sorted(HUB_KEYS))
        self.assertEqual(sorted(payload["cheapest_route"]), sorted(ROUTE_KEYS))
        self.assertEqual(sorted(payload["theme"]), sorted(THEME_KEYS))
        for color in payload["theme"].values():
            self.assertRegex(color, "^#[0-9A-Fa-f]{6}$")
        self.assertEqual(payload["theme"]["route"], theme.ACCENT)
        self.assertEqual(payload["theme"]["contracted"], theme.PRIMARY)

    def test_hubs(self):
        hubs = self.payload()["hubs"]
        self.assertEqual([hub["name"] for hub in hubs], [r.name for r in self.network.nodes])
        self.assertEqual(len(hubs), 15)
        by_name = {hub["name"]: hub for hub in hubs}
        davao = by_name["Davao Main Supply"]
        self.assertEqual(davao["label"], "Davao")
        self.assertEqual(by_name["Surigao Project Site"]["label"], "Surigao")
        self.assertEqual(by_name["Cagayan de Oro Supply Hub"]["label"], "Cagayan de Oro")
        self.assertEqual(davao["color"], theme.SUPPLIER_COLOR)
        self.assertEqual(davao["position"], [125.6128, 7.0731])      # [lon, lat]
        self.assertEqual(davao["card"], {"title": "Davao Main Supply",
                                         "line1": "Supplier · Davao City, Davao del Sur",
                                         "line2": "Stock capacity: 5,000 tons"})
        self.assertFalse(any(hub["on_route"] for hub in hubs))

    def test_every_hub_has_the_model_of_its_type(self):
        files = {"Supplier": "supplier", "Branch": "branch", "Depot": "depot",
                 "Project site": "project_site"}
        for hub in self.payload()["hubs"]:
            self.assertEqual(hub["model"], f"app/static/models/{files[hub['type']]}.glb")
            path = hub["model"].replace("app/static/", "static/")     # Streamlit's own address
            self.assertTrue(os.path.isfile(path), path)

    def test_model_and_column_sizes_follow_stock_capacity(self):
        self.assertAlmostEqual(self.map3d.model_scale(5000, 5000), 1.4)
        self.assertAlmostEqual(self.map3d.model_scale(0, 5000), 0.6)
        self.assertAlmostEqual(self.map3d.model_scale(2500, 5000), 1.0)
        self.assertAlmostEqual(self.map3d.model_scale(10, 0), 0.6)
        low, high = self.map3d.MIN_COLUMN_M, self.map3d.MAX_COLUMN_M
        self.assertEqual(self.map3d.column_elevation(5000, 5000), high)
        self.assertEqual(self.map3d.column_elevation(0, 5000), low)
        self.assertAlmostEqual(self.map3d.column_elevation(2500, 5000), (low + high) / 2)
        hubs = self.payload()["hubs"]
        for size in ("scale", "elevation"):
            self.assertEqual(max(hubs, key=lambda hub: hub[size])["name"], "Davao Main Supply")
        self.assertTrue(all(0.6 <= hub["scale"] <= 1.4 for hub in hubs))

    def test_corridors_at_rest_use_the_planning_truck(self):
        corridors = self.payload("contracted")["corridors"]
        self.assertEqual([row["edge_id"] for row in corridors], list(range(22)))
        contracted = [row["edge_id"] for row in corridors if row["contracted"]]
        self.assertEqual(contracted, sorted(edge.edge_id for edge in self.mst.edges))
        edge = self.graph.edge_list()[0]
        self.assertEqual(corridors[0]["card"], {
            "title": "Davao Main Supply – Tagum Branch",
            "line1": f"55.0 km · {formatters.peso(edge.weight)}/ton", "line2": "Full 10-wheeler"})
        for row in corridors:
            self.assertEqual(len(row["progress"]), len(row["path"]))
            self.assertEqual((row["progress"][0], row["progress"][-1]), (0.0, 1.0))
            self.assertEqual(row["progress"], sorted(row["progress"]))

    def check_route(self, plan):
        """The peso amounts in the payload are Dijkstra's, leg by leg."""
        payload = self.payload("route", plan)
        route, cheapest = payload["cheapest_route"], plan["comparison"].cheapest
        self.assertEqual(route["total_cost"], cheapest.total_cost)
        self.assertEqual(route["costs"][-1], cheapest.total_cost)
        self.assertEqual(route["stops"][-1]["cumulative_cost"], cheapest.total_cost)
        self.assertEqual(route["total_text"], formatters.peso(cheapest.total_cost) + "/ton")
        self.assertEqual(len(route["costs"]), len(route["path"]))
        self.assertEqual(route["costs"], sorted(route["costs"]))     # never decreases
        self.assertEqual([stop["name"] for stop in route["stops"]],
                         [self.graph.name_of(index) for index in cheapest.node_indices])
        spent = 0.0
        for number, stop in enumerate(route["stops"]):
            if number > 0:
                spent += cheapest.edges[number - 1].weight
            self.assertAlmostEqual(stop["cumulative_cost"], spent)
            self.assertEqual(route["costs"][stop["point_index"]], stop["cumulative_cost"])
            hub = self.network.find(stop["name"]).record
            lon, lat = route["path"][stop["point_index"]]
            self.assertLess(abs(lon - hub.lon) + abs(lat - hub.lat), 0.02)
        on_route = [hub["name"] for hub in payload["hubs"] if hub["on_route"]]
        self.assertEqual(sorted(on_route), sorted({stop["name"] for stop in route["stops"]}))
        return payload

    def test_direct_route(self):
        plan = self.plan("Cagayan de Oro Supply Hub", None, "Koronadal Branch", plan_id=7)
        payload = self.check_route(plan)
        self.assertEqual(payload["plan_id"], 7)
        self.assertIsNone(payload["via"])
        contracted = payload["contracted_route"]                     # a different road here
        self.assertEqual(contracted["total_cost"], plan["comparison"].contracted_only.total_cost)
        (west, south), (east, north) = payload["bounds"]["route"]    # covers both routes
        for lon, lat in payload["cheapest_route"]["path"] + contracted["path"]:
            self.assertTrue(west <= lon <= east and south <= lat <= north)

    def test_route_via_a_depot(self):
        plan = self.plan("Cagayan de Oro Supply Hub", "Cotabato Depot", "Koronadal Branch")
        payload = self.check_route(plan)
        self.assertEqual(payload["via"], "Cotabato Depot")
        self.assertIn("Cotabato Depot", [s["name"] for s in payload["cheapest_route"]["stops"]])

    def test_a_trailer_plan_uses_its_own_prices(self):
        # Since D-052 the plan's truck can differ from the planning truck.
        plan = self.plan("Cagayan de Oro Supply Hub", None, "Koronadal Branch", truck="Trailer")
        payload = self.check_route(plan)
        route, contracted = payload["cheapest_route"], payload["contracted_route"]
        ten_wheeler = self.plan("Cagayan de Oro Supply Hub", None, "Koronadal Branch")
        self.assertLess(route["total_cost"], ten_wheeler["comparison"].cheapest.total_cost)
        self.assertEqual(route["rate_note"], "full Trailer, crew pay by km")
        self.assertEqual(route["card"], {"title": "Cheapest route", "line1": route["total_text"],
                                         "line2": route["rate_note"]})
        self.assertEqual(contracted["card"]["line2"], route["rate_note"])
        # The corridor cards use the same truck, so they add up to the counter.
        trailer_edges = plan["network"].graph.edge_list()
        for row in payload["corridors"]:
            weight = trailer_edges[row["edge_id"]].weight
            self.assertIn(f"{formatters.peso(weight)}/ton", row["card"]["line1"])
            self.assertEqual(row["card"]["line2"], "Full Trailer")
        # Contracted corridors stay the planning truck's MST.
        self.assertEqual([row["edge_id"] for row in payload["corridors"] if row["contracted"]],
                         sorted(edge.edge_id for edge in self.mst.edges))
        # On another layer the plan is not shown: planning-truck prices again.
        self.assertEqual(self.payload("all", plan)["corridors"], self.payload()["corridors"])

    def test_contracted_route_is_left_out_when_it_is_the_same(self):
        plan = self.plan("Davao Main Supply", None, "Tagum Branch")
        self.assertTrue(logic.same_route(plan["comparison"].cheapest,
                                         plan["comparison"].contracted_only))
        payload = self.check_route(plan)
        self.assertIsNone(payload["contracted_route"])

    def test_no_route_without_a_plan_or_on_another_layer(self):
        plan = self.plan("Davao Main Supply", "Valencia Depot", "Butuan Branch")
        for layer, given in (("route", None), ("all", plan), ("contracted", plan)):
            payload = self.payload(layer, given)
            for key in ("cheapest_route", "contracted_route", "plan_id", "via"):
                self.assertIsNone(payload[key], (layer, key))
            self.assertIsNone(payload["bounds"]["route"])
            self.assertFalse(any(hub["on_route"] for hub in payload["hubs"]))

    def test_focus_goes_through_the_hash_table(self):
        self.assertEqual(self.payload(focus="  davao MAIN supply ")["focus"], "Davao Main Supply")
        self.assertIsNone(self.payload(focus="Atlantis")["focus"])
        self.assertIsNone(self.payload()["focus"])

    def test_outline_and_bounds(self):
        payload = self.payload()
        self.assertEqual(len(payload["outline"]), len(self.outline))
        lat, lon = self.outline[0][0]
        self.assertAlmostEqual(payload["outline"][0][0][0], lon, places=4)
        self.assertAlmostEqual(payload["outline"][0][0][1], lat, places=4)
        (west, south), (east, north) = payload["bounds"]["network"]
        for hub in payload["hubs"]:
            self.assertTrue(west <= hub["position"][0] <= east)
            self.assertTrue(south <= hub["position"][1] <= north)
        self.assertGreater(west, 121.9)            # hubs and roads only, not the outer islands
        self.assertEqual(self.payload(outline=[])["outline"], [])

    def test_length_shares_and_costs_along(self):
        points = [(0.0, 0.0), (0.0, 1.0), (0.0, 4.0)]
        self.assertEqual(logic.length_shares(points), [0.0, 0.25, 1.0])
        self.assertEqual(logic.costs_along(points, 100.0, 200.0), [100.0, 125.0, 200.0])
        self.assertEqual(logic.length_shares([(1.0, 1.0), (1.0, 1.0)]), [0.0, 1.0])
        self.assertEqual(logic.short_city("Davao City"), "Davao")
        self.assertEqual(logic.short_city("Cagayan de Oro"), "Cagayan de Oro")


# --------------------------------------------------------------
# SECTION: 3D map code files, legend and CSS
# --------------------------------------------------------------
# Rules for the browser side that Python can check by reading the files:
# only drawing, no downloads of its own, libraries kept apart from the map.
class Map3DFileTests(unittest.TestCase):
    """ui/map3d.js, the vendored libraries, and the 3D parts of ui/theme.py."""

    def read(self, *parts):
        """The text of a file in ui/."""
        with open(os.path.join("ui", *parts), encoding="utf-8") as file:
            return file.read()

    def test_javascript_only_draws(self):
        code = self.read("map3d.js")
        self.assertIn("Mindanao Construction Supply Network Mapping System", code[:800])
        self.assertIn("Group members:", code[:1000])
        self.assertGreaterEqual(code.count("// SECTION:"), 8)
        for banned in ("fetch(", "XMLHttpRequest", "WebSocket", "import(", "http://", "innerHTML"):
            self.assertNotIn(banned, code)
        # The only outside address is the free map-tile server (D-058).
        self.assertGreater(code.count("https://"), 0)
        self.assertEqual(code.count("https://"), code.count("https://tiles.openfreemap.org/"))

    def test_libraries_are_kept_apart_from_the_map(self):
        # Together, every rerun with new data would send megabytes again.
        code = self.read("map3d.py")
        self.assertIn('component("provision_drawing_library", js=library_js())', code)
        self.assertIn("js=read_text(DRAWING_FILE))", code)
        self.assertIn('"provision-library-ready"', code)
        self.assertIn('"provision-library-ready"', self.read("map3d.js"))
        for name in ("maplibre-gl.mjs", "maplibre-gl-worker.mjs", "maplibre-gl.css",
                     "deck.gl-9.4.2.min.js"):
            self.assertIn(name, code)
            self.assertTrue(os.path.isfile(os.path.join("ui", "vendor", name)), name)

    def test_library_licences_are_included(self):
        self.assertIn("Permission is hereby granted", self.read("vendor", "deck.gl-LICENSE.txt"))
        self.assertIn("Redistribution and use", self.read("vendor", "maplibre-gl-LICENSE.txt"))

    def test_pydeck_is_gone(self):
        names = [os.path.join("ui", name) for name in os.listdir("ui") if name.endswith(".py")]
        for name in names + ["streamlit_app.py"]:
            with open(name, encoding="utf-8") as file:
                self.assertNotIn("pydeck", file.read(), name)

    def test_map_credit_names_every_source(self):
        code = self.read("map3d.py")
        for address in ("https://openfreemap.org", "https://www.openmaptiles.org/",
                        "https://www.openstreetmap.org/copyright"):
            self.assertIn(address, code)

    def test_legend_3d(self):
        html = theme.legend_3d_html("route")
        self.assertIn("Cheapest route", html)
        self.assertIn("Model size = stock capacity", html)
        self.assertIn("rotate", html)
        self.assertNotIn("position:fixed", html)
        self.assertNotIn("\n\n", html)
        self.assertNotIn("dashed", html)                              # solid line in 3D
        self.assertIn("Contracted corridor (MST)", theme.legend_3d_html("all"))
        self.assertNotIn("Contracted corridor (MST)", theme.legend_html("all"))   # 2D unchanged
        for layer in ("all", "contracted"):
            self.assertIn("Planned for: Trailer (fleet planning truck)",
                          theme.legend_3d_html(layer, planning_truck="Trailer"))

    def test_css_of_the_3d_map(self):
        css = theme.map3d_css()
        for name in (".label.on-route", ".counter-value", ".hover-card", ":focus-visible",
                     ".as-model .model-area", ".credit"):
            self.assertIn(name, css)
        self.assertIn(".st-key-map3d_library { display: none; }", theme.global_css())


# --------------------------------------------------------------
# SECTION: Rate table and recommend helpers (D-050..D-053)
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


if __name__ == "__main__":
    unittest.main()
