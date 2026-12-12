# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/cost_model.py
# Description: Fuel-based delivery cost of a road corridor in pesos
#              per ton of cargo (SPEC §5, D-004), and the trip-based
#              order cost breakdown shown to the dispatcher (D-042).
# Group members: Feevol Into
# ==============================================================

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # type hints only; cost_model never needs Graph at runtime
    from src.graph import Edge  # noqa: F401


# --------------------------------------------------------------
# SECTION: Input checks
# --------------------------------------------------------------
def _config_values(config):
    """(label, value) for every config number that must be positive.
    Each of the three non-fuel rates is checked on its own (D-042),
    so a typo of 0 in one of them is caught even if the sum is positive."""
    return [
        ("diesel_price_php_per_liter", config.diesel_price_php_per_liter),
        ("truck_km_per_liter", config.truck_km_per_liter),
        ("driver_php_per_km", config.driver_php_per_km),
        ("tolls_fees_php_per_km", config.tolls_fees_php_per_km),
        ("maintenance_php_per_km", config.maintenance_php_per_km),
        ("payload_tons", config.payload_tons),
    ]


def _check_positive(pairs):
    for label, value in pairs:
        if value <= 0:
            raise ValueError(f"{label} must be positive, got {value}")


# --------------------------------------------------------------
# SECTION: Cost formula (graph weight, ₱/ton)
# --------------------------------------------------------------
def cost_per_ton(distance_km, config):
    """Return the ₱/ton cost of moving one ton over distance_km.

    cost_per_ton = distance_km × (diesel ₱/L ÷ km/L + other ₱/km) ÷ payload tons

    diesel ÷ km/L gives fuel pesos per km; adding the other per-km costs gives
    the whole truck's cost per km; dividing by payload spreads it per ton.
    other ₱/km is the sum of the three split rates (D-042), so with the
    default rates the weights are exactly the same as before.
    """
    _check_positive([("distance_km", distance_km)] + _config_values(config))

    fuel_cost_per_km = config.diesel_price_php_per_liter / config.truck_km_per_liter
    truck_cost_per_km = fuel_cost_per_km + config.other_cost_php_per_km
    return round(distance_km * truck_cost_per_km / config.payload_tons, 2)


# --------------------------------------------------------------
# SECTION: Order cost breakdown (D-042)
# --------------------------------------------------------------
class CostBreakdown:
    """Peso breakdown of one delivery (a whole route or one leg).
    Values are NOT rounded; round only when displaying."""

    def __init__(self, distance_km, tons, trips, fuel_liters, fuel_cost,
                 driver_cost, tolls_fees_cost, maintenance_cost):
        self.distance_km = distance_km
        self.tons = tons
        self.trips = trips
        self.fuel_liters = fuel_liters
        self.fuel_cost = fuel_cost
        self.driver_cost = driver_cost
        self.tolls_fees_cost = tolls_fees_cost
        self.maintenance_cost = maintenance_cost
        self.other_cost = driver_cost + tolls_fees_cost + maintenance_cost
        self.total_cost = fuel_cost + self.other_cost
        self.cost_per_ton = self.total_cost / tons

    def __repr__(self):
        return (f"CostBreakdown({self.distance_km} km, {self.tons} t, "
                f"{self.trips} trips, total {self.total_cost:.2f})")


# Tolerance for the trip count: 0.3 / 0.1 is 2.9999999999999996 in floating
# point, so a load that exactly fills N trucks must not round up to N + 1.
TRIP_EPSILON = 1e-9


def trips_needed(tons, payload_tons):
    """Number of truck trips to carry `tons`: ceil(tons ÷ payload)."""
    return math.ceil(tons / payload_tons - TRIP_EPSILON)


def cost_breakdown(distance_km, tons, config):
    """Trip-based cost of moving `tons` over `distance_km` (D-042).

    trips       = ceil(tons ÷ payload)
    fuel liters = trips × km ÷ km/L          fuel cost = liters × diesel ₱/L
    each other  = trips × km × its ₱/km rate (driver, tolls/fees, maintenance)
    cost/ton    = total ÷ tons

    Unlike cost_per_ton (which assumes a full truck), this charges every
    truck that has to drive, so a part-full last truck costs a whole trip.
    distance_km = 0 (an empty route) is allowed and gives zero pesos.
    """
    if distance_km < 0:
        raise ValueError(f"distance_km must not be negative, got {distance_km}")
    _check_positive([("tons", tons)] + _config_values(config))

    trips = trips_needed(tons, config.payload_tons)
    truck_km = trips * distance_km          # total km driven by all trucks
    fuel_liters = truck_km / config.truck_km_per_liter
    return CostBreakdown(
        distance_km=distance_km,
        tons=tons,
        trips=trips,
        fuel_liters=fuel_liters,
        fuel_cost=fuel_liters * config.diesel_price_php_per_liter,
        driver_cost=truck_km * config.driver_php_per_km,
        tolls_fees_cost=truck_km * config.tolls_fees_php_per_km,
        maintenance_cost=truck_km * config.maintenance_php_per_km,
    )


def leg_breakdowns(path_edges, tons, config):
    """One CostBreakdown per corridor of a route, in travel order.
    Every leg uses the same trucks (same trips), and every cost is linear
    in km, so the legs add up to cost_breakdown(total km)."""
    return [cost_breakdown(edge.distance_km, tons, config) for edge in path_edges]
