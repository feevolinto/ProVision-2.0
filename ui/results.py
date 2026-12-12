# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/results.py
# Description: Results after Generate plan (D-042, D-043): six metric
#              tiles, the stacked cost bar, the contracted-only callout,
#              the cheaper-supplier tip with "Use it", the route legs
#              table and the CSV downloads. Empty state before that.
# Group members: Feevol Into
# ==============================================================

import pandas as pd
import streamlit as st

from src.cost_model import cost_breakdown, leg_breakdowns
from src.routing import cheapest_supplier, compare_routes_via
from src.serializers import mst_to_json, plan_to_json
from ui import state
from ui.formatters import peso
from ui.logic import (breakdown_segments, comparison_callout_text, contracted_csv_rows, leg_rows,
                      result_tiles, supplier_tip)
from ui.theme import (callout_html, empty_state_html, render_html, render_table, section_label,
                      stacked_bar_html)


# --------------------------------------------------------------
# SECTION: Entry point
# --------------------------------------------------------------
def render_results(plan):
    if plan is None:
        section_label("Results")
        render_html(empty_state_html())
        return
    label_column, clear_column = st.columns([8, 1.4], vertical_alignment="bottom")
    with label_column:
        section_label("Results")
    clear_column.button("✕ Clear route", key="clear_route_results", on_click=state.clear_plan,
                        type="secondary", width="stretch")
    if plan["error"]:
        st.error(plan["error"])
        return

    network = plan["network"]
    graph = network.graph
    comparison = plan["comparison"]
    cheapest = comparison.cheapest
    config = plan["config"]
    tons = plan["tons"]
    stored = plan["stored"]

    title = f"{stored['source']} → "
    if stored["via"]:
        title += f"{stored['via']} → "
    title += f"{stored['target']} · {tons:g} t · {config.truck_name}"
    render_html(f'<div class="pv-heading" style="font-size:1.15rem;margin:2px 0 8px 0;">'
                f'{title}</div>')

    breakdown = cost_breakdown(cheapest.total_distance_km, tons, config)
    _render_tiles(breakdown)

    st.markdown("**Cost breakdown**")
    render_html(stacked_bar_html(breakdown_segments(breakdown)))
    st.write("")

    callout_column, tip_column = st.columns(2)
    with callout_column:
        render_html(callout_html(comparison_callout_text(comparison)))
    with tip_column:
        _render_supplier_tip(plan, breakdown)

    st.markdown("**Route legs**")
    legs = leg_breakdowns(cheapest.edges, tons, config)
    render_table(leg_rows(graph, cheapest, legs))

    _render_downloads(plan)


# --------------------------------------------------------------
# SECTION: Tiles
# --------------------------------------------------------------
def _render_tiles(breakdown):
    tiles = result_tiles(breakdown)
    columns = st.columns(len(tiles))
    for column, (label, value) in zip(columns, tiles):
        column.metric(label, value)


# --------------------------------------------------------------
# SECTION: Cheaper-supplier tip (D-014, D-041)
# --------------------------------------------------------------
def _render_supplier_tip(plan, breakdown):
    network = plan["network"]
    graph = network.graph
    # With a depot, suppliers are ranked to the depot: the depot ->
    # destination half is the same for every supplier (D-041).
    anchor = plan["via"] if plan["via"] is not None else plan["target"]
    ranking = cheapest_supplier(graph, anchor, network.indices_of_type("Supplier"))
    tip = supplier_tip(ranking, plan["source"])
    if tip is None:
        render_html(callout_html(f"<b>{graph.name_of(plan['source'])}</b> is already the "
                                 "cheapest supplier for this delivery."))
        return
    best_index, best_path, current_path = tip
    best_name = graph.name_of(best_index)
    # Order-level saving: the same delivery planned from the other supplier
    # by the core (compare_routes_via + cost_breakdown), never by the UI.
    alternative_route = compare_routes_via(graph, plan["mst"], best_index, plan["via"],
                                           plan["target"]).cheapest
    alternative = cost_breakdown(alternative_route.total_distance_km, plan["tons"],
                                 plan["config"])
    saving = breakdown.total_cost - alternative.total_cost
    text_column, button_column = st.columns([4, 1], vertical_alignment="center")
    with text_column:
        render_html(callout_html(f"<b>Tip:</b> {best_name} is {peso(saving)} cheaper for this "
                                 f"order ({peso(current_path.total_cost - best_path.total_cost)}"
                                 "/ton less)."))
    with button_column:
        st.button("Use it", key="use_supplier", on_click=state.use_supplier, args=(best_name,),
                  width="stretch")


# --------------------------------------------------------------
# SECTION: Downloads (serializers, D-018)
# --------------------------------------------------------------
def _render_downloads(plan):
    network = plan["network"]
    plan_json = plan_to_json(network, plan["comparison"], plan["tons"], plan["via"])
    plan_csv = pd.DataFrame(plan_json["legs"]).to_csv(index=False)
    contracted = contracted_csv_rows(mst_to_json(network.graph, plan["mst"]))
    contracted_csv = pd.DataFrame(contracted).to_csv(index=False)
    columns = st.columns([1, 1, 2])
    columns[0].download_button("⬇ Download plan CSV", plan_csv, file_name="delivery_plan.csv",
                               mime="text/csv", key="download_plan", width="stretch")
    columns[1].download_button("⬇ Download contracted network CSV", contracted_csv,
                               file_name="contracted_network.csv", mime="text/csv",
                               key="download_contracted", width="stretch")
