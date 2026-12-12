# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/cost_model.py
# Description: Fuel-based delivery cost of a road corridor in pesos
#              per ton of cargo (SPEC §5, D-004).
# Group members: Feevol Into
# ==============================================================


# --------------------------------------------------------------
# SECTION: Cost formula
# --------------------------------------------------------------
def cost_per_ton(distance_km, config):
    """Return the ₱/ton cost of moving one ton over distance_km.

    cost_per_ton = distance_km × (diesel ₱/L ÷ km/L + other ₱/km) ÷ payload tons

    diesel ÷ km/L gives fuel pesos per km; adding the other per-km costs gives
    the whole truck's cost per km; dividing by payload spreads it per ton.
    """
    inputs = [
        ("distance_km", distance_km),
        ("diesel_price_php_per_liter", config.diesel_price_php_per_liter),
        ("truck_km_per_liter", config.truck_km_per_liter),
        ("other_cost_php_per_km", config.other_cost_php_per_km),
        ("payload_tons", config.payload_tons),
    ]
    for label, value in inputs:
        if value <= 0:
            raise ValueError(f"{label} must be positive, got {value}")

    fuel_cost_per_km = config.diesel_price_php_per_liter / config.truck_km_per_liter
    truck_cost_per_km = fuel_cost_per_km + config.other_cost_php_per_km
    return round(distance_km * truck_cost_per_km / config.payload_tons, 2)
