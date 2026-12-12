# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        app_pages/overview.py
# Description: Overview page: 8 KPI cards from compute_kpis (D-032),
#              a small map of the contracted network, and a short
#              explanation of what the app does.
# Group members: Feevol Into
# ==============================================================

import streamlit as st

from ui import map_view, state
from ui.components import show_map
from ui.logic import edges_not_in, kpi_cards

# --------------------------------------------------------------
# SECTION: Data
# --------------------------------------------------------------
network = state.get_network()
mst = state.get_mst()
kpis = state.get_kpis()

st.subheader("Overview")

# --------------------------------------------------------------
# SECTION: KPI cards (two rows of four)
# --------------------------------------------------------------
if kpis is None:
    st.warning("KPIs are not available yet (src/metrics.py is missing).")
else:
    cards = kpi_cards(kpis, network.config.diesel_price_php_per_liter)
    for row_start in (0, 4):
        columns = st.columns(4)
        for column, (label, value, help_text) in zip(columns, cards[row_start:row_start + 4]):
            column.metric(label, value, help=help_text, border=True)

# --------------------------------------------------------------
# SECTION: Contracted network map + explanation
# --------------------------------------------------------------
map_column, text_column = st.columns([3, 2])
with map_column:
    fmap = map_view.build_base_map(network, state.get_tiles())
    map_view.add_corridors(fmap, network, edges_not_in(network.graph.edge_list(), mst.edges),
                           "dimmed")
    map_view.add_corridors(fmap, network, mst.edges, "mst")
    map_view.add_nodes(fmap, network)
    map_view.add_legend(fmap)
    show_map(fmap, key="overview_map", height=430)

with text_column:
    st.markdown(
        "#### What this app does\n"
        "ProVision 2.0 models how construction materials move between hardware "
        "**suppliers**, **branches**, **depots** and **project sites** across mainland "
        "Mindanao. Every road corridor costs a fuel-based **₱ per ton**.\n\n"
        "- **Contracted Network** — Kruskal's minimum spanning tree picks the cheapest set "
        "of corridors that still connects every node (steel blue on the map).\n"
        "- **Route Planner** — Dijkstra finds the cheapest delivery route and compares it "
        "with a route that uses contracted corridors only.\n"
        "- **Node Lookup** — a hand-built hash table with chaining finds any facility or city.\n"
        "- **Settings** — change the diesel price and every cost, tree and route updates.\n\n"
        "All algorithms and data structures are our own code; the map only draws their results."
    )
