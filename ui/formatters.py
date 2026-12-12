# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/formatters.py
# Description: Pure text formatting for money, distance, percent and
#              tons, plus the corridor tooltip and Kruskal caption.
#              No Streamlit import (also used by main.py --selftest).
# Group members: Feevol Into
# ==============================================================


# --------------------------------------------------------------
# SECTION: Numbers
# --------------------------------------------------------------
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
