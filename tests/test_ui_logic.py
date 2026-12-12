# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_ui_logic.py
# Description: Unit tests for the pure UI helpers of the single page:
#              formatters, theme HTML, view logic (ui/logic.py) and the
#              folium map builders and the 3D map payload (D-049)
#              (map tests skipped without the UI venv).
# Group members: Feevol Into
# ==============================================================

import importlib.util
import json
import os
import unittest

from src.cost_model import cost_breakdown, leg_breakdowns
from src.data_loader import load_land_outline
from src.kruskal import kruskal_mst
from src.network import build_network
from src.routing import cheapest_supplier, compare_routes, compare_routes_via
from ui import formatters, logic, theme

HAS_FOLIUM = importlib.util.find_spec("folium") is not None
HAS_COMPONENTS_V2 = HAS_FOLIUM and importlib.util.find_spec("streamlit") is not None


# --------------------------------------------------------------
# SECTION: Formatters
# --------------------------------------------------------------
class FormatterTests(unittest.TestCase):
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
    @classmethod
    def setUpClass(cls):
        cls.network = build_network("data")
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)

    def index(self, name):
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

    def test_leg_rows_add_up_to_the_breakdown(self):
        config = self.network.config
        comparison = compare_routes_via(self.graph, self.mst, self.index("Davao Main Supply"),
                                        None, self.index("Butuan Branch"))
        path = comparison.cheapest
        legs = leg_breakdowns(path.edges, 20.0, config)
        rows = logic.leg_rows(self.graph, path, legs)
        self.assertEqual(rows[0]["From → To"].split(" → ")[0], "Davao Main Supply")
        self.assertEqual(rows[-1]["From → To"].split(" → ")[1], "Butuan Branch")
        whole = cost_breakdown(path.total_distance_km, 20.0, config)
        self.assertAlmostEqual(sum(row["Subtotal ₱"] for row in rows), whole.total_cost, places=1)

    def test_tiles_and_segments(self):
        breakdown = cost_breakdown(300.0, 20.0, self.network.config)
        tiles = dict(logic.result_tiles(breakdown))
        self.assertEqual(tiles["Total cost"], "₱25,285.71")
        self.assertEqual(tiles["Trips"], "2")
        self.assertEqual(tiles["₱ per ton"], "₱1,264.29")
        segments = logic.breakdown_segments(breakdown)
        self.assertEqual([s[0] for s in segments],
                         ["Fuel", "Driver & helper", "Tolls & fees", "Maintenance"])
        self.assertAlmostEqual(sum(s[2] for s in segments), breakdown.total_cost, places=2)
        self.assertEqual(segments[0][3], theme.PRIMARY)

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
        self.assertIn("Contracted corridors only: ₱1,727.87/ton (+₱393.34, +29.5%)",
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
    @classmethod
    def setUpClass(cls):
        from ui import map_view
        cls.map_view = map_view
        cls.network = build_network("data")
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)

    def plan(self, source, via, target):
        find = self.network.find
        via_index = find(via).index if via else None
        comparison = compare_routes_via(self.graph, self.mst, find(source).index, via_index,
                                        find(target).index)
        return {"comparison": comparison, "via": via_index}

    def render(self, fmap):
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
# SECTION: 3D map payload and drawing files (D-049; needs the UI venv)
# --------------------------------------------------------------
@unittest.skipUnless(HAS_COMPONENTS_V2, "streamlit not installed (use .venv/bin/python)")
class Map3DPayloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ui import map3d
        cls.map3d = map3d
        cls.network = build_network("data")
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)
        cls.outline = load_land_outline("data/mindanao_outline.geojson")

    def plan(self, source, via, target, plan_id=1):
        find = self.network.find
        via_index = find(via).index if via else None
        comparison = compare_routes_via(self.graph, self.mst, find(source).index, via_index,
                                        find(target).index)
        return {"comparison": comparison, "via": via_index, "plan_id": plan_id}

    def payload(self, layer="all", plan=None, focus=None, outline=None):
        return self.map3d.build_payload(self.network, layer, plan, self.mst,
                                        self.outline if outline is None else outline, focus=focus)

    def test_payload_is_plain_data_with_the_agreed_keys(self):
        plan = self.plan("Cagayan de Oro Supply Hub", None, "Koronadal Branch")
        for payload in (self.payload(), self.payload("route", plan)):
            self.assertEqual(json.loads(json.dumps(payload)), payload)
            self.assertEqual(sorted(payload), sorted([
                "layer", "plan_id", "hubs", "corridors", "cheapest_route", "contracted_route",
                "via", "focus", "outline", "bounds", "theme"]))
        self.assertEqual(sorted(payload["theme"]), sorted([
            "land", "land_edge", "sea", "corridor", "contracted", "route", "route_pulse",
            "contracted_route", "card", "border", "ink", "text", "muted"]))
        for color in payload["theme"].values():
            self.assertRegex(color, "^#[0-9A-Fa-f]{6}$")
        self.assertEqual(payload["theme"]["route"], theme.ACCENT)

    def test_hubs(self):
        hubs = self.payload()["hubs"]
        self.assertEqual([hub["name"] for hub in hubs], [r.name for r in self.network.nodes])
        self.assertEqual(len(hubs), 15)
        by_name = {hub["name"]: hub for hub in hubs}
        tallest = max(hubs, key=lambda hub: hub["elevation"])
        self.assertEqual(tallest["name"], "Davao Main Supply")       # 5,000 t, the largest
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

    def test_column_elevation(self):
        low, high = self.map3d.MIN_COLUMN_M, self.map3d.MAX_COLUMN_M
        self.assertEqual(self.map3d.column_elevation(5000, 5000), high)
        self.assertEqual(self.map3d.column_elevation(0, 5000), low)
        self.assertAlmostEqual(self.map3d.column_elevation(2500, 5000), (low + high) / 2)
        self.assertEqual(self.map3d.column_elevation(10, 0), low)

    def test_corridors(self):
        corridors = self.payload("contracted")["corridors"]
        self.assertEqual([row["edge_id"] for row in corridors], list(range(22)))
        contracted = [row["edge_id"] for row in corridors if row["contracted"]]
        self.assertEqual(contracted, sorted(edge.edge_id for edge in self.mst.edges))
        self.assertEqual(corridors[0]["card"], {"title": "Davao Main Supply – Tagum Branch",
                                                "line1": "55.0 km · ₱154.52/ton", "line2": ""})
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


class Map3DFileTests(unittest.TestCase):
    def read(self, *parts):
        with open(os.path.join("ui", *parts), encoding="utf-8") as file:
            return file.read()

    def test_javascript_only_draws(self):
        code = self.read("map3d.js")
        self.assertIn("Mindanao Construction Supply Network Mapping System", code[:800])
        self.assertIn("Group members:", code[:800])
        self.assertGreaterEqual(code.count("// SECTION:"), 8)
        for banned in ("fetch(", "XMLHttpRequest", "WebSocket", "import(", "http://", "https://",
                       "innerHTML"):
            self.assertNotIn(banned, code)

    def test_library_is_kept_apart_from_the_map(self):
        # Together, every rerun with new data would send the 2 MB library again.
        code = self.read("map3d.py")
        self.assertIn("js=read_text(LIBRARY_FILE) + LIBRARY_READY_JS", code)
        self.assertIn("js=read_text(DRAWING_FILE))", code)
        self.assertIn('"provision-deck-ready"', self.read("map3d.js"))
        self.assertIn("Permission is hereby granted", self.read("vendor", "deck.gl-LICENSE.txt"))

    def test_pydeck_is_gone(self):
        names = [os.path.join("ui", name) for name in os.listdir("ui") if name.endswith(".py")]
        for name in names + ["streamlit_app.py"]:
            with open(name, encoding="utf-8") as file:
                self.assertNotIn("pydeck", file.read(), name)

    def test_legend_3d(self):
        html = theme.legend_3d_html("route")
        self.assertIn("Cheapest route", html)
        self.assertIn(theme.LEGEND_3D_NOTE, html)
        self.assertIn("rotate", html)
        self.assertNotIn("position:fixed", html)
        self.assertNotIn("\n\n", html)
        self.assertIn("Contracted corridor (MST)", theme.legend_3d_html("all"))
        self.assertNotIn("Contracted corridor (MST)", theme.legend_html("all"))   # 2D unchanged

    def test_css_of_the_3d_map(self):
        css = theme.map3d_css()
        for name in (".label.on-route", ".counter-value", ".hover-card", ":focus-visible"):
            self.assertIn(name, css)
        self.assertIn(".st-key-map3d_library { display: none; }", theme.global_css())


if __name__ == "__main__":
    unittest.main()
