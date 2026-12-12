# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_ui_logic.py
# Description: Unit tests for the pure UI helpers: formatters, theme,
#              view logic (ui/logic.py) and the folium map builders.
# Group members: Feevol Into
# ==============================================================

import importlib.util
import unittest

from src.kruskal import kruskal_mst
from src.network import build_network
from src.routing import compare_routes, order_total
from ui import formatters, logic, theme

HAS_FOLIUM = importlib.util.find_spec("folium") is not None


# --------------------------------------------------------------
# SECTION: Formatters
# --------------------------------------------------------------
class FormatterTests(unittest.TestCase):
    def test_peso(self):
        self.assertEqual(formatters.peso(1234.5), "₱1,234.50")
        self.assertEqual(formatters.peso(0), "₱0.00")

    def test_km_percent(self):
        self.assertEqual(formatters.km(1805), "1,805.0 km")
        self.assertEqual(formatters.percent(29.456), "29.5%")

    def test_tons(self):
        self.assertEqual(formatters.tons(10.0), "10 tons")
        self.assertEqual(formatters.tons(1), "1 ton")
        self.assertEqual(formatters.tons(2.5), "2.5 tons")

    def test_corridor_tooltip(self):
        self.assertEqual(formatters.corridor_tooltip("A", "B", 115, 323.1),
                         "A – B · 115.0 km · ₱323.10/ton")

    def test_kruskal_caption(self):
        self.assertEqual(formatters.kruskal_caption(3, "A", "B", 10, True, "added"),
                         "Step 3: A – B ₱10.00 — added")
        self.assertEqual(formatters.kruskal_caption(4, "A", "B", 10, False, "would form a cycle"),
                         "Step 4: A – B ₱10.00 — rejected (would form a cycle)")

    def test_comparison_text(self):
        self.assertEqual(formatters.comparison_text(1727.87, 393.34, 29.47),
                         "Contracted corridors only: ₱1,727.87/ton (+₱393.34, +29.5%)")


# --------------------------------------------------------------
# SECTION: Theme
# --------------------------------------------------------------
class ThemeTests(unittest.TestCase):
    def test_palette(self):
        self.assertEqual(theme.STEEL_BLUE, "#1F4E79")
        self.assertEqual(theme.SAFETY_ORANGE, "#F28C28")
        self.assertEqual(theme.LIGHT_STEEL, "#EEF3F8")
        self.assertEqual(theme.TEXT_COLOR, "#1B2A3A")

    def test_node_styles(self):
        self.assertEqual(theme.node_style("Supplier"), {"color": "#1F4E79", "icon": "industry"})
        self.assertEqual(theme.node_style("Branch")["icon"], "store")
        self.assertEqual(theme.node_style("Depot")["icon"], "warehouse")
        self.assertEqual(theme.node_style("Project site")["icon"], "helmet-safety")
        self.assertEqual(theme.node_style("Unknown"), theme.DEFAULT_NODE_STYLE)

    def test_line_styles(self):
        self.assertEqual(theme.corridor_style("all"), {"color": "#9AA5B1", "weight": 3,
                                                       "opacity": 0.9})
        self.assertEqual(theme.corridor_style("mst")["color"], "#1F4E79")
        self.assertEqual(theme.corridor_style("mst")["weight"], 6)
        self.assertEqual(theme.route_style("route")["color"], "#F28C28")
        self.assertEqual(theme.route_style("route")["weight"], 7)
        self.assertIn("dash_array", theme.route_style("contracted"))
        for style in ("dimmed", "kruskal_current_ok", "kruskal_current_rejected"):
            theme.corridor_style(style)
        with self.assertRaises(ValueError):
            theme.corridor_style("rainbow")
        with self.assertRaises(ValueError):
            theme.route_style("rainbow")

    def test_legend_and_branding(self):
        legend = theme.legend_html()
        for label in ("Supplier", "Branch", "Depot", "Project site", "Contracted (MST)",
                      "Cheapest route", "Contracted-only route"):
            self.assertIn(label, legend)
        self.assertIn("ProVision 2.0", theme.header_html())
        self.assertIn("Mindanao Construction Supply Network Mapping System", theme.header_html())
        self.assertIn("CMSC 122 · Feevol Into", theme.footer_html())


# --------------------------------------------------------------
# SECTION: View logic on the real network
# --------------------------------------------------------------
class LogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.network = build_network("data")
        cls.graph = cls.network.graph
        cls.mst = kruskal_mst(cls.graph)

    def test_delivery_types(self):
        self.assertEqual(logic.destination_type_for("Branch restock"), "Branch")
        self.assertEqual(logic.destination_type_for("Project site"), "Project site")
        self.assertEqual(logic.delivery_label_for("Branch"), "Branch restock")
        self.assertIsNone(logic.delivery_label_for("Depot"))
        with self.assertRaises(ValueError):
            logic.destination_type_for("Air drop")

    def test_names_of_type_use_nodes_not_city_keys(self):
        suppliers = logic.names_of_type(self.network, "Supplier")
        self.assertEqual(suppliers, sorted(suppliers))
        self.assertEqual(len(suppliers), 3)
        self.assertNotIn("Davao", suppliers)
        everything = logic.names_of_types(self.network, theme.NODE_TYPES)
        self.assertEqual(len(everything), 15)

    def test_route_actions(self):
        self.assertEqual(logic.route_actions_for("Supplier"), ["from"])
        self.assertEqual(logic.route_actions_for("Branch"), ["to"])
        self.assertEqual(logic.route_actions_for("Project site"), ["to"])
        self.assertEqual(logic.route_actions_for("Depot"), [])

    def test_edges_matched_by_endpoints(self):
        copied = self.graph.copy().edge_list()          # new Edge objects
        self.assertEqual(logic.edges_not_in(copied, self.graph.edge_list()), [])
        rest = logic.edges_not_in(self.graph.edge_list(), self.mst.edges)
        self.assertEqual(len(rest), self.graph.edge_count() - len(self.mst.edges))

    def test_split_edges_by_visibility(self):
        edges = self.graph.edge_list()
        shown, hidden = logic.split_edges_by_visibility(self.network, edges, theme.NODE_TYPES)
        self.assertEqual((len(shown), len(hidden)), (22, 0))
        shown, hidden = logic.split_edges_by_visibility(self.network, edges, ["Supplier"])
        self.assertEqual(len(shown) + len(hidden), 22)
        for edge in shown:
            self.assertEqual(self.network.nodes[edge.u].node_type, "Supplier")

    def test_kruskal_view_end_state_is_full_mst(self):
        steps = self.mst.steps
        accepted, current = logic.kruskal_view(steps, 0)
        self.assertEqual((accepted, current), ([], None))
        accepted, current = logic.kruskal_view(steps, len(steps))
        self.assertEqual(sorted(logic.edge_key(e) for e in accepted),
                         sorted(logic.edge_key(e) for e in self.mst.edges))
        self.assertIs(current, steps[-1])
        accepted, _ = logic.kruskal_view(steps, len(steps) + 5)   # clamped
        self.assertEqual(len(accepted), len(self.mst.edges))

    def test_mst_rows_sorted_by_cost(self):
        rows = logic.mst_rows(self.graph, self.mst)
        self.assertEqual(len(rows), 14)
        costs = [row["₱/ton"] for row in rows]
        self.assertEqual(costs, sorted(costs))
        self.assertAlmostEqual(sum(costs), self.mst.total_cost, places=1)

    def test_path_rows_and_orientation(self):
        sample = logic.pick_sample_route(self.network, self.mst, compare_routes)
        self.assertIsNotNone(sample)
        supplier, destination, comparison = sample
        rows = logic.path_leg_rows(self.graph, comparison.cheapest)
        self.assertEqual(rows[0]["From"], supplier)
        self.assertEqual(rows[-1]["To"], destination)
        self.assertAlmostEqual(rows[-1]["Running ₱/ton"], comparison.cheapest.total_cost, places=1)
        edge = comparison.cheapest.edges[0]
        shape = [(1, 1), (2, 2)]
        self.assertEqual(logic.oriented_leg_points(shape, edge.u, edge), shape)
        self.assertEqual(logic.oriented_leg_points(shape, edge.v, edge), [(2, 2), (1, 1)])

    def test_supplier_rows(self):
        from src.routing import cheapest_supplier
        target = self.network.find("Koronadal Branch").index
        ranking = cheapest_supplier(self.graph, target, self.network.indices_of_type("Supplier"))
        rows = logic.supplier_ranking_rows(self.graph, ranking, 10, order_total)
        self.assertEqual([row["Rank"] for row in rows], [1, 2, 3])
        self.assertEqual(rows[0]["Supplier"], "General Santos Supply Yard")
        self.assertAlmostEqual(rows[0]["Order total ₱"], rows[0]["₱/ton"] * 10, places=1)

    def test_kpi_cards(self):
        from src.metrics import compute_kpis
        cards = logic.kpi_cards(compute_kpis(self.graph, self.mst), 60.0)
        self.assertEqual(len(cards), 8)
        self.assertEqual(cards[0][1], "15")
        self.assertEqual(cards[-1][1], "₱60.00/L")

    def test_bucket_chains_show_every_key(self):
        lookup = self.network.lookup
        chains = logic.bucket_chains(lookup)
        self.assertEqual(len(chains), lookup.capacity())
        self.assertEqual(sum(len(chain) for chain in chains), lookup.size())
        rows = logic.non_empty_bucket_rows(lookup, highlight_bucket=lookup.locate("Davao")[0])
        self.assertEqual(sum(row["Chain length"] for row in rows), lookup.size())
        self.assertEqual(len([row for row in rows if row["Last lookup"]]), 1)
        summary = logic.bucket_summary(lookup)
        self.assertEqual(summary["keys"], lookup.size())
        self.assertEqual(summary["used"] + summary["empty"], lookup.capacity())


# --------------------------------------------------------------
# SECTION: Map builders (folium; skipped without the UI venv)
# --------------------------------------------------------------
class _NoShapeNetwork:
    """Network stand-in without shape_of -> straight-line fallback."""

    def __init__(self, network):
        self.nodes = network.nodes
        self.graph = network.graph


@unittest.skipUnless(HAS_FOLIUM, "folium not installed (use .venv/bin/python)")
class MapViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ui import map_view
        cls.map_view = map_view
        cls.network = build_network("data")
        cls.mst = kruskal_mst(cls.network.graph)

    def test_corridor_points_fallback_is_straight_line(self):
        edge = self.network.graph.edge_list()[0]
        points = self.map_view.corridor_points(_NoShapeNetwork(self.network), edge)
        u, v = self.network.nodes[edge.u], self.network.nodes[edge.v]
        self.assertEqual(points, [(u.lat, u.lon), (v.lat, v.lon)])

    def test_corridor_points_start_and_end_at_nodes(self):
        for edge in self.network.graph.edge_list():
            points = self.map_view.corridor_points(self.network, edge)
            u, v = self.network.nodes[edge.u], self.network.nodes[edge.v]
            self.assertAlmostEqual(points[0][0], u.lat, delta=0.05)
            self.assertAlmostEqual(points[-1][0], v.lat, delta=0.05)

    def test_path_points_follow_travel_order(self):
        _s, _d, comparison = logic.pick_sample_route(self.network, self.mst, compare_routes)
        path = comparison.contracted_only
        points = self.map_view.path_points(self.network, path)
        first = self.network.nodes[path.node_indices[0]]
        last = self.network.nodes[path.node_indices[-1]]
        self.assertAlmostEqual(points[0][0], first.lat, delta=0.05)
        self.assertAlmostEqual(points[-1][0], last.lat, delta=0.05)

    def test_full_map_has_all_nodes_and_corridors(self):
        fmap = self.map_view.build_base_map(self.network)
        self.map_view.add_corridors(fmap, self.network, self.network.graph.edge_list(), "all")
        self.map_view.add_nodes(fmap, self.network, selected="Davao Main Supply")
        _s, _d, comparison = logic.pick_sample_route(self.network, self.mst, compare_routes)
        self.map_view.add_route(fmap, self.network, comparison.cheapest, "route")
        self.map_view.add_route(fmap, self.network, comparison.contracted_only, "contracted")
        self.map_view.add_legend(fmap)
        html = fmap.get_root().render()
        self.assertEqual(html.count("L.marker("), 15)
        self.assertEqual(html.count("L.polyline("), 22 + 1)     # corridors + contracted route
        self.assertIn("antPath", html)
        self.assertIn("helmet-safety", html)
        self.assertIn("Legend", html)
        self.assertIn("basemaps.cartocdn.com", html)
        self.assertNotIn("apikey", html.lower())

    def test_node_filter(self):
        fmap = self.map_view.build_base_map(self.network, "OpenStreetMap")
        self.map_view.add_nodes(fmap, self.network, visible_types=["Supplier"])
        html = fmap.get_root().render()
        self.assertEqual(html.count("L.marker("), 3)
        self.assertIn("tile.openstreetmap.org", html)


if __name__ == "__main__":
    unittest.main()
