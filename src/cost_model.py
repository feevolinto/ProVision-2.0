# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/cost_model.py
# Description: Delivery cost from the rate tables (D-050..D-052):
#              the per-truck corridor weight in pesos per ton used by
#              Kruskal and Dijkstra, and the trip-based cost breakdown
#              of an order (fuel, crew, maintenance, tolls & fees).
# Group members: Feevol Into
# ==============================================================

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # type hints only; no runtime import of graph/network/rates
    from src.graph import Edge  # noqa: F401
    from src.network import Network  # noqa: F401
    from src.rates import RateTables  # noqa: F401

DRIVER_ROLE = "Driver"
HELPER_ROLE = "Helper"

# Tolerance for ceil(): 0.3 / 0.1 is 2.9999999999999996 in floating point,
# so a load that exactly fills N trucks (or a route of exactly N days) must
# not round up to N + 1.
CEIL_EPSILON = 1e-9


# --------------------------------------------------------------
# SECTION: Input checks
# --------------------------------------------------------------
def _check_positive(pairs):
    for label, value in pairs:
        if value <= 0:
            raise ValueError(f"{label} must be positive, got {value}")


def _check_truck_and_config(truck, config):
    """Every rate the weight formula divides by or multiplies with must be
    > 0. Fees are checked by the rate tables (they may be 0, D-050)."""
    _check_positive([
        ("diesel_price_php_per_liter", config.diesel_price_php_per_liter),
        ("average_speed_kph", config.average_speed_kph),
        ("driving_hours_per_day", config.driving_hours_per_day),
        ("payload_tons", truck.payload_tons),
        ("km_per_liter", truck.km_per_liter),
        ("maintenance_php_per_km", truck.maintenance_php_per_km),
    ])


def _careful_ceil(value):
    return math.ceil(value - CEIL_EPSILON)


def km_per_day(config):
    """How far a truck drives in one working day (D-051)."""
    return config.average_speed_kph * config.driving_hours_per_day


def trips_needed(tons, payload_tons):
    """Number of truck trips to carry `tons`: ceil(tons ÷ payload)."""
    return _careful_ceil(tons / payload_tons)


def trip_days_for(route_km, config):
    """Days one trip takes: ceil(km ÷ (speed × hours per day)); 0 for 0 km."""
    if route_km <= 0:
        return 0
    return _careful_ceil(route_km / km_per_day(config))


# --------------------------------------------------------------
# SECTION: Corridor weight (graph weight, ₱/ton, D-052)
# --------------------------------------------------------------
def crew_cost_per_km(truck, rates, config):
    """Daily crew pay turned into ₱/km (D-051), so each corridor gets one
    number: daily crew cost ÷ km driven per day.
    10-wheeler: (1 × (1000 + 300) + 2 × (700 + 300)) ÷ (40 × 10) = 3300 ÷ 400 = 8.25."""
    _check_positive([("average_speed_kph", config.average_speed_kph),
                     ("driving_hours_per_day", config.driving_hours_per_day)])
    return rates.daily_crew_cost(truck) / km_per_day(config)


def edge_cost_per_ton(distance_km, from_name, to_name, truck_name, rates, config):
    """₱/ton of moving one full truck load over this corridor:

    [km × (diesel ÷ km/L + maintenance ₱/km + crew ₱/km) + fee per trip] ÷ payload

    Rounded to 2 dp. The fee is per trip, so it does not grow with km; that
    is why the cheapest route is no longer always the shortest one.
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
class CostBreakdown:
    """Peso breakdown of one delivery (a whole route or one leg).
    crew_cost, total_cost and cost_per_ton are derived from the parts.
    Values are NOT rounded; round only when displaying."""

    def __init__(self, truck_type, tons, trips, route_km, trip_days,
                 fuel_liters, fuel_cost, driver_cost, helper_cost, meal_cost,
                 maintenance_cost, tolls_fees_cost):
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
        return (f"CostBreakdown({self.truck_type}, {self.route_km} km, {self.tons} t, "
                f"{self.trips} trips x {self.trip_days} days, total {self.total_cost:.2f})")


def _edge_fee(edge, network, truck_name, rates):
    graph = network.graph
    return rates.fee(graph.name_of(edge.u), graph.name_of(edge.v), truck_name)


def _crew_split(truck, rates, trips, trip_days):
    """(driver ₱, helper ₱, meal ₱) for all trips: each crew member is paid
    per day, every day of every trip."""
    driver = rates.crew_rate(DRIVER_ROLE)
    helper = rates.crew_rate(HELPER_ROLE)
    crew_days = trips * trip_days
    driver_cost = crew_days * truck.drivers * driver.daily_rate_php
    helper_cost = crew_days * truck.helpers * helper.daily_rate_php
    meal_cost = crew_days * (truck.drivers * driver.meal_allowance_php_per_day
                             + truck.helpers * helper.meal_allowance_php_per_day)
    return driver_cost, helper_cost, meal_cost


def _start_order(tons, truck_name, rates, config):
    """Shared checks for trip_breakdown / leg_breakdowns: (truck, trips)."""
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
