# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        app_pages/route_planner.py
# Description: Route Planner page. Tab 1: cheapest delivery route
#              (Dijkstra) vs contracted-only route. Tab 2: cheapest
#              supplier for a destination. Inputs may be pre-filled
#              from the Network Map (D-033).
# Group members: Feevol Into
# ==============================================================

import pandas as pd
import streamlit as st

from src.routing import cheapest_supplier, compare_routes, order_total
from ui import map_view, state
from ui.components import show_map
from ui.formatters import comparison_text, km, peso, tons
from ui.logic import (delivery_label_for, delivery_labels, destination_type_for,
                      names_of_type, names_of_types, path_leg_rows, same_route,
                      supplier_ranking_rows)

network = state.get_network()
graph = network.graph
mst = state.get_mst()

SUPPLIER_KEY = "rp_supplier"
DELIVERY_KEY = "rp_delivery"
DESTINATION_KEY = "rp_destination"
TONS_KEY = "rp_tons"
RESULT_KEY = "rp_result"            # (supplier name, destination name, tons) of the last search

MONEY = st.column_config.NumberColumn(format="₱%.2f")

supplier_choices = names_of_type(network, "Supplier")

# --------------------------------------------------------------
# SECTION: Prefill from the Network Map (D-033)
# --------------------------------------------------------------
# Widget values can be set only before the widgets are drawn.
prefill = state.pop_route_prefill()
if prefill is not None:
    source_name, destination_name = prefill
    source_info = network.find(source_name) if source_name else None
    destination_info = network.find(destination_name) if destination_name else None
    if source_info is not None and source_info.record.node_type == "Supplier":
        st.session_state[SUPPLIER_KEY] = source_info.record.name
    if destination_info is not None:
        label = delivery_label_for(destination_info.record.node_type)
        if label is not None:
            st.session_state[DELIVERY_KEY] = label
            st.session_state[DESTINATION_KEY] = destination_info.record.name
    st.session_state["rp_run_prefill"] = True


def keep_destination_valid():
    """When the delivery type changes, the old destination may not be in the list."""
    allowed = names_of_type(network, destination_type_for(st.session_state[DELIVERY_KEY]))
    if st.session_state.get(DESTINATION_KEY) not in allowed:
        st.session_state[DESTINATION_KEY] = allowed[0] if allowed else None


st.subheader("Route Planner")
route_tab, supplier_tab = st.tabs(["Cheapest route", "Cheapest supplier"])

# --------------------------------------------------------------
# SECTION: Tab 1 — cheapest route + comparison
# --------------------------------------------------------------
with route_tab:
    input_column, result_column = st.columns([1, 3])
    with input_column:
        st.selectbox("Supplier", supplier_choices, key=SUPPLIER_KEY)
        st.radio("Delivery type", delivery_labels(), key=DELIVERY_KEY, horizontal=True,
                 on_change=keep_destination_valid)
        destination_choices = names_of_type(
            network, destination_type_for(st.session_state[DELIVERY_KEY]))
        if st.session_state.get(DESTINATION_KEY) not in destination_choices:
            st.session_state.pop(DESTINATION_KEY, None)
        st.selectbox("Destination", destination_choices, key=DESTINATION_KEY)
        st.number_input("Order quantity (tons)", min_value=0.1, value=1.0, step=1.0,
                        key=TONS_KEY)
        clicked = st.button("Find cheapest route", type="primary", key="rp_find",
                            width="stretch")
        if clicked or st.session_state.pop("rp_run_prefill", False):
            st.session_state[RESULT_KEY] = (st.session_state[SUPPLIER_KEY],
                                            st.session_state[DESTINATION_KEY],
                                            float(st.session_state[TONS_KEY]))

    with result_column:
        last_search = st.session_state.get(RESULT_KEY)
        if last_search is None:
            st.info("Choose a supplier and destination, then press **Find cheapest route**.")
        else:
            supplier_name, destination_name, order_tons = last_search
            # Names are resolved through the hash table every time.
            source_info = network.find(supplier_name)
            target_info = network.find(destination_name)
            if source_info is None or target_info is None:
                st.error("Unknown supplier or destination.")
            else:
                comparison = compare_routes(graph, mst, source_info.index, target_info.index)
                cheapest = comparison.cheapest
                contracted = comparison.contracted_only
                total = order_total(cheapest, order_tons)

                st.markdown(f"**{source_info.record.name} → {target_info.record.name}**")
                metrics = st.columns(3)
                metrics[0].metric("Cost per ton", f"{peso(cheapest.total_cost)}/ton", border=True)
                metrics[1].metric("Distance", km(cheapest.total_distance_km), border=True)
                metrics[2].metric(f"Order total ({tons(order_tons)})", peso(total), border=True)

                callout = comparison_text(contracted.total_cost, comparison.extra_cost,
                                          comparison.extra_percent)
                if same_route(cheapest, contracted):
                    st.success(callout + " — same route: every leg is already contracted.")
                else:
                    st.warning(callout + " — dashed blue line on the map.")

                fmap = map_view.build_base_map(network, state.get_tiles())
                map_view.add_corridors(fmap, network, graph.edge_list(), "dimmed")
                if not same_route(cheapest, contracted):
                    map_view.add_route(fmap, network, contracted, "contracted")
                map_view.add_route(fmap, network, cheapest, "route")
                map_view.add_nodes(fmap, network)
                map_view.add_legend(fmap)
                show_map(fmap, key="route_map", height=460)

                st.markdown("**Cheapest route, leg by leg**")
                st.dataframe(pd.DataFrame(path_leg_rows(graph, cheapest)), hide_index=True,
                             width="stretch",
                             column_config={"₱/ton": MONEY, "Running ₱/ton": MONEY})
                if not same_route(cheapest, contracted):
                    with st.expander("Contracted-only route, leg by leg"):
                        st.dataframe(pd.DataFrame(path_leg_rows(graph, contracted)),
                                     hide_index=True, width="stretch",
                                     column_config={"₱/ton": MONEY, "Running ₱/ton": MONEY})

# --------------------------------------------------------------
# SECTION: Tab 2 — cheapest supplier (D-014)
# --------------------------------------------------------------
with supplier_tab:
    input_column, result_column = st.columns([1, 3])
    with input_column:
        destination_options = names_of_types(network, ["Branch", "Project site", "Depot"])
        chosen_destination = st.selectbox("Destination", destination_options, key="cs_destination")
        supplier_tons = st.number_input("Order quantity (tons)", min_value=0.1, value=1.0,
                                        step=1.0, key="cs_tons")
        st.caption("One Dijkstra run from the destination ranks every supplier.")

    with result_column:
        destination_info = network.find(chosen_destination)
        if destination_info is None:
            st.error("Unknown destination.")
        else:
            ranking = cheapest_supplier(graph, destination_info.index,
                                        network.indices_of_type("Supplier"))
            if not ranking:
                st.error("No supplier can reach this destination.")
            else:
                best_index, best_path = ranking[0]
                st.success(f"Cheapest supplier for **{destination_info.record.name}**: "
                           f"**{graph.name_of(best_index)}** at {peso(best_path.total_cost)}/ton "
                           f"({km(best_path.total_distance_km)}).")
                st.dataframe(pd.DataFrame(supplier_ranking_rows(graph, ranking, supplier_tons,
                                                                order_total)),
                             hide_index=True, width="stretch",
                             column_config={"₱/ton": MONEY, "Order total ₱": MONEY})
                fmap = map_view.build_base_map(network, state.get_tiles())
                map_view.add_corridors(fmap, network, graph.edge_list(), "dimmed")
                map_view.add_route(fmap, network, best_path, "route")
                map_view.add_nodes(fmap, network, selected=destination_info.record.name)
                map_view.add_legend(fmap)
                show_map(fmap, key="supplier_map", height=420)
