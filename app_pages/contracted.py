# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        app_pages/contracted.py
# Description: Contracted Network page: Kruskal MST on the map, table
#              of contracted corridors, totals, and the Kruskal slider
#              with Play (D-036) that replays mst.steps.
# Group members: Feevol Into
# ==============================================================

import pandas as pd
import streamlit as st

from ui import map_view, state
from ui.components import show_map
from ui.formatters import km, kruskal_caption, peso
from ui.logic import edges_not_in, kruskal_view, mst_rows

network = state.get_network()
graph = network.graph
mst = state.get_mst()
steps = mst.steps
last_step = len(steps)

STEP_KEY = "kruskal_step"
PLAYING_KEY = "kruskal_playing"
PLAY_INTERVAL_SECONDS = 1.0

st.subheader("Contracted Network (Kruskal minimum spanning tree)")

# --------------------------------------------------------------
# SECTION: Slider state
# --------------------------------------------------------------
# Start at the end (= the full MST). Clamp if a new config changed the count.
if STEP_KEY not in st.session_state or st.session_state[STEP_KEY] > last_step:
    st.session_state[STEP_KEY] = last_step
st.session_state.setdefault(PLAYING_KEY, False)


def start_playing():
    if st.session_state[STEP_KEY] >= last_step:
        st.session_state[STEP_KEY] = 0
    st.session_state[PLAYING_KEY] = True


def stop_playing():
    st.session_state[PLAYING_KEY] = False


# --------------------------------------------------------------
# SECTION: Kruskal player (map redraws per step)
# --------------------------------------------------------------
# While playing, the fragment reruns itself every second and moves one step.
play_interval = PLAY_INTERVAL_SECONDS if st.session_state[PLAYING_KEY] else None


@st.fragment(run_every=play_interval)
def kruskal_player():
    if st.session_state[PLAYING_KEY]:
        if st.session_state[STEP_KEY] < last_step:
            st.session_state[STEP_KEY] += 1
        else:
            st.session_state[PLAYING_KEY] = False
            st.rerun()                      # full rerun turns the timer off

    controls = st.columns([6, 1, 1])
    controls[0].slider("Kruskal step (0 = start, last = full MST)", 0, last_step, key=STEP_KEY,
                       disabled=st.session_state[PLAYING_KEY])
    controls[1].button("▶ Play", key="kruskal_play", on_click=start_playing,
                       disabled=st.session_state[PLAYING_KEY], width="stretch")
    controls[2].button("⏸ Stop", key="kruskal_stop", on_click=stop_playing,
                       disabled=not st.session_state[PLAYING_KEY], width="stretch")

    step_count = st.session_state[STEP_KEY]
    accepted, current = kruskal_view(steps, step_count)

    if current is None:
        st.info(f"Step 0 of {last_step}: Kruskal will check the {last_step} corridors "
                "cheapest first and reject any that would form a cycle.")
    else:
        edge = current.edge
        caption = kruskal_caption(step_count, graph.name_of(edge.u), graph.name_of(edge.v),
                                  edge.weight, current.accepted, current.reason)
        message = f"{caption} · running total {peso(current.running_total)}/ton"
        if current.accepted:
            st.success(message)
        else:
            st.error(message)

    fmap = map_view.build_base_map(network, state.get_tiles())
    map_view.add_corridors(fmap, network, edges_not_in(graph.edge_list(), accepted), "dimmed")
    map_view.add_corridors(fmap, network, accepted, "mst")
    if current is not None:
        style = "kruskal_current_ok" if current.accepted else "kruskal_current_rejected"
        map_view.add_corridors(fmap, network, [current.edge], style)
    map_view.add_nodes(fmap, network)
    map_view.add_legend(fmap)
    show_map(fmap, key="contracted_map", height=520)
    st.caption(f"{len(accepted)} of {len(mst.edges)} contracted corridors chosen after "
               f"{step_count} of {last_step} steps. Orange = current corridor added, "
               "red dashed = current corridor rejected.")


# --------------------------------------------------------------
# SECTION: Layout
# --------------------------------------------------------------
player_column, table_column = st.columns([3, 2])
with player_column:
    kruskal_player()

with table_column:
    totals = st.columns(2)
    totals[0].metric("Total network cost", f"{peso(mst.total_cost)}/ton", border=True)
    totals[1].metric("Total length", km(mst.total_distance_km), border=True)
    st.markdown(f"**Contracted corridors** ({len(mst.edges)} of {graph.edge_count()}), "
                "cheapest first")
    st.dataframe(pd.DataFrame(mst_rows(graph, mst)), hide_index=True,
                 width="stretch",
                 column_config={"₱/ton": st.column_config.NumberColumn(format="₱%.2f")})
    st.caption("A spanning tree of n nodes has n − 1 corridors. Contracting these keeps "
               "every node connected at the lowest total ₱/ton.")
