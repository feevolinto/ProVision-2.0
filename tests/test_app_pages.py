# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_app_pages.py
# Description: Every dashboard page runs under Streamlit's AppTest
#              with no exception, plus the key interactions: node
#              details, route prefill, lookup, slider, settings.
# Group members: Feevol Into
# ==============================================================

import importlib.util
import os
import unittest

HAS_STREAMLIT = (importlib.util.find_spec("streamlit") is not None
                 and importlib.util.find_spec("streamlit_folium") is not None)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_FILE = os.path.join(PROJECT_ROOT, "streamlit_app.py")
PAGES = ["overview", "network_map", "contracted", "route_planner", "node_lookup", "settings"]
TIMEOUT_SECONDS = 60


# --------------------------------------------------------------
# SECTION: Helpers
# --------------------------------------------------------------
def open_page(page, session=None):
    """Run the app, then switch to `page` (session values set first)."""
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(APP_FILE, default_timeout=TIMEOUT_SECONDS)
    for key, value in (session or {}).items():
        app.session_state[key] = value
    app.run()
    if page != "overview":
        app.switch_page(f"app_pages/{page}.py").run()
    return app


def all_text(app):
    parts = [element.value for element in app.markdown]
    for group in (app.success, app.info, app.warning, app.error, app.caption):
        parts += [str(element.value) for element in group]
    return "\n".join(parts)


def metric_values(app):
    return {metric.label: metric.value for metric in app.metric}


# --------------------------------------------------------------
# SECTION: Tests
# --------------------------------------------------------------
@unittest.skipUnless(HAS_STREAMLIT, "streamlit not installed (use .venv/bin/python)")
class AppPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._old_cwd = os.getcwd()
        os.chdir(PROJECT_ROOT)            # build_network("data") is relative

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._old_cwd)

    def assertNoException(self, app):
        self.assertEqual([element.value for element in app.exception], [])

    def test_every_page_runs(self):
        for page in PAGES:
            with self.subTest(page=page):
                app = open_page(page)
                self.assertNoException(app)
                text = all_text(app)
                self.assertIn("ProVision 2.0", text)
                self.assertIn("CMSC 122 · Feevol Into", text)

    def test_overview_kpis_match_selftest_numbers(self):
        app = open_page("overview")
        values = metric_values(app)
        self.assertEqual(values["Nodes"], "15")
        self.assertEqual(values["Corridors"], "22")
        self.assertEqual(values["Contracted network cost"], "₱5,071.21/ton")
        self.assertEqual(values["Diesel price"], "₱60.00/L")

    def test_network_map_details_for_selected_node(self):
        app = open_page("network_map", {"selected_node": "Davao Main Supply"})
        self.assertNoException(app)
        self.assertIn("Davao Main Supply", all_text(app))
        labels = [button.label for button in app.button]
        self.assertIn("Route from here", labels)
        self.assertNotIn("Route to here", labels)

    def test_route_from_here_prefills_planner(self):
        app = open_page("network_map", {"selected_node": "Mati Project Site"})
        app.button(key="map_details_to").click().run()
        self.assertNoException(app)
        self.assertEqual(app.session_state["rp_destination"], "Mati Project Site")
        self.assertEqual(app.session_state["rp_delivery"], "Project site")
        self.assertIn("Cost per ton", metric_values(app))

    def test_route_planner_find_and_compare(self):
        app = open_page("route_planner")
        app.selectbox(key="rp_supplier").select("Cagayan de Oro Supply Hub")
        app.radio(key="rp_delivery").set_value("Branch restock").run()
        app.selectbox(key="rp_destination").select("Koronadal Branch")
        app.number_input(key="rp_tons").set_value(10.0)
        app.button(key="rp_find").click().run()
        self.assertNoException(app)
        values = metric_values(app)
        self.assertEqual(values["Cost per ton"], "₱1,334.53/ton")
        self.assertEqual(values["Order total (10 tons)"], "₱13,345.30")
        self.assertIn("Contracted corridors only: ₱1,727.87/ton (+₱393.34, +29.5%)", all_text(app))
        # Tab 2: cheapest supplier for Koronadal Branch.
        app.selectbox(key="cs_destination").select("Koronadal Branch").run()
        self.assertNoException(app)
        self.assertIn("**General Santos Supply Yard** at ₱154.52/ton", all_text(app))

    def test_lookup_is_case_and_space_insensitive_and_takes_cities(self):
        app = open_page("node_lookup")
        self.assertNoException(app)
        values = metric_values(app)
        self.assertEqual(values["Matched key"], "facility name")     # "  davao MAIN supply "
        self.assertIn("Davao Main Supply", all_text(app))
        app.text_input(key="lookup_query").input("cagayan DE oro").run()
        values = metric_values(app)
        self.assertEqual(values["Matched key"], "city")
        self.assertIn("Cagayan de Oro Supply Hub", all_text(app))
        app.text_input(key="lookup_query").input("Atlantis").run()
        self.assertIn('No node found for "Atlantis"', all_text(app))

    def test_lookup_hash_view_counts(self):
        app = open_page("node_lookup")
        values = metric_values(app)
        from src.network import build_network
        lookup = build_network("data").lookup
        self.assertEqual(values["Capacity (buckets)"], str(lookup.capacity()))
        self.assertEqual(values["Keys stored"], str(lookup.size()))

    def test_kruskal_slider_end_and_start(self):
        app = open_page("contracted")
        self.assertNoException(app)
        slider = app.slider(key="kruskal_step")
        self.assertEqual(slider.value, slider.max)                    # end = full MST
        self.assertIn("14 of 14 contracted corridors", all_text(app))
        slider.set_value(1).run()
        self.assertIn("Step 1:", all_text(app))
        self.assertIn("added", all_text(app))

    def test_settings_recompute_changes_overview(self):
        app = open_page("settings")
        app.number_input(key="set_diesel").set_value(80.0)
        app.get("form_submit_button")[0].click().run()
        self.assertNoException(app)
        self.assertIn("Contracted cost after", metric_values(app))
        app.switch_page("app_pages/overview.py").run()
        values = metric_values(app)
        self.assertEqual(values["Diesel price"], "₱80.00/L")
        self.assertNotEqual(values["Contracted network cost"], "₱5,071.21/ton")
        app.switch_page("app_pages/settings.py").run()
        app.button(key="settings_reset").click().run()
        app.switch_page("app_pages/overview.py").run()
        self.assertEqual(metric_values(app)["Diesel price"], "₱60.00/L")


if __name__ == "__main__":
    unittest.main()
