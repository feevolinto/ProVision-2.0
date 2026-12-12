# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/rates.py
# Description: The four rate tables (D-050) held in our own hash
#              tables (D-054): trucks by name, crew pay by role, and
#              corridor fees by the composite key "A|B". A second real
#              use of hashing. No dict or set anywhere in this file.
# Group members: Feevol Into
# ==============================================================
"""Rate tables: truck specs, crew pay and per-corridor fees.

Layer: core (`src/`), standard library only, and no Python dict or set.
Called by: `src/network.py` (build_rate_tables, attached to the Network),
`src/cost_model.py` (truck / crew / fee lookups), and the UI rate editors
(with_overrides for what-if prices).

Key idea: each table is one of our own HashTables. Trucks are keyed by
name ("10-wheeler"), crew by role ("Driver"), and corridor fees by a
composite key "a|b" built from both facility names in sorted order, so the
same road gives the same key in either direction. The original lists are
also kept so the UI can show rows in file order.
"""

import os

from src.data_loader import (DataError, load_corridor_fees, load_crew_rates,
                             load_edges, load_trucks, validate_corridor_fees,
                             validate_crew_rates, validate_trucks)
from src.hash_table import HashTable

# --------------------------------------------------------------
# SECTION: Constants
# --------------------------------------------------------------
# Separator of the corridor key. Facility names never contain "|".
CORRIDOR_KEY_SEPARATOR = "|"
DRIVER_ROLE = "Driver"
HELPER_ROLE = "Helper"


# --------------------------------------------------------------
# SECTION: Corridor key (D-054)
# --------------------------------------------------------------
# One text key per road corridor, the same whichever end is named first.
def corridor_key(a, b):
    """'A|B' with both names normalized (like HashTable keys) and put in
    sorted order, so corridor_key(a, b) == corridor_key(b, a): a corridor is
    the same road in both directions.

    Example: corridor_key("Tagum Branch", "Davao Main Supply")
             == "davao main supply|tagum branch".
    """
    first = HashTable.normalize_key(a)
    second = HashTable.normalize_key(b)
    if second < first:
        first, second = second, first
    return first + CORRIDOR_KEY_SEPARATOR + second


# --------------------------------------------------------------
# SECTION: Building the hash tables
# --------------------------------------------------------------
# Each loaded list becomes a HashTable so any row is found in O(1) average.
def _table_of_trucks(trucks):
    """Return a HashTable mapping truck_type -> TruckType for `trucks`."""
    table = HashTable()
    for truck in trucks:
        table.put(truck.truck_type, truck)
    return table


def _table_of_crew(crew):
    """Return a HashTable mapping role -> CrewRate for `crew`."""
    table = HashTable()
    for rate in crew:
        table.put(rate.role, rate)
    return table


def _table_of_fees(fees):
    """Return a HashTable mapping corridor_key(from, to) -> CorridorFee."""
    table = HashTable()
    for row in fees:
        table.put(corridor_key(row.from_name, row.to_name), row)
    return table


# --------------------------------------------------------------
# SECTION: RateTables
# --------------------------------------------------------------
# The object the cost model asks for a truck, a crew rate or a corridor fee.
class RateTables:
    """Truck matrix, crew matrix and tolls & fees matrix (maintenance is a
    truck column). Lookups go through HashTable; the plain lists keep the
    file order for the UI editors and the CSV download.
    Never edited in place: with_overrides returns a new object (D-018)."""

    def __init__(self, trucks, crew, fees):
        """Build the three hash tables from already-validated lists.

        Args:
            trucks: list of TruckType; crew: list of CrewRate;
            fees: list of CorridorFee.
        """
        # Inputs are assumed valid; build_rate_tables / with_overrides check them.
        self._truck_list = list(trucks)
        self._crew_list = list(crew)
        self._fee_list = list(fees)
        self.trucks = _table_of_trucks(self._truck_list)   # truck name -> TruckType
        self.crew = _table_of_crew(self._crew_list)        # role -> CrewRate
        self.fees = _table_of_fees(self._fee_list)         # corridor_key -> CorridorFee

    # ---------- lookups ----------
    def truck(self, name):
        """TruckType for `name` (any case/spacing); DataError if unknown."""
        found = self.trucks.get(name)
        if found is None:
            raise DataError(f"unknown truck type '{name}' "
                            f"(known: {', '.join(self.truck_names())})")
        return found

    def truck_names(self):
        """Truck names in trucks.csv order (HashTable.keys() has no order)."""
        return [truck.truck_type for truck in self._truck_list]

    def _crew_rate(self, role):
        """Return the CrewRate for `role`; DataError if the role is missing."""
        found = self.crew.get(role)
        if found is None:
            raise DataError(f"crew_rates: missing role '{role}'")
        return found

    def daily_crew_cost(self, truck):
        """₱ per day for the crew of `truck` (a TruckType):
        drivers × (driver rate + meal) + helpers × (helper rate + meal).

        Example, 10-wheeler: 1 × (1000 + 300) + 2 × (700 + 300) = ₱3,300/day.
        """
        driver = self._crew_rate(DRIVER_ROLE)
        helper = self._crew_rate(HELPER_ROLE)
        return (truck.drivers * (driver.daily_rate_php + driver.meal_allowance_php_per_day)
                + truck.helpers * (helper.daily_rate_php + helper.meal_allowance_php_per_day))

    def crew_rate(self, role):
        """CrewRate of 'Driver' or 'Helper' (cost_model splits crew cost)."""
        return self._crew_rate(role)

    def fee(self, a, b, truck_name):
        """₱ per trip for `truck_name` on corridor a-b (either direction).
        DataError if the corridor or the truck is unknown.

        How: one hash-table lookup finds the corridor row, then its short
        list of (truck name, fee) pairs is scanned for the wanted truck.
        """
        row = self.fees.get(corridor_key(a, b))
        if row is None:
            raise DataError(f"corridor_fees: no row for corridor '{a}' - '{b}'")
        wanted = HashTable.normalize_key(truck_name)
        for name, amount in row.fees:
            if HashTable.normalize_key(name) == wanted:
                return amount
        raise DataError(f"corridor_fees: no fee for truck '{truck_name}' "
                        f"on corridor '{a}' - '{b}'")

    # ---------- plain lists for the UI and serializers ----------
    def truck_rows(self):
        """Copy of the TruckType list, file order."""
        return list(self._truck_list)

    def crew_rows(self):
        """Copy of the CrewRate list, file order."""
        return list(self._crew_list)

    def fee_rows(self):
        """Copy of the CorridorFee list, file order."""
        return list(self._fee_list)

    # ---------- what-if edits ----------
    def with_overrides(self, trucks=None, crew=None, fees=None):
        """A NEW RateTables using the given full replacement lists (None =
        keep this table's). Everything is re-validated with the loaders'
        rules (DataError): e.g. a new truck needs a fee on every corridor.
        self is never changed."""
        new_trucks = validate_trucks(self._truck_list if trucks is None else trucks)
        new_crew = validate_crew_rates(self._crew_list if crew is None else crew)
        truck_names = [truck.truck_type for truck in new_trucks]
        # The corridors are the ones this table was built for (from edges.csv).
        new_fees = validate_corridor_fees(self._fee_list if fees is None else fees,
                                          truck_names, self._fee_list)
        return RateTables(new_trucks, new_crew, new_fees)

    def __repr__(self):
        """Readable summary, e.g. RateTables(3 trucks, 2 roles, 22 corridors)."""
        return (f"RateTables({len(self._truck_list)} trucks, "
                f"{len(self._crew_list)} roles, {len(self._fee_list)} corridors)")


# --------------------------------------------------------------
# SECTION: Builder
# --------------------------------------------------------------
# Reads the three rate files (through data_loader) into one RateTables.
def build_rate_tables(data_dir="data"):
    """Load trucks.csv, crew_rates.csv and corridor_fees.csv (checked
    against edges.csv) into a RateTables.

    Raises:
        DataError for a missing file or any invalid row.
    """
    trucks = load_trucks(os.path.join(data_dir, "trucks.csv"))
    crew = load_crew_rates(os.path.join(data_dir, "crew_rates.csv"))
    corridors = load_edges(os.path.join(data_dir, "edges.csv"))
    fees = load_corridor_fees(os.path.join(data_dir, "corridor_fees.csv"),
                              [truck.truck_type for truck in trucks], corridors)
    return RateTables(trucks, crew, fees)
