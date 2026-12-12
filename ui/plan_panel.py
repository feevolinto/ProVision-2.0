# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/plan_panel.py
# Description: "Plan a delivery" panel (D-040..D-043): ① From supplier,
#              ② Via depot (optional), ③ To branch / project site,
#              ④ Load; the Cost rates row (diesel, truck, Recommend
#              truck); the Rate tables pill tabs Trucks / Crew pay /
#              Tolls & fees / Maintenance (D-050..D-053) with
#              validation, Reset tables and the zip download; Generate.
#              Nothing is recomputed until Generate plan is pressed.
# Group members: Feevol Into
# ==============================================================
"""The "Plan a delivery" panel under the map (UI layer).

Called once per rerun by streamlit_app.py (render_plan_panel). It draws
the four input cards (supplier, optional depot, destination, tons), the
Cost rates row, the four rate-table tabs and the Generate plan button.

Key idea: every widget writes straight into st.session_state (keys from
ui/state.py), and nothing is priced here. Pressing Generate plan calls
state.generate_plan, which stores the inputs; the core (src/planner.py)
then prices the plan through the cache in ui/state.py. Rate-table checks
come from ui/logic.validate_rate_tables; an invalid value disables the
Generate button.
"""

import pandas as pd
import streamlit as st

from ui import state
from ui.formatters import crew_line_text, truck_text
from ui.logic import (CREW_FIELDS, as_bool, DELIVERY_TYPES, ESTIMATE_TAG, FEE_LABEL, RATE_TABS,
                      TRUCK_FIELDS, fee_column, fee_row_indices, maintenance_items,
                      names_of_type, number_or_none, pick_default, problems_for,
                      rate_tables_zip_bytes, via_choices)
from ui.theme import hbar_chart_html, render_html, section_label

# Status text shown for a fee row whose value has been checked by hand.
CHECKED_TAG = "checked"


# --------------------------------------------------------------
# SECTION: Keep selections valid for their option lists
# --------------------------------------------------------------
# Streamlit raises an error if a selectbox's stored value is not one of
# its options, so values are fixed up before each widget is drawn. Also
# two tiny HTML helpers for the card titles and arrows.
def _keep_in(key, choices, preferred=None):
    """Widget values must be in their options before the widget is drawn."""
    if st.session_state.get(key) not in choices:
        st.session_state[key] = pick_default(choices, preferred)


def _on_delivery_change():
    """on_change of the Branch / Project site radio: the destination list
    changes, so pick a destination that is in the new list."""
    network = state.get_base_network()
    _keep_in(state.KEY_TARGET, names_of_type(network, st.session_state[state.KEY_DELIVERY]))


def _card_title(number, text):
    """Draw a small card heading such as "① From"."""
    render_html(f'<div class="pv-heading" style="font-size:1rem;margin-bottom:2px;">'
                f'{number} {text}</div>')


def _arrow():
    """Draw the "›" arrow between two input cards."""
    render_html('<div class="pv-arrow">›</div>')


# --------------------------------------------------------------
# SECTION: Panel
# --------------------------------------------------------------
# The four numbered input cards side by side, followed by the cost rates,
# the rate tables and the Generate row.
def render_plan_panel():
    """Draw the whole Plan a delivery panel. Option lists come from the
    base network (names_of_type / via_choices read the node records); the
    chosen names are resolved with network.find() only when Generate plan
    is pressed (state.generate_plan)."""
    network = state.get_base_network()
    suppliers = names_of_type(network, "Supplier")
    vias = via_choices(network)
    _keep_in(state.KEY_SOURCE, suppliers)
    _keep_in(state.KEY_VIA, vias)
    if st.session_state.get(state.KEY_DELIVERY) not in DELIVERY_TYPES:
        st.session_state[state.KEY_DELIVERY] = DELIVERY_TYPES[0]
    destinations = names_of_type(network, st.session_state[state.KEY_DELIVERY])
    _keep_in(state.KEY_TARGET, destinations)

    section_label("Plan a delivery")
    with st.container(key="plan_cards"):
        # Relative widths: card, arrow, card, arrow, wide "To" card, Load card.
        columns = st.columns([3, 0.35, 3, 0.35, 4, 2])
        with columns[0], st.container(border=True):
            _card_title("①", "From")
            st.selectbox("Supplier", suppliers, key=state.KEY_SOURCE)
        with columns[1]:
            _arrow()
        with columns[2], st.container(border=True):
            _card_title("②", "Via (optional)")
            st.selectbox("Depot", vias, key=state.KEY_VIA)
        with columns[3]:
            _arrow()
        with columns[4], st.container(border=True):
            _card_title("③", "To")
            st.radio("Delivery type", DELIVERY_TYPES, key=state.KEY_DELIVERY, horizontal=True,
                     on_change=_on_delivery_change)
            st.selectbox("Destination", destinations, key=state.KEY_TARGET)
        with columns[5], st.container(border=True):
            _card_title("④", "Load")
            st.number_input("Tons", min_value=0.1, step=1.0, key=state.KEY_TONS)

    render_cost_rates()
    problems = state.validation_problems()
    render_rate_tables(problems)
    render_generate_row(problems)


# --------------------------------------------------------------
# SECTION: Cost rates row (diesel, truck, Recommend truck; D-050, D-053)
# --------------------------------------------------------------
# One row of inputs that apply to the whole plan, plus a short line with
# the chosen truck's payload and fuel economy.
def render_cost_rates():
    """Draw the diesel price, truck type and Recommend truck toggle. The
    payload / km-per-liter line is read from the edited truck table row."""
    names = state.truck_names()
    _keep_in(state.KEY_TRUCK, names, state.get_base_network().config.planning_truck)

    section_label("Cost rates")
    with st.container(border=True):
        row = st.columns([2.2, 2.2, 1.6, 2.6], vertical_alignment="bottom")
        row[0].number_input("Diesel price (₱ per liter)", min_value=state.MIN_RATE, step=0.5,
                            format="%.2f", key=state.KEY_DIESEL)
        row[1].selectbox("Truck type", names, key=state.KEY_TRUCK)
        with row[2]:
            st.toggle("Recommend truck", key=state.KEY_RECOMMEND,
                      help="Also price this delivery with every truck type and suggest the "
                           "cheapest one.")
        truck = state.pending_truck_row(st.session_state[state.KEY_TRUCK])
        payload = number_or_none(truck.get("payload_tons")) if truck else None
        economy = number_or_none(truck.get("km_per_liter")) if truck else None
        text = truck_text(payload, economy) if payload and economy else ""
        row[3].markdown(f'<div class="pv-muted" style="padding-bottom:12px;">{text}</div>',
                        unsafe_allow_html=True)


# --------------------------------------------------------------
# SECTION: Rate tables (four pill tabs, edits in session state, D-050)
# --------------------------------------------------------------
# Each tab shows one rate table in an st.data_editor. Edits are copied into
# session state by state.apply_editor_edits; data/ is never written. Any
# invalid values found by validate_rate_tables are listed under the tab.
def render_rate_tables(problems):
    """Draw the Trucks / Crew pay / Tolls & fees / Maintenance tabs.
    `problems` is the (tab, message) list from state.validation_problems."""
    section_label("Rate tables")
    with st.container(border=True, key="rate_tables"):
        tabs = st.tabs(RATE_TABS)
        with tabs[0]:
            _trucks_tab(problems)
        with tabs[1]:
            _crew_tab(problems)
        with tabs[2]:
            _fees_tab(problems)
        with tabs[3]:
            _maintenance_tab()


def _show_problems(problems, tab):
    """Show an error box for each problem that belongs to `tab`."""
    for message in problems_for(problems, tab):
        st.error(message, icon="⚠️")


def _editor_key(name):
    """Widget key for one table editor. It includes the table version, which
    Reset tables raises, so the editor is created fresh and forgets any
    edits it was still holding."""
    return f"editor_{name}_{st.session_state.get(state.KEY_TABLE_VERSION, 0)}"


def _number_column(label, whole=False):
    """Column settings for a number column: whole numbers (step 1) for
    drivers and helpers, two decimals for everything else."""
    if whole:
        return st.column_config.NumberColumn(label, step=1, format="%d")
    return st.column_config.NumberColumn(label, format="%.2f")


def _trucks_tab(problems):
    """Trucks tab: one editable row per truck type (payload, fuel economy,
    crew size, maintenance). The truck name column is read-only."""
    rows = st.session_state[state.KEY_TRUCK_ROWS]
    fields = [field for field, _label in TRUCK_FIELDS]
    frame = pd.DataFrame(rows, columns=["truck_type"] + fields)
    config = {"truck_type": st.column_config.TextColumn("Truck", disabled=True)}
    for field, label in TRUCK_FIELDS:
        config[field] = _number_column(label, whole=field in ("drivers", "helpers"))
    key = _editor_key("trucks")
    st.data_editor(frame, key=key, num_rows="fixed", hide_index=True, width="stretch",
                   column_config=config, disabled=["truck_type"],
                   on_change=state.apply_editor_edits, args=(state.KEY_TRUCK_ROWS, key))
    st.caption("One row per truck type. Drivers and helpers are whole numbers (helpers may "
               "be 0).")
    _show_problems(problems, "Trucks")


def _crew_tab(problems):
    """Crew pay tab: daily pay per role, average speed and driving hours
    per day, and a line with the chosen truck's crew cost. That line's
    numbers come from the core (state.crew_line_values)."""
    rows = st.session_state[state.KEY_CREW_ROWS]
    fields = [field for field, _label in CREW_FIELDS]
    frame = pd.DataFrame(rows, columns=["role"] + fields)
    config = {"role": st.column_config.TextColumn("Role", disabled=True)}
    for field, label in CREW_FIELDS:
        config[field] = _number_column(label)
    key = _editor_key("crew")
    st.data_editor(frame, key=key, num_rows="fixed", hide_index=True, width="stretch",
                   column_config=config, disabled=["role"],
                   on_change=state.apply_editor_edits, args=(state.KEY_CREW_ROWS, key))
    trip = st.columns(2)
    trip[0].number_input("Average speed (km/h)", min_value=state.MIN_RATE, step=1.0,
                         format="%.1f", key=state.KEY_SPEED)
    trip[1].number_input("Driving hours per day", min_value=state.MIN_RATE, step=0.5,
                         format="%.1f", key=state.KEY_HOURS)
    truck_name = st.session_state[state.KEY_TRUCK]
    values = state.crew_line_values(truck_name)
    if values is not None:
        drivers, helpers, per_day, per_km = values
        render_html(f'<div class="pv-muted">'
                    f'{crew_line_text(truck_name, drivers, helpers, per_day, per_km)}</div>')
    st.caption("Crew is paid per day; trip days = route km ÷ (speed × hours per day), "
               "rounded up.")
    _show_problems(problems, "Crew pay")


def _fees_tab(problems):
    """Tolls & fees tab: one row per corridor with a fee column per truck
    type. A text filter narrows the rows; fee_row_indices gives the table
    row behind each shown row, so edits land on the right corridor."""
    rows = st.session_state[state.KEY_FEE_ROWS]
    names = state.truck_names()
    query = st.text_input("Filter corridors", key=state.KEY_FEE_FILTER,
                          placeholder="Filter by hub name, e.g. Davao")
    indices = fee_row_indices(rows, query)
    if not indices:
        st.info(f'No corridor matches "{query.strip()}".')
        _show_problems(problems, "Tolls & fees")
        return
    shown = []
    for index in indices:
        row = rows[index]
        line = {"from_name": row.get("from_name"), "to_name": row.get("to_name")}
        for name in names:
            line[fee_column(name)] = row.get(fee_column(name))
        line["note"] = row.get("note") or ""
        line["status"] = CHECKED_TAG if as_bool(row.get("verified", False)) else ESTIMATE_TAG
        shown.append(line)
    frame = pd.DataFrame(shown)
    config = {"from_name": st.column_config.TextColumn("From", disabled=True),
              "to_name": st.column_config.TextColumn("To", disabled=True),
              "note": st.column_config.TextColumn("Note"),
              "status": st.column_config.TextColumn("Status", disabled=True, width="small")}
    for name in names:
        config[fee_column(name)] = _number_column(f"{name} (₱ per trip)")
    filter_text = " ".join(str(query or "").lower().split())
    # The filter is part of the key: a different filter shows different rows,
    # so it must be a different editor (edits are tracked by row number).
    key = f"{_editor_key('fees')}_{filter_text}"
    st.markdown(f"**{FEE_LABEL}** per truck type and corridor")
    st.data_editor(frame, key=key, num_rows="fixed", hide_index=True, width="stretch",
                   column_config=config, disabled=["from_name", "to_name", "status"],
                   on_change=state.apply_editor_edits,
                   args=(state.KEY_FEE_ROWS, key, indices))
    st.caption(f'"{ESTIMATE_TAG}" = a placeholder fee not yet checked. A fee may be 0.')
    _show_problems(problems, "Tolls & fees")


def _maintenance_tab():
    """Maintenance tab: a read-only bar chart of ₱ per km for each truck
    type, taken from the Trucks table."""
    rows = st.session_state[state.KEY_TRUCK_ROWS]
    st.markdown("**Maintenance (₱ per km)** per truck type")
    render_html(hbar_chart_html(maintenance_items(rows), " / km"))
    st.caption("Read-only summary. Edit it in the Trucks tab (column "
               "\"Maintenance (₱ per km)\").")


# --------------------------------------------------------------
# SECTION: Reset, download and Generate (validation disables Generate)
# --------------------------------------------------------------
# The last row of the panel. Generate plan is disabled while any rate
# value is invalid; the first three problems are summarised above it.
def render_generate_row(problems):
    """Draw the problem summary, Reset tables, the rate-table zip download
    (serialised by the core with rate_tables_to_json), Clear route and
    Generate plan. Buttons use on_click callbacks from ui/state.py."""
    if problems:
        st.error(f"Fix {len(problems)} value(s) in the rate tables to enable Generate plan: "
                 + " · ".join(f"{tab}: {message}" for tab, message in problems[:3])
                 + (" …" if len(problems) > 3 else ""), icon="⚠️")
    message = st.session_state.get(state.KEY_GENERATE_ERROR)
    if message:
        st.error(message)
    rates_json = None if problems else state.pending_rates_json()
    zip_bytes = rate_tables_zip_bytes(rates_json) if rates_json is not None else b""

    buttons = st.columns([3.2, 1.5, 2.3, 1.5, 2.2], vertical_alignment="bottom")
    buttons[0].caption("Rates are estimates from data/; edits stay in this session and apply "
                       "when you press Generate plan.")
    buttons[1].button("Reset tables", key="reset_tables", on_click=state.reset_tables,
                      width="stretch")
    buttons[2].download_button("⬇ Download rate tables (CSV, zip of 3 files)", zip_bytes,
                               file_name="provision_rate_tables.zip", mime="application/zip",
                               key="download_rate_tables", disabled=rates_json is None,
                               width="stretch")
    if state.has_plan():                     # SP12: only when there is a route to clear
        buttons[3].button("Clear route", key="clear_route", on_click=state.clear_plan,
                          type="secondary", width="stretch")
    buttons[4].button("Generate plan", key="generate_plan", type="primary",
                      on_click=state.generate_plan, disabled=bool(problems), width="stretch")
