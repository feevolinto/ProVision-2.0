# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        streamlit_app.py
# Description: ProVision 2.0 single-page planner (D-040): top bar, stat
#              strip, big map (2D folium or 3D pydeck, SP14), Plan a
#              delivery panel, results, Network plan and Under the hood
#              expanders, footer. Intro splash once per session (D-055,
#              ?intro=off disables it; footer link replays it).
#              Run: streamlit run streamlit_app.py
# Group members: Feevol Into
# ==============================================================

import streamlit as st
from streamlit_folium import st_folium

from src.metrics import compute_kpis
from ui import intro, map3d, map_view, state
from ui.formatters import peso, percent
from ui.logic import verified_counts
from ui.network_plan import render_network_plan
from ui.plan_panel import render_plan_panel
from ui.results import render_results
from ui.theme import (APP_NAME, inject_global_css, legend_3d_html, render_footer, render_html,
                      render_top_bar, stat_strip_html)
from ui.under_the_hood import render_under_the_hood

MAP_HEIGHT = 540

# --------------------------------------------------------------
# SECTION: Page config (must be the first Streamlit call)
# --------------------------------------------------------------
st.set_page_config(page_title=APP_NAME, page_icon="⬢", layout="wide",
                   initial_sidebar_state="collapsed")
inject_global_css()
state.init_state()

# --------------------------------------------------------------
# SECTION: Current network, MST and generated plan
# --------------------------------------------------------------
config = state.active_config()
network = state.get_network(config)
mst = state.get_mst(config)
plan = state.current_plan()

# --------------------------------------------------------------
# SECTION: Intro splash (D-055): CSS overlay; the dashboard renders under it
# --------------------------------------------------------------
if (st.query_params.get(intro.INTRO_QUERY_PARAM) != "off"
        and not st.session_state.get(intro.INTRO_SHOWN_KEY)):
    intro.render_intro(network)
    st.session_state[intro.INTRO_SHOWN_KEY] = True

# --------------------------------------------------------------
# SECTION: Top bar and stat strip
# --------------------------------------------------------------
render_top_bar()
kpis = compute_kpis(network.graph, mst)
verified, corridor_total = verified_counts(network.edges)
render_html(stat_strip_html([
    (f"{kpis.node_count} hubs · {kpis.corridor_count} corridors", ""),
    ("Contracted network", f"{peso(kpis.contracted_cost)}/ton "
                           f"(saves {percent(kpis.savings_percent)})"),
    ("Diesel", f"{peso(config.diesel_price_php_per_liter)}/L"),
    (f"{verified}/{corridor_total}", "km verified"),
]))

# --------------------------------------------------------------
# SECTION: Big map, 2D or 3D (click a hub -> fills the Plan panel)
# --------------------------------------------------------------
layer = st.session_state.get(state.KEY_LAYER) or "all"
map_plan = plan if plan and not plan["error"] else None
focus = st.session_state.get(state.KEY_FOCUS)
clicked_name = None
if st.session_state.get(state.KEY_3D):
    deck = map3d.build_deck(network, layer, map_plan, mst, focus=focus)
    with st.container(key="main_map_card"):
        selection = st.pydeck_chart(deck, height=MAP_HEIGHT, on_select="rerun",
                                    selection_mode="single-object", key=state.map3d_chart_key())
    legend_layer = layer if (layer != "route" or map_plan is not None) else "all"
    render_html(legend_3d_html(legend_layer, planning_truck=network.truck_name))
    clicked_name = map3d.selected_hub_name(selection)
    if clicked_name is None:
        st.session_state.pop(state.KEY_LAST_CLICK, None)   # re-clicking a hub fills again
else:
    fmap = map_view.build_map(network, layer, map_plan, mst, focus=focus, height=MAP_HEIGHT)
    with st.container(key="main_map_card"):
        clicked = st_folium(fmap, key="main_map", height=MAP_HEIGHT, use_container_width=True,
                            returned_objects=["last_object_clicked_tooltip"])
    if isinstance(clicked, dict):
        clicked_name = clicked.get("last_object_clicked_tooltip")
if layer == "route" and map_plan is None:
    st.caption("My route: no plan yet. Choose a supplier and a destination below, then press "
               "Generate plan.")
state.apply_map_click(clicked_name)
state.show_pending_toast()

# --------------------------------------------------------------
# SECTION: Plan panel, results, expanders, footer
# --------------------------------------------------------------
render_plan_panel()
render_results(plan)
st.write("")
render_network_plan(network, mst)
render_under_the_hood(network)
render_footer()
intro.render_replay_link()
