# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_app_pages.py
# Description: Runs streamlit_app.py under Streamlit's AppTest and
#              checks the page loads and the key clicks work (see the
#              module docstring), plus the base-network cache.
# Group members: Feevol Into
# ==============================================================
"""Page tests: the whole dashboard runs headless under AppTest.

AppTest runs streamlit_app.py like a browser session would, without a
browser: tests set widget values, click buttons and read back what the
page drew. Covered: the page loads with no exception; Generate with the
defaults; hub search through the hash table (picked, typed, city);
Clear route; the "Use it" supplier swap; rates apply only on Generate;
truck and via depot; the Kruskal slider and hash table view; the 2D/3D
map toggle (SP14) and 3D chart remount after a click (RM10); the rate
tables (D-050..D-053): a fee edit changes the route, validation and
Reset tables, Recommend truck and Use this truck. The intro overlay
(D-055) is switched off first ("intro_shown" = True).

BaseNetworkCacheTests checks that a new data_version (data or core code
changed) rebuilds the cached base network in ui/state.py.

Skipped when Streamlit is not installed (run with .venv/bin/python).
"""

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
# Start the app and read things back from an AppTest run.
INTRO_SHOWN_KEY = "intro_shown"     # ui/intro.py INTRO_SHOWN_KEY (INTERFACES §11)
DEFAULT_ROUTE_FEE_ROW = 5            # corridor_fees.csv row "Tagum Branch – Butuan Branch"


def open_app():
    """Start a fresh AppTest session of streamlit_app.py with the intro
    already marked as shown, run it once and return it."""
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(APP_FILE, default_timeout=TIMEOUT_SECONDS)
    app.session_state[INTRO_SHOWN_KEY] = True       # no intro overlay in tests
    app.run()
    return app


def legs_table(app):
    """The Route legs dataframe (column 'From → To')."""
    for frame in app.dataframe:
        value = frame.value
        if "From → To" in list(value.columns):
            return value
    return None


def route_hubs(app):
    """Hub names along the generated route, in travel order, read from
    the Route legs table."""
    legs = legs_table(app)
    hubs = []
    for text in legs["From → To"]:
        start, end = text.split(" → ")
        if not hubs:
            hubs.append(start)
        hubs.append(end)
    return hubs


def table_rows(app, key):
    """Copy of a rate table (list of row dicts) from session state."""
    return [dict(row) for row in app.session_state[key]]


def all_text(app):
    """All markdown, alert and caption text on the page, as one string."""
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
    """{label: value} of every st.metric tile on the page."""
    return {metric.label: metric.value for metric in app.metric}


# --------------------------------------------------------------
# SECTION: Tests
# --------------------------------------------------------------
# One test per interaction; each opens a fresh session with open_app().
@unittest.skipUnless(HAS_STREAMLIT, "streamlit not installed (use .venv/bin/python)")
class SinglePageTests(unittest.TestCase):
    """The single-page planner: loads cleanly and every main interaction
    gives the expected page."""

    @classmethod
    def setUpClass(cls):
        cls._old_cwd = os.getcwd()
        os.chdir(PROJECT_ROOT)            # build_network("data") is relative

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._old_cwd)

    def assertNoException(self, app):
        """Fail if the last run of the page raised any exception."""
        self.assertEqual([element.value for element in app.exception], [])

    def generate(self, app):
        """Press Generate plan, check the run was clean, and return the
        metric tiles as {label: value}."""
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
        self.assertIn("₱4,278.61/ton", text)              # contracted network in the stat strip
        self.assertIn("Planned for: 10-wheeler (fleet planning truck)", text)
        self.assertIn("Choose a supplier and a destination", text)
        self.assertNotIn("Total cost", metric_values(app))
        self.assertEqual(app.selectbox(key="plan_source").value, "Davao Main Supply")
        self.assertEqual(app.selectbox(key="plan_target").value, "Butuan Branch")
        self.assertEqual(app.number_input(key="plan_tons").value, 20.0)

    def test_generate_with_defaults_produces_results(self):
        app = open_app()
        values = self.generate(app)
        self.assertEqual(values["Total cost"], "₱22,885.71")
        self.assertEqual(values["Fuel"], "₱10,285.71")
        self.assertEqual(values["Crew"], "₱6,600.00")
        self.assertEqual(values["Maintenance"], "₱5,400.00")
        self.assertEqual(values["Tolls & fees"], "₱600.00")
        self.assertEqual(values["Trips × days"], "2 × 1 day")
        self.assertEqual(values["₱ per ton"], "₱1,144.29")
        self.assertEqual(app.session_state["map_layer"], "route")
        text = all_text(app)
        self.assertIn("Contracted corridors only", text)
        self.assertIn("Route 300.0 km", text)
        for part in ("Fuel", "Crew", "Maintenance", "Tolls & fees"):   # stacked-bar legend
            self.assertIn(f"{part} <b>", text)
        legs = legs_table(app)
        self.assertEqual(list(legs.columns), ["#", "From → To", "km", "Fuel ₱", "Crew ₱",
                                              "Maintenance ₱", "Fees ₱", "Subtotal ₱"])
        self.assertAlmostEqual(float(legs["Subtotal ₱"].sum()), 22885.71, places=1)
        self.assertEqual([b for b in app.button if b.key == "use_truck"], [])   # toggle off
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
        self.assertIn("Contracted corridors only: ₱1,460.10/ton (+₱330.99, +29.3%)",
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
        app.button(key="reset_tables").click().run()
        self.assertEqual(app.number_input(key="rate_diesel").value, 60.0)

    def test_truck_and_via_depot(self):
        app = open_app()
        app.selectbox(key="rate_truck").select("Trailer")
        app.selectbox(key="plan_via").select("Valencia Depot")
        values = self.generate(app)
        self.assertTrue(values["Trips × days"].startswith("1 ×"))   # 20 t fits one 25 t trailer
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
        self.assertEqual(metric_values(app)["Total cost"], "₱22,885.71")
        # Clicking a hub model fills the Plan panel through network.find().
        self.assertEqual(app.session_state["map3d_remount"], 0)
        app.session_state["main_map_3d"] = {
            "selection": {"indices": {"hubs_supplier": [1]},
                          "objects": {"hubs_supplier": [{"name": "Cagayan de Oro Supply Hub"}]}}}
        app.run()
        self.assertNoException(app)
        self.assertEqual(app.session_state["plan_source"], "Cagayan de Oro Supply Hub")
        # RM10: the applied pick remounts the chart under a new key.
        self.assertEqual(app.session_state["map3d_remount"], 1)
        from ui.map3d import chart_key
        self.assertEqual(chart_key(app.session_state["map3d_remount"]), "main_map_3d_1")
        app.toggle(key="map_3d").set_value(False).run()
        self.assertNoException(app)
        self.assertEqual(len(app.get("deck_gl_json_chart")), 0)
        self.assertGreater(len(app.get("component_instance")), 0)
        self.assertEqual(app.session_state["plan_source"], "Cagayan de Oro Supply Hub")


    # ----------------------------------------------------------
    # Rate tables (D-050..D-053)
    # ----------------------------------------------------------
    def test_rate_tables_tabs_and_crew_line(self):
        app = open_app()
        labels = [tab.label for tab in app.tabs]
        for label in ("Trucks", "Crew pay", "Tolls & fees", "Maintenance"):
            self.assertIn(label, labels)
        self.assertEqual(len(app.data_editor), 3)            # trucks, crew, fees
        text = all_text(app)
        self.assertIn("10-wheeler crew: 1 driver + 2 helpers = ₱3,300.00/day ≈ ₱8.25/km", text)
        self.assertIn("Edit it in the Trucks tab", text)
        self.assertIn("estimate", text)
        self.assertFalse(app.button(key="generate_plan").disabled)
        # Filter box: only the Davao corridors are shown in the fee editor.
        app.text_input(key="fee_filter").input("davao").run()
        self.assertNoException(app)
        fee_frames = [frame.value for frame in app.data_editor
                      if "fee_trailer" in list(frame.value.columns)]
        self.assertEqual(len(fee_frames), 1)
        self.assertEqual(len(fee_frames[0]), 4)
        self.assertIn("data/corridor_fees.csv", all_text(app))   # Under the hood

    def test_high_fee_on_the_default_route_changes_the_route(self):
        app = open_app()
        self.generate(app)
        before = route_hubs(app)
        self.assertEqual(before, ["Davao Main Supply", "Tagum Branch", "Butuan Branch"])
        fees = table_rows(app, "table_fees")
        row = fees[DEFAULT_ROUTE_FEE_ROW]
        self.assertEqual({row["from_name"], row["to_name"]}, {"Tagum Branch", "Butuan Branch"})
        row["fee_10_wheeler"] = 100000.0                     # what the fee editor stores
        app.session_state["table_fees"] = fees
        app.run()
        self.assertEqual(route_hubs(app), before)           # nothing changes before Generate
        self.generate(app)
        after = route_hubs(app)
        self.assertNotEqual(after, before)
        self.assertNotIn("Tagum Branch → Butuan Branch", list(legs_table(app)["From → To"]))
        self.assertEqual(after[0], "Davao Main Supply")
        self.assertEqual(after[-1], "Butuan Branch")
        # Reset tables restores the file fee; the next Generate goes back.
        app.button(key="reset_tables").click().run()
        self.assertEqual(table_rows(app, "table_fees")[DEFAULT_ROUTE_FEE_ROW]["fee_10_wheeler"],
                         150.0)
        self.generate(app)
        self.assertEqual(route_hubs(app), before)

    def test_validation_blocks_a_negative_value_until_reset(self):
        app = open_app()
        trucks = table_rows(app, "table_trucks")
        trucks[0]["payload_tons"] = -8.0
        app.session_state["table_trucks"] = trucks
        app.run()
        self.assertNoException(app)
        self.assertTrue(app.button(key="generate_plan").disabled)
        text = all_text(app)
        self.assertIn("6-wheeler: Truck capacity (tons) must be more than 0.", text)
        self.assertIn("to enable Generate plan", text)
        self.assertNotIn("generated_plan", app.session_state)   # disabled: cannot be clicked
        app.button(key="reset_tables").click().run()
        self.assertNoException(app)
        self.assertEqual(table_rows(app, "table_trucks")[0]["payload_tons"], 8.0)
        self.assertFalse(app.button(key="generate_plan").disabled)
        self.assertNotIn("to enable Generate plan", all_text(app))

    def test_recommend_truck_and_use_this_truck(self):
        app = open_app()
        app.toggle(key="rate_recommend").set_value(True)
        self.generate(app)
        markdown = [element.value for element in app.markdown]
        rows = [value for value in markdown if 'class="pv-rec-truck"' in value]
        self.assertEqual(len(rows), 3)
        self.assertIn(">Trailer</span></b>", rows[0])          # cheapest first, bold
        self.assertIn("Recommended</span>", rows[0])
        self.assertEqual(sum("Recommended</span>" in value for value in rows), 1)
        self.assertIn("10-wheeler</span> <span class=\"pv-muted\">· in use", rows[1])
        self.assertEqual(metric_values(app)["Total cost"], "₱22,885.71")
        app.button(key="use_truck").click().run()
        self.assertNoException(app)
        self.assertEqual(app.session_state["rate_truck"], "Trailer")
        self.assertEqual(app.session_state["generated_plan"]["truck"], "Trailer")
        self.assertEqual(metric_values(app)["Total cost"], "₱15,200.00")
        self.assertEqual([b for b in app.button if b.key == "use_truck"], [])   # now in use
        rows = [element.value for element in app.markdown if 'class="pv-rec-truck"' in element.value]
        self.assertIn("Trailer", rows[0])
        self.assertIn("· in use", rows[0])


@unittest.skipUnless(HAS_STREAMLIT, "streamlit not installed (use .venv/bin/python)")
class BaseNetworkCacheTests(unittest.TestCase):
    """A new data_version (data or core code changed, e.g. a Streamlit
    Cloud update without a restart) must rebuild the cached base network."""

    @classmethod
    def setUpClass(cls):
        cls._old_cwd = os.getcwd()
        os.chdir(PROJECT_ROOT)

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._old_cwd)

    def setUp(self):
        from ui import state
        self.state = state
        state.build_base_network.clear()

    def tearDown(self):
        self.state.build_base_network.clear()

    def test_same_version_gives_the_same_network(self):
        first = self.state.build_base_network("version-a")
        self.assertIs(self.state.build_base_network("version-a"), first)

    def test_changed_version_rebuilds_the_network(self):
        first = self.state.build_base_network("version-a")
        second = self.state.build_base_network("version-b")
        self.assertIsNot(first, second)
        self.assertIsNotNone(second.config.planning_truck)

    def test_version_is_stable_and_covers_data_and_core(self):
        version = self.state.current_data_version()
        self.assertEqual(version, self.state.current_data_version())
        self.assertIn("data/edges.csv:", version)
        self.assertIn("data/config.json:", version)
        self.assertIn("src/network.py:", version)

    def test_get_base_network_has_the_needed_parts(self):
        network = self.state.get_base_network()
        self.assertTrue(self.state.has_needed_parts(network))
        self.assertIs(self.state.get_base_network(), network)

    def test_old_network_object_is_detected(self):
        class OldConfig:
            """Stand-in for a config made by older code (no planning truck)."""
            diesel_price_php_per_liter = 60.0

        class OldNetwork:
            """Stand-in for a Network made by older code (no rates)."""
            config = OldConfig()

        self.assertFalse(self.state.has_needed_parts(OldNetwork()))


if __name__ == "__main__":
    unittest.main()
