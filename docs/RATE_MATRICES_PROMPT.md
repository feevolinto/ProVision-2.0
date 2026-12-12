# RATE MATRICES — trucks, crew, tolls & fees, maintenance

**For the Lead.** Replace the single "other cost per km" rates with four editable rate tables (matrices). Branch: `git switch -c feat/rate-matrices`. Merge to `main` only after the gate passes.

---

## Step 1 — Log the decisions (project-manager)
```
Decision: Delivery costs come from four rate tables (matrices) stored in data files:
  1. Truck matrix (data/trucks.csv): per truck type: payload tons, km per liter, maintenance ₱/km, drivers, helpers.
  2. Crew matrix (data/crew_rates.csv): per role (Driver, Helper): daily rate ₱ and meal allowance ₱/day.
  3. Tolls & fees matrix (data/corridor_fees.csv): per corridor × truck type: ₱ per trip.
  4. Maintenance lives in the truck matrix (₱/km per truck type).
  Supersedes the flat driver/tolls/maintenance ₱/km rates from the single-page decision. Diesel price stays in
  config.json. All values are placeholders/estimates (verified=false) until the user checks them.

Decision: Crew pay is per day, not per km. Trip days = ceil(route km ÷ (average speed × driving hours per day)).
  For corridor weights (Kruskal/Dijkstra need one number per corridor), crew cost is converted to an equivalent
  ₱/km = daily crew cost ÷ (average speed × driving hours per day). Defaults: 40 km/h, 10 h/day (config.json).

Decision: Corridor weight (₱/ton) now depends on the truck type:
  weight = [km × (diesel ÷ km/L + maintenance ₱/km + crew ₱/km) + toll/fee per trip] ÷ payload tons.
  Because fees differ by corridor, the cheapest route is no longer always the shortest one.
  The contracted network (MST) uses the fleet's planning truck (config "planning_truck", default 10-wheeler).
  Delivery routes use the truck the user picks.

Decision: The Plan panel gets a "Recommend truck" option that prices the same delivery with every truck type and
  suggests the cheapest one.

Decision: Truck types and corridor fees are looked up through our own HashTable (keys: truck name, and the
  corridor key "A|B" with the two names in sorted order). This is a second real use of hashing in the project.
```
The PM updates SPEC (cost model, data files, UI), INTERFACES (below), TASKS (RM1–RM9), adds "Needs the user" items (verify truck specs, crew daily rates, corridor fees), and returns the brief. Dispatch all three devs in parallel.

---

## Step 2 — Data files (dev-core)

**`data/trucks.csv`** (placeholders, the user verifies)
```
truck_type,payload_tons,km_per_liter,maintenance_php_per_km,drivers,helpers,verified
6-wheeler,8,5.0,6.00,1,1,false
10-wheeler,15,3.5,9.00,1,2,false
Trailer,25,2.5,14.00,1,2,false
```

**`data/crew_rates.csv`**
```
role,daily_rate_php,meal_allowance_php_per_day,verified
Driver,1000,300,false
Helper,700,300,false
```

**`data/corridor_fees.csv`**: one row per corridor in `edges.csv` (all 22), in ₱ per trip. Defaults are a generic road/entry/terminal fee estimate: 6-wheeler 100, 10-wheeler 150, Trailer 250, `note` = "estimate". The user replaces these with known tolls and fees.
```
from_name,to_name,fee_6_wheeler,fee_10_wheeler,fee_trailer,note,verified
```
One fee column per truck type, named `fee_<truck_type>` with spaces/hyphens turned into `_`. The loader must check that every truck in `trucks.csv` has a fee column and that every corridor has a row. If either is missing, raise `DataError` naming the missing truck or corridor.

**`data/config.json`**: keep `diesel_price_php_per_liter`. Remove the flat driver/tolls/maintenance rates. Add `average_speed_kph: 40`, `driving_hours_per_day: 10`, `planning_truck: "10-wheeler"`.

---

## Step 3 — Interfaces (PM writes these into `docs/INTERFACES.md`)

### dev-core — `src/data_loader.py`
```python
class TruckType:     truck_type: str; payload_tons: float; km_per_liter: float
                     maintenance_php_per_km: float; drivers: int; helpers: int; verified: bool
class CrewRate:      role: str; daily_rate_php: float; meal_allowance_php_per_day: float; verified: bool
class CorridorFee:   from_name: str; to_name: str; fees: list[tuple[str, float]]   # (truck_type, ₱ per trip)
                     note: str; verified: bool
def load_trucks(path) -> list[TruckType]
def load_crew_rates(path) -> list[CrewRate]
def load_corridor_fees(path, truck_types: list[str], corridors: list[EdgeRecord]) -> list[CorridorFee]
```

### dev-core — `src/rates.py` (new; lookups go through `HashTable`)
```python
def corridor_key(a: str, b: str) -> str                 # "A|B" with names sorted, normalized
class RateTables:
    trucks: HashTable          # truck name -> TruckType
    crew: HashTable            # role -> CrewRate
    fees: HashTable            # corridor_key -> CorridorFee
    def truck(self, name: str) -> TruckType             # DataError if unknown
    def truck_names(self) -> list[str]                  # in file order
    def daily_crew_cost(self, truck: TruckType) -> float   # drivers×(driver rate+meal) + helpers×(helper rate+meal)
    def fee(self, a: str, b: str, truck_name: str) -> float
    def with_overrides(self, trucks=None, crew=None, fees=None) -> "RateTables"   # new object for UI edits
def build_rate_tables(data_dir: str = "data") -> RateTables
```

### dev-core — `src/cost_model.py`
```python
def crew_cost_per_km(truck, rates, config) -> float
def edge_cost_per_ton(distance_km, from_name, to_name, truck_name, rates, config) -> float   # the weight formula above
class CostBreakdown:
    truck_type: str; tons: float; trips: int; route_km: float; trip_days: int
    fuel_liters: float; fuel_cost: float
    driver_cost: float; helper_cost: float; meal_cost: float; crew_cost: float
    maintenance_cost: float; tolls_fees_cost: float
    total_cost: float; cost_per_ton: float
def trip_breakdown(path_edges, network, tons, truck_name, rates, config) -> CostBreakdown
    # trips = ceil(tons ÷ payload); per trip: fuel = km ÷ km/L × diesel; maintenance = km × rate;
    # crew = trip_days × daily crew cost (split into driver / helper / meal); fees = Σ corridor fee for the truck;
    # every per-trip amount × trips
def leg_breakdowns(path_edges, network, tons, truck_name, rates, config) -> list[CostBreakdown]
    # per leg; crew is split across legs by km share so that the leg totals equal trip_breakdown
```
Remove the old `cost_per_ton(distance_km, config)`, or keep it as a thin wrapper only if tests still need it.

### dev-core — `src/network.py`
```python
def build_network(data_dir="data") -> Network            # also loads RateTables; weights use config.planning_truck
Network.rates: RateTables
Network.truck_name: str                                   # truck the current weights are for
Network.reweighted(config, rates=None, truck_name=None) -> Network   # new Network; original unchanged
```

### dev-algorithms — `src/planner.py` (new)
```python
class TruckOption: truck_type: str; comparison: RouteComparison; breakdown: CostBreakdown
def plan_delivery(base_network, config, rates, source, via, target, tons, truck_name) -> TruckOption
    # reweights for the truck, runs compare_routes_via, prices the cheapest route with trip_breakdown
def recommend_truck(base_network, config, rates, source, via, target, tons) -> list[TruckOption]
    # every truck type, sorted by breakdown.total_cost (ties: fewer trips first)
```
Tests: with fees set to 0, the route equals the shortest-km route. With a very high fee on one corridor, Dijkstra avoids that corridor. `recommend_truck` ordering. 16 t on an 8 t truck = 2 trips.

---

## Step 4 — UI (dev-ui)

Put the **Rate tables** section between "Cost rates" and "Generate plan" in the Plan panel, as four pill tabs:

| Tab | Content |
|---|---|
| **Trucks** | `st.data_editor` of the truck matrix (payload, km/L, maintenance ₱/km, drivers, helpers). Plain column labels with units. |
| **Crew pay** | Editor for Driver/Helper daily rate and meal allowance, plus average speed and driving hours/day. A muted line underneath shows: "10-wheeler crew: 1 driver + 2 helpers = ₱X/day ≈ ₱Y/km". |
| **Tolls & fees** | Editor with rows = corridors and columns = truck types (₱ per trip), with a note column and a filter box. Unverified rows show a small grey "estimate" tag. |
| **Maintenance** | Read-only summary of maintenance ₱/km per truck, with a small bar chart. Editing happens in the Trucks tab, and a hint says so. |

- **Cost rates row:** diesel price; a truck type select with a **Recommend truck** toggle next to it.
- **Edits:** they live in `st.session_state` and apply on **Generate plan** via `RateTables.with_overrides`. Add buttons **Reset tables** and **Download rate tables (CSV, zip of 3 files)**. The app never writes to `data/`, because Streamlit Cloud doesn't keep file changes.
- **Validation:** before Generate, check that all values are positive and that the crew counts are whole numbers. Show inline errors and disable Generate until they're fixed.

**Results changes:**
- **Metric tiles:** Total ₱ · Fuel ₱ · Crew ₱ · Maintenance ₱ · Tolls & fees ₱ · Trips × days · ₱ per ton.
- **Stacked cost bar:** fuel, crew, maintenance, tolls & fees.
- **Legs table:** km · fuel · crew · maintenance · fees · subtotal.
- **Recommend truck on:** a small comparison table (truck · trips · total ₱ · ₱/ton · route km). The cheapest row has a "Recommended" tag and a **Use this truck** button.
- **Contracted network (map layer and Network plan expander):** add the caption "Planned for: 10-wheeler (fleet planning truck)".

Plain labels, no jargon: "Truck capacity (tons)", "Fuel economy (km per liter)", "Maintenance (₱ per km)", "Daily pay (₱)", "Meal allowance (₱ per day)", "Toll & fees (₱ per trip)".

---

## Step 5 — Tasks
| ID | Owner | Task |
|---|---|---|
| RM1 | dev-core | 3 new CSVs + config changes + loaders with validation; tests |
| RM2 | dev-core | `rates.py` (`RateTables` on `HashTable`, `corridor_key`, `with_overrides`); tests |
| RM3 | dev-core | `cost_model.py` weight + `trip_breakdown` + `leg_breakdowns`; hand-computed tests (legs add up to total) |
| RM4 | dev-core | `network.py` per-truck weights; `reweighted` with rates/truck; serializers for breakdown + rate tables |
| RM5 | dev-algorithms | `planner.py`: `plan_delivery`, `recommend_truck`; tests incl. fee-avoidance case |
| RM6 | dev-ui | Rate tables tabs with editors, validation, reset, CSV zip download |
| RM7 | dev-ui | Results: new tiles, 4-part cost bar, legs table, recommend-truck table + "Use this truck" |
| RM8 | dev-ui | Planning-truck caption on contracted network; AppTest updates (edit a fee → route changes; recommend truck shows 3 rows) |
| RM9 | project-manager | Update DEMO_SCRIPT: "raise a toll and watch the route change" moment; add rate sources to "Needs the user" |

## Step 6 — Gate (Lead)
Unit tests · restriction checker (`rates.py` uses no dict/set; add it to the data-structure file list) · `python main.py --selftest` (print the planning truck and one breakdown) · `streamlit run` starts cleanly · screenshots if Playwright is available. Commit `feat: rate matrices (RM1–RM9)`, merge, tag `provision-2.0-rates`, **STOP** and report, listing every value still marked `verified=false`.
