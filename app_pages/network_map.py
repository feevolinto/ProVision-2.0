# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        app_pages/network_map.py
# Description: Network Map page: full map with a node-type filter.
#              Clicking a marker resolves its name through the hash
#              table (network.find) and opens its details (D-033).
# Group members: Feevol Into
# ==============================================================

import streamlit as st

from ui import map_view, state
from ui.components import node_details, show_map
from ui.logic import split_edges_by_visibility
from ui.theme import NODE_TYPES

network = state.get_network()

st.subheader("Network Map")

# --------------------------------------------------------------
# SECTION: Filter
# --------------------------------------------------------------
visible_types = st.multiselect("Show node types", NODE_TYPES, default=NODE_TYPES,
                               key="map_filter_types")

# --------------------------------------------------------------
# SECTION: Map + click handling
# --------------------------------------------------------------
map_column, details_column = st.columns([3, 1])

with map_column:
    shown, hidden = split_edges_by_visibility(network, network.graph.edge_list(), visible_types)
    fmap = map_view.build_base_map(network, state.get_tiles())
    map_view.add_corridors(fmap, network, hidden, "dimmed")
    map_view.add_corridors(fmap, network, shown, "all")
    map_view.add_nodes(fmap, network, selected=state.get_selected_node(),
                       visible_types=visible_types)
    map_view.add_legend(fmap)
    map_key = f"network_map_{st.session_state.get('map_generation', 0)}"
    clicked_tooltip = show_map(fmap, key=map_key, height=600, clickable=True)
    st.caption(f"{network.graph.node_count()} nodes · {network.graph.edge_count()} corridors. "
               "Click a marker to see its details.")

# The clicked tooltip is the exact facility name; resolve it with the hash
# table. Corridor tooltips do not match any key, so they are ignored.
# The map keeps returning its last click, so each click is handled once.
if clicked_tooltip and clicked_tooltip != st.session_state.get("map_handled_click"):
    st.session_state["map_handled_click"] = clicked_tooltip
    clicked_info = network.find(clicked_tooltip)
    if clicked_info is not None:
        state.set_selected_node(clicked_info.record.name)
        st.rerun()

# --------------------------------------------------------------
# SECTION: Details panel
# --------------------------------------------------------------
with details_column:
    selected_name = state.get_selected_node()
    selected_info = network.find(selected_name) if selected_name else None
    if selected_info is None:
        st.info("Click a node on the map to see its details.")
    else:
        node_details(selected_info, key_prefix="map_details")
        if st.button("Clear selection", key="map_clear"):
            state.set_selected_node(None)
            # A new map key resets the component, so its old click is forgotten.
            st.session_state["map_generation"] = st.session_state.get("map_generation", 0) + 1
            st.session_state.pop("map_handled_click", None)
            st.rerun()
