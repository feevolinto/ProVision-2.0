# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        streamlit_app.py
# Description: ProVision 2.0 single-page planner (D-040): top bar, stat
#              strip, big map (2D folium or 3D MapLibre, D-058), Plan a
#              delivery panel, results, Network plan and Under the hood
#              expanders, footer. Intro splash once per session (D-055,
#              ?intro=off disables it; footer link replays it).
#              Run: streamlit run streamlit_app.py
# Group members: Feevol Into
# ==============================================================
"""ProVision 2.0 dashboard entry point (UI layer).

Streamlit runs this script from top to bottom on EVERY rerun, i.e. after
each click, slider move or map click. The order of the sections below is
therefore the order things happen on screen and in time:

1. page config, global CSS and default session-state values;
2. the current network and its MST, taken from the cache in ui/state.py
   (build_network / Network.reweighted / kruskal_mst run there, once per
   cost setting, not on every rerun);
3. the intro splash (first visit only);
4. top bar and stat strip (numbers from src.metrics.compute_kpis);
5. the big map (folium 2D or our own 3D map) and the hub the user clicked;
6. the Plan a delivery panel, the results, the two expanders and footer.

This file only wires pieces together. It never computes a path, a
spanning tree or a hash: those come from src/ through ui/state.py.
"""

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

# Height of the big map in pixels; the 2D and 3D maps use the same value
# so switching between them does not make the page jump.
MAP_HEIGHT = 540

# --------------------------------------------------------------
# SECTION: Page config (must be the first Streamlit call)
# --------------------------------------------------------------
# Sets the browser tab title and the wide layout, injects the app's CSS
# and fills in default session-state values on the first run only.
st.set_page_config(page_title=APP_NAME, page_icon="⬢", layout="wide",
                   initial_sidebar_state="collapsed")
inject_global_css()
state.init_state()

# --------------------------------------------------------------
# SECTION: Current network, MST and generated plan
# --------------------------------------------------------------
# The cost settings the user applied decide which network we draw.
# get_network / get_mst return cached results (build_network,
# Network.reweighted and kruskal_mst run inside ui/state.py), and
# current_plan is the last plan made with "Generate plan" (or None).
config = state.active_config()
network = state.get_network(config)
mst = state.get_mst(config)
plan = state.current_plan()

# --------------------------------------------------------------
# SECTION: Intro splash (D-055): CSS overlay; the dashboard renders under it
# --------------------------------------------------------------
# Shown once per browser session. The intro is a CSS animation that
# fades out by itself, so the script does not wait for it; the dashboard
# below is drawn underneath at the same time. "?intro=off" in the URL
# skips it (handy for a quick demo; checked in tests/test_intro.py).
if (st.query_params.get(intro.INTRO_QUERY_PARAM) != "off"
        and not st.session_state.get(intro.INTRO_SHOWN_KEY)):
    intro.render_intro(network)
    st.session_state[intro.INTRO_SHOWN_KEY] = True

# --------------------------------------------------------------
# SECTION: Top bar and stat strip
# --------------------------------------------------------------
# The stat strip summarises the network in four tiles. compute_kpis
# (src/metrics.py) adds up the MST and all-corridor costs; verified_counts
# counts corridors whose road distance was checked by hand.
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
# The layer picker (all / contracted / route) and the 2D/3D toggle live in
# session state. A plan with an error is not drawn. Both map widgets report
# the clicked hub name; apply_map_click then looks it up with
# network.find() and fills the supplier or destination box.
layer = st.session_state.get(state.KEY_LAYER) or "all"
map_plan = plan if plan and not plan["error"] else None
focus = st.session_state.get(state.KEY_FOCUS)
clicked_name = None
if st.session_state.get(state.KEY_3D):
    # The rest state uses the planning truck's network and MST; build_payload
    # prices a shown route with the network stored in the plan itself (D-060).
    payload = map3d.build_payload(network, layer, map_plan, mst, state.get_land_outline(),
                                  focus=focus)
    # The keyed container gives the CSS a stable class to style the map card.
    with st.container(key="main_map_card"):
        clicked_name = map3d.render_map3d(payload, height=MAP_HEIGHT)
    # "My route" with no plan yet would show an empty legend, so fall back to "all".
    legend_layer = layer if (layer != "route" or map_plan is not None) else "all"
    render_html(legend_3d_html(legend_layer, planning_truck=network.truck_name))
    # Our map reports each click exactly once, so clicking a hub again fills again.
    st.session_state.pop(state.KEY_LAST_CLICK, None)
    st.session_state[state.KEY_3D_USED] = True
else:
    fmap = map_view.build_map(network, layer, map_plan, mst, focus=focus, height=MAP_HEIGHT)
    with st.container(key="main_map_card"):
        clicked = st_folium(fmap, key="main_map", height=MAP_HEIGHT, use_container_width=True,
                            returned_objects=["last_object_clicked_tooltip"])
    # Only the tooltip (the hub name) is sent back, so panning or zooming the
    # map does not trigger a rerun.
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
# The rest of the page, top to bottom. Each render_* function lives in
# ui/ and only draws data that the core already produced.
render_plan_panel()
render_results(plan)
st.write("")   # a blank line of spacing above the expanders
render_network_plan(network, mst)
render_under_the_hood(network)
render_footer()
intro.render_replay_link()
# The drawing libraries (MapLibre, deck.gl) are sent once, when 3D is first
# opened, and then stay on the page (invisible) so the browser keeps them.
if st.session_state.get(state.KEY_3D_USED):
    map3d.render_library()
