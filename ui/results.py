# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/results.py
# Description: Results after Generate plan (D-043, D-050..D-053): seven
#              metric tiles, the 4-part stacked cost bar, the
#              contracted-only callout, the cheaper-supplier tip with
#              "Use it", the route legs table, the Recommend-truck table
#              with "Use this truck", and the CSV downloads. Empty state
#              before that. Every number comes from src/ (planner,
#              cost_model, routing, serializers).
# Group members: Feevol Into
# ==============================================================
"""The results area under the Plan panel (UI layer).

Called by streamlit_app.py with the plan from state.current_plan() (None
before the first Generate plan). It shows the plan as tiles, a stacked
cost bar, the contracted-only comparison, a cheaper-supplier tip, the
Recommend-truck table, the route legs and CSV downloads.

Every number is produced by the core: the TruckOption and CostBreakdown
from src/planner.py (via ui/state.py), per-leg costs from
leg_breakdowns (src/cost_model.py), the supplier ranking from
cheapest_supplier (src/routing.py, Dijkstra) and the download data from
src/serializers.py. This file only lays them out.
"""

import pandas as pd
import streamlit as st

from src.cost_model import leg_breakdowns
from src.routing import cheapest_supplier
from src.serializers import mst_to_json, plan_to_json
from ui import state
from ui.formatters import km, peso, tons
from ui.logic import (breakdown_segments, comparison_callout_text, contracted_csv_rows, leg_rows,
                      recommend_rows, result_tiles, supplier_tip)
from ui.theme import (callout_html, empty_state_html, render_html, render_table, section_label,
                      stacked_bar_html, tag_html)


# --------------------------------------------------------------
# SECTION: Entry point
# --------------------------------------------------------------
# Empty state, error, or the full results in reading order.
def render_results(plan):
    """Draw the results for `plan` (a dict from state.current_plan, or
    None). A plan with an "error" shows only the message."""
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

    stored = plan["stored"]
    option = plan["option"]
    breakdown = option.breakdown
    title = f"{stored['source']} → "
    if stored["via"]:
        title += f"{stored['via']} → "
    title += f"{stored['target']} · {plan['tons']:g} t · {option.truck_type}"
    render_html(f'<div class="pv-heading" style="font-size:1.15rem;margin:2px 0 2px 0;">'
                f'{title}</div>')
    st.caption(f"Route {km(breakdown.route_km)} · {tons(plan['tons'])} in "
               f"{breakdown.trips} trip(s) of up to {breakdown.trip_days} day(s) each · "
               f"priced with the {option.truck_type} rates")
    _render_tiles(breakdown)

    st.markdown("**Cost breakdown**")
    render_html(stacked_bar_html(breakdown_segments(breakdown)))
    st.write("")   # spacing under the bar legend

    callout_column, tip_column = st.columns(2)
    with callout_column:
        render_html(callout_html(comparison_callout_text(option.comparison)))
    with tip_column:
        _render_supplier_tip(plan, breakdown)

    if plan["options"]:
        _render_recommend_table(plan)

    st.markdown("**Route legs**")
    network = plan["network"]
    cheapest = option.comparison.cheapest
    legs = leg_breakdowns(cheapest.edges, network, plan["tons"], option.truck_type,
                          plan["rates"], plan["config"])
    render_table(leg_rows(network.graph, cheapest, legs))

    _render_downloads(plan)


# --------------------------------------------------------------
# SECTION: Tiles
# --------------------------------------------------------------
# One st.metric per value, side by side.
def _render_tiles(breakdown):
    """Draw the seven result tiles (result_tiles) for one CostBreakdown."""
    tiles = result_tiles(breakdown)
    columns = st.columns(len(tiles))
    for column, (label, value) in zip(columns, tiles):
        column.metric(label, value)


# --------------------------------------------------------------
# SECTION: Recommend truck (D-053)
# --------------------------------------------------------------
# A hand-made table (columns of markdown) instead of st.dataframe, because
# the recommended row needs a tag and a "Use this truck" button.
def _render_recommend_table(plan):
    """Draw one row per truck from recommend_truck (cheapest first). The
    first row is tagged Recommended; its button calls state.use_truck."""
    rows = recommend_rows(plan["options"], plan["truck"])
    st.write("")
    st.markdown("**Recommend truck** — the same delivery priced with every truck type")
    with st.container(border=True, key="recommend_table"):
        widths = [3, 1, 1.8, 1.6, 1.6, 2]   # same widths for header and rows
        header = st.columns(widths)
        for column, text in zip(header, ["Truck", "Trips", "Total ₱", "₱ per ton", "Route km",
                                         ""]):
            column.markdown(f'<span class="pv-rec-head">{text}</span>', unsafe_allow_html=True)
        for row in rows:
            cells = st.columns(widths, vertical_alignment="center")
            name = f'<span class="pv-rec-truck">{row["truck"]}</span>'
            if row["recommended"]:
                name = f"<b>{name}</b> {tag_html('Recommended', 'accent')}"
            if row["current"]:
                name += ' <span class="pv-muted">· in use</span>'
            cells[0].markdown(name, unsafe_allow_html=True)
            cells[1].markdown(row["trips"])
            cells[2].markdown(row["total"])
            cells[3].markdown(row["per_ton"])
            cells[4].markdown(row["km"])
            if row["recommended"] and not row["current"]:
                cells[5].button("Use this truck", key="use_truck", on_click=state.use_truck,
                                args=(row["truck"],), type="primary", width="stretch")


# --------------------------------------------------------------
# SECTION: Cheaper-supplier tip (D-014, D-041)
# --------------------------------------------------------------
# Suggest another supplier when Dijkstra finds one that is cheaper per ton.
def _render_supplier_tip(plan, breakdown):
    """Rank suppliers with cheapest_supplier (Dijkstra in the core), and if
    another one is cheaper, show the order-level saving (priced again by
    the core) with a "Use it" button (state.use_supplier)."""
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
    # by the core (src.planner.plan_delivery), never by the UI.
    alternative = state.option_for(plan["config"], plan["tables"], best_index, plan["via"],
                                   plan["target"], plan["tons"], plan["truck"])
    saving = breakdown.total_cost - alternative.breakdown.total_cost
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
# Two CSV files built in memory from the serializers' plain data.
def _render_downloads(plan):
    """Offer the route legs (plan_to_json) and the contracted corridors
    (mst_to_json) as CSV downloads."""
    network = plan["network"]
    comparison = plan["option"].comparison
    plan_json = plan_to_json(network, comparison, plan["tons"], plan["via"])
    plan_csv = pd.DataFrame(plan_json["legs"]).to_csv(index=False)
    contracted = contracted_csv_rows(mst_to_json(network.graph, plan["mst"]))
    contracted_csv = pd.DataFrame(contracted).to_csv(index=False)
    columns = st.columns([1, 1, 2])
    columns[0].download_button("⬇ Download plan CSV", plan_csv, file_name="delivery_plan.csv",
                               mime="text/csv", key="download_plan", width="stretch")
    columns[1].download_button("⬇ Download contracted network CSV", contracted_csv,
                               file_name="contracted_network.csv", mime="text/csv",
                               key="download_contracted", width="stretch")
