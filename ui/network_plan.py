# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/network_plan.py
# Description: "Network plan" expander (D-044): contracted-network
#              totals and savings, the Kruskal slider + Play over
#              mst.steps with a compact map, and the contracted
#              corridors table, captioned with the fleet planning truck
#              (D-052). Replays results; computes no tree.
# Group members: Feevol Into
# ==============================================================

import streamlit as st
from streamlit_folium import st_folium

from src.metrics import compute_kpis
from ui import map_view
from ui.formatters import km, kruskal_caption, peso, percent, planning_caption
from ui.logic import kruskal_view, mst_rows
from ui.theme import render_table

STEP_KEY = "kruskal_step"
PLAYING_KEY = "kruskal_playing"
PLAY_INTERVAL_SECONDS = 1.0
KRUSKAL_MAP_HEIGHT = 360


# --------------------------------------------------------------
# SECTION: Entry point
# --------------------------------------------------------------
def render_network_plan(network, mst):
    graph = network.graph
    with st.expander("Network plan — contracted corridors (Kruskal)"):
        kpis = compute_kpis(graph, mst)
        st.caption(planning_caption(network.truck_name))
        totals = st.columns(4)
        totals[0].metric("Contracted network", f"{peso(mst.total_cost)}/ton")
        totals[1].metric("Contracted length", km(mst.total_distance_km))
        totals[2].metric("All corridors", f"{peso(kpis.all_corridors_cost)}/ton")
        totals[3].metric("Savings", f"{peso(kpis.savings)} ({percent(kpis.savings_percent)})")

        player_column, table_column = st.columns([3, 2])
        with player_column:
            _kruskal_player(network, mst)
        with table_column:
            st.markdown(f"**Contracted corridors** ({len(mst.edges)} of {graph.edge_count()}), "
                        "click a header to sort")
            render_table(mst_rows(graph, mst))
            st.caption("A spanning tree of n hubs has n − 1 corridors. Contracting these keeps "
                       "every hub connected at the lowest total ₱/ton.")


# --------------------------------------------------------------
# SECTION: Kruskal slider + Play (D-036)
# --------------------------------------------------------------
def _kruskal_player(network, mst):
    steps = mst.steps
    last_step = len(steps)
    # Start at the end (= the full MST); clamp if new rates changed the count.
    if STEP_KEY not in st.session_state or st.session_state[STEP_KEY] > last_step:
        st.session_state[STEP_KEY] = last_step
    st.session_state.setdefault(PLAYING_KEY, False)

    def start_playing():
        if st.session_state[STEP_KEY] >= last_step:
            st.session_state[STEP_KEY] = 0
        st.session_state[PLAYING_KEY] = True

    def stop_playing():
        st.session_state[PLAYING_KEY] = False

    interval = PLAY_INTERVAL_SECONDS if st.session_state[PLAYING_KEY] else None

    # While playing, the fragment reruns itself every second and moves one step.
    @st.fragment(run_every=interval)
    def player():
        if st.session_state[PLAYING_KEY]:
            if st.session_state[STEP_KEY] < last_step:
                st.session_state[STEP_KEY] += 1
            else:
                st.session_state[PLAYING_KEY] = False
                st.rerun()                  # full rerun turns the timer off

        controls = st.columns([6, 1.2, 1.2], vertical_alignment="bottom")
        controls[0].slider("Kruskal step (0 = start, last = full MST)", 0, last_step,
                           key=STEP_KEY, disabled=st.session_state[PLAYING_KEY])
        controls[1].button("▶ Play", key="kruskal_play", on_click=start_playing,
                           disabled=st.session_state[PLAYING_KEY], width="stretch")
        controls[2].button("⏸ Stop", key="kruskal_stop", on_click=stop_playing,
                           disabled=not st.session_state[PLAYING_KEY], width="stretch")

        step_count = st.session_state[STEP_KEY]
        accepted, current = kruskal_view(steps, step_count)
        graph = network.graph
        if current is None:
            st.caption(f"Step 0 of {last_step}: Kruskal checks the corridors cheapest first "
                       "and rejects any that would form a cycle.")
        else:
            edge = current.edge
            caption = kruskal_caption(step_count, graph.name_of(edge.u), graph.name_of(edge.v),
                                      edge.weight, current.accepted, current.reason)
            st.caption(f"{caption} · running total {peso(current.running_total)}/ton · "
                       f"{len(accepted)} of {len(mst.edges)} contracted corridors")

        with st.container(key="kruskal_map_card"):
            st_folium(map_view.build_kruskal_map(network, accepted, current), key="kruskal_map",
                      height=KRUSKAL_MAP_HEIGHT, use_container_width=True, returned_objects=[])

    player()
