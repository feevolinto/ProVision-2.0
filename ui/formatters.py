# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/formatters.py
# Description: Pure text formatting for money, distance, percent and
#              tons, plus the corridor tooltip, Kruskal caption, truck
#              text, search messages and the rate-table texts (D-050).
#              Standard library only (also used by main.py --selftest).
# Group members: Feevol Into
# ==============================================================
"""Text formatting for everything the dashboard prints (UI layer).

Used by every ui/ module and by main.py --selftest. Each function takes a
number or a few names and returns a string, e.g. peso(1234.5) ->
"₱1,234.50". No Streamlit and no imports, so the same text appears in the
browser, the console self-test and the unit tests
(tests/test_ui_logic.py). The values themselves always come from the core.
"""


# --------------------------------------------------------------
# SECTION: Numbers
# --------------------------------------------------------------
# Money, distance, percent and weight with thousands separators.
def peso(value):
    """1234.5 -> '₱1,234.50'."""
    return f"₱{value:,.2f}"


def km(value):
    """1805 -> '1,805.0 km'."""
    return f"{value:,.1f} km"


def percent(value):
    """29.456 -> '29.5%'."""
    return f"{value:,.1f}%"


def tons(value):
    """10.0 -> '10 tons', 1 -> '1 ton', 2.5 -> '2.5 tons'."""
    number = f"{value:,.2f}".rstrip("0").rstrip(".")
    unit = "ton" if number == "1" else "tons"
    return f"{number} {unit}"


# --------------------------------------------------------------
# SECTION: Map and step text
# --------------------------------------------------------------
# Tooltips and captions for corridors, Kruskal steps and route comparison.
def corridor_tooltip(name_a, name_b, distance_km, cost_per_ton):
    """'<A> – <B> · <km> km · ₱<cost>/ton' (SPEC §8)."""
    return f"{name_a} – {name_b} · {km(distance_km)} · {peso(cost_per_ton)}/ton"


def kruskal_caption(step_number, name_a, name_b, weight, accepted, reason):
    """'Step k: A – B ₱x — added' or '... — rejected (would form a cycle)'."""
    verdict = "added" if accepted else f"rejected ({reason})"
    return f"Step {step_number}: {name_a} – {name_b} {peso(weight)} — {verdict}"


def comparison_text(contracted_cost, extra_cost, extra_percent):
    """'Contracted corridors only: ₱X/ton (+₱Y, +Z%)' (SPEC §6.3)."""
    return (f"Contracted corridors only: {peso(contracted_cost)}/ton "
            f"(+{peso(extra_cost)}, +{percent(extra_percent)})")


# --------------------------------------------------------------
# SECTION: Plan panel and search text (D-040, D-042, D-044)
# --------------------------------------------------------------
# Short texts next to the Plan panel inputs and the hub-search messages.
def number_text(value):
    """15.0 -> '15', 3.5 -> '3.5' (no trailing zeros)."""
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def truck_text(payload_tons, km_per_liter):
    """'15 t · 3.5 km/L' (muted text next to the truck picker)."""
    return f"{number_text(payload_tons)} t · {number_text(km_per_liter)} km/L"


def plural(count, word):
    """(1, 'driver') -> '1 driver', (2, 'helper') -> '2 helpers'."""
    number = number_text(count)
    return f"{number} {word}" if number == "1" else f"{number} {word}s"


def trips_days_text(trips, trip_days):
    """'2 × 1 day' (Trips × days tile, D-051): trips, then days per trip."""
    return f"{number_text(trips)} × {plural(trip_days, 'day')}"


def crew_line_text(truck_name, drivers, helpers, daily_cost, cost_per_km):
    """'10-wheeler crew: 1 driver + 2 helpers = ₱2,900.00/day ≈ ₱7.25/km'
    (Crew pay tab; the amounts come from the core)."""
    return (f"{truck_name} crew: {plural(drivers, 'driver')} + {plural(helpers, 'helper')} = "
            f"{peso(daily_cost)}/day ≈ {peso(cost_per_km)}/km")


def planning_caption(truck_name):
    """'Planned for: 10-wheeler (fleet planning truck)' (D-052)."""
    return f"Planned for: {truck_name} (fleet planning truck)"


def search_hit_text(name, bucket_index, chain_position):
    """'Davao Main Supply: found in bucket 7, position 0' (hash table
    location from network.lookup.locate)."""
    return f"{name}: found in bucket {bucket_index}, position {chain_position}"


def search_miss_text(query):
    """'No hub named "xyz"' when network.find() finds nothing."""
    return f"No hub named \"{query.strip()}\""


# --------------------------------------------------------------
# SECTION: Table columns (same text as the metric tiles)
# --------------------------------------------------------------
# Tables keep raw numbers (so sorting stays numeric) and get these
# formatters for display, chosen by column name.
KM_COLUMNS = ("km", "distance_km", "Route km")
PLAIN_NUMBER_COLUMNS = ("stock_capacity_tons",)


def column_formatter(column):
    """Formatter for one table column, or None to show it as is:
    '... ₱' / '₱/ton' / weight_php_per_ton -> peso, km columns -> km,
    capacity -> number_text."""
    if "₱" in column or column.startswith("weight_php"):
        return peso
    if column in KM_COLUMNS:
        return km
    if column in PLAIN_NUMBER_COLUMNS:
        return number_text
    return None


def column_formatters(columns):
    """{column: formatter} for the columns that need one (for Styler.format)."""
    formats = {}
    for column in columns:
        formatter = column_formatter(column)
        if formatter is not None:
            formats[column] = formatter
    return formats
