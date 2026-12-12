# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/cost_model.py
# Description: Delivery cost from the rate tables (D-050..D-052):
#              the per-truck corridor weight in pesos per ton used by
#              Kruskal and Dijkstra, and the trip-based cost breakdown
#              of an order (fuel, crew, maintenance, tolls & fees).
# Group members: Feevol Into
# ==============================================================
"""Delivery cost formulas: corridor weights and order cost breakdowns.

Layer: core (`src/`), standard library only.
Called by: `src/network.py` (edge weights via edge_cost_per_ton),
`src/planner.py` and `src/serializers.py` (order cost via trip_breakdown /
leg_breakdowns), and the UI (crew ₱/km and per-leg tables).

Key idea: two related costs.
1. The graph weight of a corridor is ₱ per ton for ONE full truck load:
   [km x (diesel / km-per-litre + maintenance/km + crew/km) + fee] / payload.
   Worked example, Davao Main Supply -> Tagum Branch, 55 km, 10-wheeler
   (diesel 60, 3.5 km/L, maintenance 9, crew 8.25 ₱/km, fee 150, 15 t):
   per km = 60/3.5 + 9 + 8.25 = 34.39; (55 x 34.39 + 150) / 15 = ₱136.11/ton.
2. The breakdown of a real order counts whole trucks and whole crew days:
   trips = ceil(tons / payload), days = ceil(km / km-per-day).
The rate numbers themselves (trucks, crew, fees) come from src/rates.py.
"""

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # type hints only; no runtime import of graph/network/rates
    from src.graph import Edge  # noqa: F401
    from src.network import Network  # noqa: F401
    from src.rates import RateTables  # noqa: F401

# --------------------------------------------------------------
# SECTION: Constants
# --------------------------------------------------------------
# Crew role names as written in crew_rates.csv, and the rounding tolerance.
DRIVER_ROLE = "Driver"
HELPER_ROLE = "Helper"

# Tolerance for ceil(): 0.3 / 0.1 is 2.9999999999999996 in floating point,
# so a load that exactly fills N trucks (or a route of exactly N days) must
# not round up to N + 1.
CEIL_EPSILON = 1e-9


# --------------------------------------------------------------
# SECTION: Input checks
# --------------------------------------------------------------
# Guard the formulas against zero or negative inputs (a zero would divide
# by zero; a negative would give a meaningless cost), plus the day/trip
# rounding helpers they share.
def _check_positive(pairs):
    """Raise ValueError naming the first value that is not > 0.

    Args:
        pairs: list of (label, value) tuples, e.g. [("payload_tons", 15)].
    """
    for label, value in pairs:
        if value <= 0:
            raise ValueError(f"{label} must be positive, got {value}")


def _check_truck_and_config(truck, config):
    """Every rate the weight formula divides by or multiplies with must be
    > 0. Fees are checked by the rate tables (they may be 0, D-050).

    Args:
        truck: TruckRate; config: CostConfig.
    Raises:
        ValueError for the first non-positive value.
    """
    _check_positive([
        ("diesel_price_php_per_liter", config.diesel_price_php_per_liter),
        ("average_speed_kph", config.average_speed_kph),
        ("driving_hours_per_day", config.driving_hours_per_day),
        ("payload_tons", truck.payload_tons),
        ("km_per_liter", truck.km_per_liter),
        ("maintenance_php_per_km", truck.maintenance_php_per_km),
    ])


def _careful_ceil(value):
    """Round up to a whole number, ignoring float noise below CEIL_EPSILON.

    Example: _careful_ceil(30 / 15) == 2, and 2.0000000001 also gives 2.
    """
    return math.ceil(value - CEIL_EPSILON)


def km_per_day(config):
    """How far a truck drives in one working day (D-051).

    Example: 40 km/h x 10 h = 400 km per day.
    """
    return config.average_speed_kph * config.driving_hours_per_day


def trips_needed(tons, payload_tons):
    """Number of truck trips to carry `tons`: ceil(tons ÷ payload).

    Example: 40 t on a 15 t 10-wheeler -> ceil(2.67) = 3 trips.
    """
    return _careful_ceil(tons / payload_tons)


def trip_days_for(route_km, config):
    """Days one trip takes: ceil(km ÷ (speed × hours per day)); 0 for 0 km.

    Example: 450 km at 400 km/day -> ceil(1.125) = 2 days.
    """
    if route_km <= 0:
        return 0
    return _careful_ceil(route_km / km_per_day(config))


# --------------------------------------------------------------
# SECTION: Corridor weight (graph weight, ₱/ton, D-052)
# --------------------------------------------------------------
# The single number per corridor that Kruskal and Dijkstra minimise.
def crew_cost_per_km(truck, rates, config):
    """Daily crew pay turned into ₱/km (D-051), so each corridor gets one
    number: daily crew cost ÷ km driven per day.
    10-wheeler: (1 × (1000 + 300) + 2 × (700 + 300)) ÷ (40 × 10) = 3300 ÷ 400 = 8.25.

    Raises:
        ValueError if speed or driving hours are not positive.
    """
    _check_positive([("average_speed_kph", config.average_speed_kph),
                     ("driving_hours_per_day", config.driving_hours_per_day)])
    return rates.daily_crew_cost(truck) / km_per_day(config)


def edge_cost_per_ton(distance_km, from_name, to_name, truck_name, rates, config):
    """₱/ton of moving one full truck load over this corridor:

    [km × (diesel ÷ km/L + maintenance ₱/km + crew ₱/km) + fee per trip] ÷ payload

    Rounded to 2 dp. The fee is per trip, so it does not grow with km; that
    is why the cheapest route is no longer always the shortest one.
    Worked example: 55 km, 10-wheeler -> (55 x 34.39 + 150) / 15 = 136.11.

    Args:
        distance_km: corridor length; from_name, to_name: its facilities
        (used to look up the fee); truck_name: e.g. "10-wheeler";
        rates: RateTables; config: CostConfig.
    Returns:
        float ₱ per ton, 2 dp.
    Raises:
        ValueError for non-positive inputs; DataError for an unknown truck
        or a corridor with no fee row.
    """
    _check_positive([("distance_km", distance_km)])
    truck = rates.truck(truck_name)
    _check_truck_and_config(truck, config)
    per_km = (config.diesel_price_php_per_liter / truck.km_per_liter
              + truck.maintenance_php_per_km
              + crew_cost_per_km(truck, rates, config))
    fee = rates.fee(from_name, to_name, truck_name)
    return round((distance_km * per_km + fee) / truck.payload_tons, 2)


# --------------------------------------------------------------
# SECTION: Order cost breakdown (D-050, D-051)
# --------------------------------------------------------------
# Pesos for an actual order of N tons along a found route, split into fuel,
# crew, maintenance and fees, for the whole route and for each leg.
class CostBreakdown:
    """Peso breakdown of one delivery (a whole route or one leg).
    crew_cost, total_cost and cost_per_ton are derived from the parts.
    Values are NOT rounded; round only when displaying."""

    def __init__(self, truck_type, tons, trips, route_km, trip_days,
                 fuel_liters, fuel_cost, driver_cost, helper_cost, meal_cost,
                 maintenance_cost, tolls_fees_cost):
        """Store the parts and derive the totals.

        All money arguments are pesos for ALL trips together; route_km and
        trip_days are for one trip. crew_cost = driver + helper + meal;
        total_cost = fuel + crew + maintenance + fees; cost_per_ton =
        total_cost / tons.
        """
        self.truck_type = truck_type
        self.tons = tons
        self.trips = trips
        self.route_km = route_km
        self.trip_days = trip_days
        self.fuel_liters = fuel_liters
        self.fuel_cost = fuel_cost
        self.driver_cost = driver_cost
        self.helper_cost = helper_cost
        self.meal_cost = meal_cost
        self.crew_cost = driver_cost + helper_cost + meal_cost
        self.maintenance_cost = maintenance_cost
        self.tolls_fees_cost = tolls_fees_cost
        self.total_cost = (fuel_cost + self.crew_cost + maintenance_cost
                           + tolls_fees_cost)
        self.cost_per_ton = self.total_cost / tons

    def __repr__(self):
        """Readable one-line summary for debugging."""
        return (f"CostBreakdown({self.truck_type}, {self.route_km} km, {self.tons} t, "
                f"{self.trips} trips x {self.trip_days} days, total {self.total_cost:.2f})")


def _edge_fee(edge, network, truck_name, rates):
    """Return the per-trip fee (₱) for `edge` and this truck.

    The fee table is keyed by facility names, so the edge's node indices are
    turned back into names through the network's graph first.
    """
    graph = network.graph
    return rates.fee(graph.name_of(edge.u), graph.name_of(edge.v), truck_name)


def _crew_split(truck, rates, trips, trip_days):
    """(driver ₱, helper ₱, meal ₱) for all trips: each crew member is paid
    per day, every day of every trip.

    Example: 2 trips x 1 day, 10-wheeler (1 driver, 2 helpers):
    driver 2 x 1 x 1000 = 2000; helper 2 x 2 x 700 = 2800;
    meals 2 x (1 x 300 + 2 x 300) = 1800.
    """
    driver = rates.crew_rate(DRIVER_ROLE)
    helper = rates.crew_rate(HELPER_ROLE)
    crew_days = trips * trip_days
    driver_cost = crew_days * truck.drivers * driver.daily_rate_php
    helper_cost = crew_days * truck.helpers * helper.daily_rate_php
    meal_cost = crew_days * (truck.drivers * driver.meal_allowance_php_per_day
                             + truck.helpers * helper.meal_allowance_php_per_day)
    return driver_cost, helper_cost, meal_cost


def _start_order(tons, truck_name, rates, config):
    """Shared checks for trip_breakdown / leg_breakdowns: (truck, trips).

    Raises:
        ValueError if tons <= 0 or a rate is not positive; DataError for an
        unknown truck.
    """
    if tons <= 0:
        raise ValueError(f"tons must be positive, got {tons}")
    truck = rates.truck(truck_name)
    _check_truck_and_config(truck, config)
    return truck, trips_needed(tons, truck.payload_tons)


def trip_breakdown(path_edges, network, tons, truck_name, rates, config):
    """Trip-based cost of moving `tons` along `path_edges` with `truck_name`.

    trips     = ceil(tons ÷ payload)       trip_days = ceil(km ÷ (speed × hours))
    per trip: fuel = km ÷ km/L × diesel;  maintenance = km × ₱/km;
              crew = trip_days × daily crew pay (driver / helper / meal);
              fees = Σ corridor fee for this truck
    every per-trip amount × trips.

    Unlike the corridor weight (which assumes a full truck and spreads crew
    pay per km), this charges every truck that drives and whole crew days.
    An empty path (source == target) gives zero pesos.

    Args:
        path_edges: Edge objects along the route, in travel order.
        network: the Network (for node names); tons: order size;
        truck_name, rates, config: which truck and which prices.
    Returns:
        CostBreakdown for the whole order.
    """
    truck, trips = _start_order(tons, truck_name, rates, config)
    route_km = sum(edge.distance_km for edge in path_edges)
    trip_days = trip_days_for(route_km, config)
    fees_per_trip = sum(_edge_fee(edge, network, truck_name, rates) for edge in path_edges)
    fuel_liters = trips * route_km / truck.km_per_liter
    driver_cost, helper_cost, meal_cost = _crew_split(truck, rates, trips, trip_days)
    return CostBreakdown(
        truck_type=truck.truck_type, tons=tons, trips=trips,
        route_km=route_km, trip_days=trip_days,
        fuel_liters=fuel_liters,
        fuel_cost=fuel_liters * config.diesel_price_php_per_liter,
        driver_cost=driver_cost, helper_cost=helper_cost, meal_cost=meal_cost,
        maintenance_cost=trips * route_km * truck.maintenance_php_per_km,
        tolls_fees_cost=trips * fees_per_trip,
    )


def leg_breakdowns(path_edges, network, tons, truck_name, rates, config):
    """One CostBreakdown per corridor of the route, in travel order.

    Fuel, maintenance and fees belong to each leg directly. Crew pay is per
    whole day of the whole trip, so it cannot be priced leg by leg (two 50 km
    legs are one day, not two). Instead the route's crew cost is shared by km:
    leg crew = route crew × leg km ÷ route km. Every leg keeps the route's
    trips and trip_days, so the legs add up exactly to trip_breakdown.

    Args: same as trip_breakdown (path_edges must not be empty, since the
    km share divides by the route length).
    Returns:
        list of CostBreakdown, one per edge.
    """
    truck, trips = _start_order(tons, truck_name, rates, config)
    route_km = sum(edge.distance_km for edge in path_edges)
    trip_days = trip_days_for(route_km, config)
    route_driver, route_helper, route_meal = _crew_split(truck, rates, trips, trip_days)

    legs = []
    for edge in path_edges:
        km = edge.distance_km
        share = km / route_km
        fuel_liters = trips * km / truck.km_per_liter
        legs.append(CostBreakdown(
            truck_type=truck.truck_type, tons=tons, trips=trips,
            route_km=km, trip_days=trip_days,
            fuel_liters=fuel_liters,
            fuel_cost=fuel_liters * config.diesel_price_php_per_liter,
            driver_cost=route_driver * share,
            helper_cost=route_helper * share,
            meal_cost=route_meal * share,
            maintenance_cost=trips * km * truck.maintenance_php_per_km,
            tolls_fees_cost=trips * _edge_fee(edge, network, truck_name, rates),
        ))
    return legs
