# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_app_pages.py
# Description: The single-page planner (D-040) runs under Streamlit's
#              AppTest with no exception, plus the key interactions:
#              Generate with defaults, hub search dropdown through the
#              hash table, Clear route, "Use it" supplier swap, rates apply on Generate,
#              via depot, Kruskal slider, 2D/3D map toggle (SP14).
# Group members: Feevol Into
# ==============================================================

import importlib.util
import os
import unittest

HAS_STREAMLIT = (importlib.util.find_spec("streamlit") is not None
                 and importlib.util.find_spec("streamlit_folium") is not None)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_FILE = os.path.join(PROJECT_ROOT, "streamlit_app.py")
TIMEOUT_SECONDS = 60


# --------------------------------------------------------------
# SECTION: Helpers
# --------------------------------------------------------------
def open_app():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(APP_FILE, default_timeout=TIMEOUT_SECONDS)
    app.run()
    return app


def all_text(app):
    parts = [element.value for element in app.markdown]
    for group in (app.success, app.info, app.warning, app.error, app.caption):
        parts += [str(element.value) for element in group]
    return "\n".join(parts)


def type_in_search(app, text):
    """Free text in the hub dropdown (accept_new_options). AppTest only
    sends listed options, so the typed text is added to the test's copy of
    the option list; the frontend sends new text the same way."""
    search = app.selectbox(key="hub_search")
    search.options.append(text)
    search.set_value(text)
    return app.run()


def metric_values(app):
    return {metric.label: metric.value for metric in app.metric}


# --------------------------------------------------------------
# SECTION: Tests
# --------------------------------------------------------------
@unittest.skipUnless(HAS_STREAMLIT, "streamlit not installed (use .venv/bin/python)")
class SinglePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._old_cwd = os.getcwd()
        os.chdir(PROJECT_ROOT)            # build_network("data") is relative

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._old_cwd)

    def assertNoException(self, app):
        self.assertEqual([element.value for element in app.exception], [])

    def generate(self, app):
        app.button(key="generate_plan").click().run()
        self.assertNoException(app)
        return metric_values(app)

    def test_page_loads_with_empty_state(self):
        app = open_app()
        self.assertNoException(app)
        text = all_text(app)
        self.assertIn("ProVision", text)
        self.assertIn("CMSC 122 · Feevol Into", text)
        self.assertIn("15 hubs · 22 corridors", text)
        self.assertIn("₱5,071.21/ton", text)              # contracted network in the stat strip
        self.assertIn("Choose a supplier and a destination", text)
        self.assertNotIn("Total cost", metric_values(app))
        self.assertEqual(app.selectbox(key="plan_source").value, "Davao Main Supply")
        self.assertEqual(app.selectbox(key="plan_target").value, "Butuan Branch")
        self.assertEqual(app.number_input(key="plan_tons").value, 20.0)

    def test_generate_with_defaults_produces_results(self):
        app = open_app()
        values = self.generate(app)
        self.assertEqual(values["Total cost"], "₱25,285.71")
        self.assertEqual(values["Fuel"], "₱10,285.71")
        self.assertEqual(values["Other costs"], "₱15,000.00")
        self.assertEqual(values["Distance"], "300.0 km")
        self.assertEqual(values["Trips"], "2")
        self.assertEqual(values["₱ per ton"], "₱1,264.29")
        self.assertEqual(app.session_state["map_layer"], "route")
        text = all_text(app)
        self.assertIn("Contracted corridors only", text)
        self.assertIn("Driver", text)                       # stacked-bar legend
        self.assertNotIn("Choose a supplier and a destination", text)

    def test_search_dropdown_lists_every_hub(self):
        app = open_app()
        search = app.selectbox(key="hub_search")
        self.assertIsNone(search.value)
        self.assertEqual(len(search.options), 15)
        self.assertIn("Davao Main Supply · Supplier", search.options)
        self.assertIn("Mati Project Site · Project site", search.options)

    def test_picking_a_hub_goes_through_the_hash_table(self):
        app = open_app()
        app.selectbox(key="hub_search").select("Tagum Branch").run()
        self.assertNoException(app)
        self.assertEqual(app.session_state["focus_hub"], "Tagum Branch")
        from src.network import build_network
        bucket, position = build_network("data").lookup.locate("Tagum Branch")
        expected = f"found in bucket {bucket}, position {position}"
        self.assertIn(expected, all_text(app))
        self.assertTrue(any(expected in toast.value for toast in app.toast))

    def test_typed_text_and_city_resolve(self):
        app = open_app()
        type_in_search(app, "  davao MAIN supply ")
        self.assertNoException(app)
        self.assertEqual(app.session_state["focus_hub"], "Davao Main Supply")
        self.assertEqual(app.selectbox(key="hub_search").value, "Davao Main Supply")
        from src.network import build_network
        bucket, position = build_network("data").lookup.locate("  davao MAIN supply ")
        self.assertIn(f"found in bucket {bucket}, position {position}", all_text(app))
        type_in_search(app, "davao")
        self.assertNoException(app)
        self.assertEqual(app.session_state["focus_hub"], "Davao Main Supply")
        self.assertIn("Last search `davao`", all_text(app))
        type_in_search(app, "Atlantis")
        self.assertNoException(app)
        self.assertIn('No hub named "Atlantis"', all_text(app))

    def test_clear_route_removes_the_plan_and_keeps_inputs(self):
        app = open_app()
        self.assertEqual([b for b in app.button if b.key == "clear_route"], [])
        app.selectbox(key="plan_source").select("Cagayan de Oro Supply Hub")
        app.selectbox(key="plan_via").select("Valencia Depot")
        app.number_input(key="plan_tons").set_value(12.0)
        app.number_input(key="rate_diesel").set_value(70.0)
        self.generate(app)
        self.assertIn("Total cost", metric_values(app))
        for key in ("clear_route", "clear_route_results"):
            app.button(key=key).click().run()
            self.assertNoException(app)
            self.assertNotIn("generated_plan", app.session_state)
            self.assertEqual(app.session_state["map_layer"], "all")
            self.assertIn("Choose a supplier and a destination", all_text(app))
            self.assertNotIn("Total cost", metric_values(app))
            self.assertEqual([b for b in app.button if b.key.startswith("clear_route")], [])
            self.assertEqual(app.selectbox(key="plan_source").value, "Cagayan de Oro Supply Hub")
            self.assertEqual(app.selectbox(key="plan_via").value, "Valencia Depot")
            self.assertEqual(app.selectbox(key="plan_target").value, "Butuan Branch")
            self.assertEqual(app.number_input(key="plan_tons").value, 12.0)
            self.assertEqual(app.number_input(key="rate_diesel").value, 70.0)
            self.generate(app)

    def test_my_route_layer_without_plan(self):
        app = open_app()
        app.session_state["map_layer"] = "route"
        app.run()
        self.assertNoException(app)
        self.assertIn("My route: no plan yet", all_text(app))

    def test_use_it_swaps_supplier_and_regenerates(self):
        app = open_app()
        app.selectbox(key="plan_source").select("Cagayan de Oro Supply Hub")
        app.selectbox(key="plan_target").select("Koronadal Branch")
        self.generate(app)
        self.assertIn("Contracted corridors only: ₱1,727.87/ton (+₱393.34, +29.5%)",
                      all_text(app))
        self.assertIn("General Santos Supply Yard", all_text(app))
        before = metric_values(app)["Total cost"]
        app.button(key="use_supplier").click().run()
        self.assertNoException(app)
        self.assertEqual(app.session_state["plan_source"], "General Santos Supply Yard")
        self.assertEqual(app.session_state["generated_plan"]["source"],
                         "General Santos Supply Yard")
        self.assertNotEqual(metric_values(app)["Total cost"], before)
        self.assertEqual([b for b in app.button if b.key == "use_supplier"], [])  # no tip now

    def test_rates_apply_only_on_generate(self):
        app = open_app()
        app.number_input(key="rate_diesel").set_value(80.0).run()
        self.assertNoException(app)
        self.assertIn("₱60.00/L", all_text(app))            # unchanged until Generate
        self.generate(app)
        self.assertIn("₱80.00/L", all_text(app))
        app.button(key="reset_rates").click().run()
        self.assertEqual(app.number_input(key="rate_diesel").value, 60.0)

    def test_truck_and_via_depot(self):
        app = open_app()
        app.selectbox(key="rate_truck").select("Trailer")
        app.selectbox(key="plan_via").select("Valencia Depot")
        values = self.generate(app)
        self.assertEqual(values["Trips"], "1")              # 20 t fits one 25 t trailer
        self.assertIn("Valencia Depot", all_text(app))
        app.radio(key="plan_delivery").set_value("Project site").run()
        self.assertNoException(app)
        self.assertIn("Project Site", app.selectbox(key="plan_target").value)

    def test_kruskal_slider_and_hash_view(self):
        app = open_app()
        slider = app.slider(key="kruskal_step")
        self.assertEqual(slider.value, slider.max)          # end = full MST
        self.assertIn("14 of 14 contracted corridors", all_text(app))
        slider.set_value(1).run()
        self.assertNoException(app)
        self.assertIn("Step 1:", all_text(app))
        from src.network import build_network
        lookup = build_network("data").lookup
        values = metric_values(app)
        self.assertEqual(values["Capacity (buckets)"], str(lookup.capacity()))
        self.assertEqual(values["Keys stored"], str(lookup.size()))

    def test_3d_toggle_generate_click_and_back_to_2d(self):
        app = open_app()
        self.assertFalse(app.toggle(key="map_3d").value)
        self.assertEqual(len(app.get("deck_gl_json_chart")), 0)
        self.assertGreater(len(app.get("component_instance")), 0)      # folium map
        app.toggle(key="map_3d").set_value(True).run()
        self.assertNoException(app)
        self.assertEqual(len(app.get("deck_gl_json_chart")), 1)
        deck_json = app.get("deck_gl_json_chart")[0].proto.json
        self.assertIn("ScenegraphLayer", deck_json)
        self.assertIn("app/static/models/supplier.glb", deck_json)
        self.assertNotIn("ColumnLayer", deck_json)
        self.assertIn("Model size = stock capacity", all_text(app))
        self.generate(app)
        deck_json = app.get("deck_gl_json_chart")[0].proto.json
        self.assertIn("route_cheapest", deck_json)
        self.assertEqual(metric_values(app)["Total cost"], "₱25,285.71")
        # Clicking a hub model fills the Plan panel through network.find().
        app.session_state["main_map_3d"] = {
            "selection": {"indices": {"hubs_supplier": [1]},
                          "objects": {"hubs_supplier": [{"name": "Cagayan de Oro Supply Hub"}]}}}
        app.run()
        self.assertNoException(app)
        self.assertEqual(app.session_state["plan_source"], "Cagayan de Oro Supply Hub")
        app.toggle(key="map_3d").set_value(False).run()
        self.assertNoException(app)
        self.assertEqual(len(app.get("deck_gl_json_chart")), 0)
        self.assertGreater(len(app.get("component_instance")), 0)
        self.assertEqual(app.session_state["plan_source"], "Cagayan de Oro Supply Hub")


if __name__ == "__main__":
    unittest.main()
