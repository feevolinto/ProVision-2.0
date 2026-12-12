# UI — ProVision 2.0 single-page planner

**For the Lead.** This replaces the layout in `UI_REDESIGN_PROMPT.md` (multipage stepper and sidebar). Keep that file's **visual style** (palette, typography, flat bordered cards) — it is repeated below so this file stands on its own. If `UI_REDESIGN_PROMPT.md` was not run yet, do not run it; run this instead. Visual reference for the style: `docs/design/ui-reference.png` (match its look, not its name, logo or text).

Branch: `git switch -c ui/single-page`. Merge to `main` only after the gate passes.

---

## Step 1 — Log the decisions (project-manager)
```
Decision: ProVision 2.0 becomes ONE page: a slim top bar, a big map, a "Plan a delivery" panel under the map
  (supplier, optional depot stop, destination, load, cost rates), a "Generate plan" button, and results below.
  Supersedes the multipage layout, the 5-step tab stepper and the sidebar "Cost conditions" (sidebar removed).
  The green "workspace" visual style stays.

Decision: A delivery may stop at a depot ("Via depot", optional). The route is the cheapest path supplier → depot
  plus the cheapest path depot → destination, both by our own Dijkstra.

Decision: Order cost is shown as a breakdown, not just ₱/ton. Rates: diesel ₱/L, truck type (sets km/L and
  payload tons), driver & helper ₱/km, tolls & fees ₱/km, maintenance ₱/km. Order cost is trip-based:
  trips = ceil(tons ÷ payload); fuel = trips × km ÷ km/L × diesel; each other cost = trips × km × its rate.
  The corridor weight used by Kruskal and Dijkstra stays ₱/ton (D-004), where other ₱/km = the sum of the three
  rates.

Decision: Results appear only after "Generate plan": cost summary, cost breakdown, route legs table, comparison
  with the contracted-corridors-only route, a cheaper-supplier tip, and CSV downloads.

Decision: The contracted network (MST) is a map layer ("Contracted network") and a "Network plan" section with the
  Kruskal slider. Node lookup happens three ways, all through the hash table: the top-bar search, map popups, and
  the "Under the hood" section (bucket view).
```
PM updates SPEC, INTERFACES (§2, §10 and the UI section below), and TASKS (SP1–SP10), then returns the brief. Dispatch **dev-core**, **dev-algorithms** and **dev-ui** in parallel.

---

## Step 2 — Core changes

### dev-core: cost model and config
- `data/config.json`: replace `other_cost_php_per_km` with
  `driver_php_per_km`, `tolls_fees_php_per_km`, `maintenance_php_per_km` (placeholders that add up to the old 25.0, e.g. 12 / 5 / 8). Add
  `"truck_types": [{"name":"6-wheeler","payload_tons":8,"km_per_liter":5.0}, {"name":"10-wheeler","payload_tons":15,"km_per_liter":3.5}, {"name":"Trailer","payload_tons":25,"km_per_liter":2.5}]` and `"default_truck": "10-wheeler"`. All values are estimates for the user to verify.
- `CostConfig`: add the three rate fields and `truck_name`. Add the property `other_cost_php_per_km` (= sum of the three) so `cost_per_ton` is unchanged.
- `src/cost_model.py` — add:
  ```python
  class CostBreakdown:
      distance_km: float
      tons: float
      trips: int
      fuel_liters: float
      fuel_cost: float
      driver_cost: float
      tolls_fees_cost: float
      maintenance_cost: float
      other_cost: float          # driver + tolls/fees + maintenance
      total_cost: float
      cost_per_ton: float        # total_cost ÷ tons
  def cost_breakdown(distance_km: float, tons: float, config: CostConfig) -> CostBreakdown
  def leg_breakdowns(path_edges: list[Edge], tons: float, config: CostConfig) -> list[CostBreakdown]   # one per leg
  ```
  Tests: a hand-computed example; trips rounding (e.g. 16 t with a 15 t payload = 2 trips); the leg totals add up to the whole route.
- `serializers.py`: `breakdown_to_json`, `plan_to_json` (route, legs, breakdown, comparison) for the CSV and JSON export.

### dev-algorithms: routing via a depot
- `src/routing.py` — add:
  ```python
  def route_via(graph: Graph, source: int, via: int, target: int) -> PathResult | None   # concatenates two Dijkstra paths
  def compare_routes_via(graph: Graph, mst: MSTResult, source: int, via: int | None, target: int) -> RouteComparison
  ```
  `via=None` behaves like `compare_routes`. Tests: via equal to source or target, unreachable via, totals = the sum of both halves.

---

## Step 3 — Page design (dev-ui)

### 3.1 Wireframe (1440 wide; must also fit 1366×768)
```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ ⬢ ProVision 2.0   Mindanao Construction Supply   [ 🔍 Find a hub…        ]  Layers:   │
│                   Network Mapping System                                [All|Contracted|My route]
├──────────────────────────────────────────────────────────────────────────────────────┤
│ 15 hubs · 22 corridors │ Contracted network ₱X/ton (saves Y%) │ Diesel ₱Z/L │ 18/22 km verified │
├──────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│                                                                                      │
│                       B I G   M A P   (full width, ~540 px tall)                     │
│                         legend: bottom-left inside the map                           │
│                                                                                      │
│                                                                                      │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ PLAN A DELIVERY                                                                      │
│ ┌ ① From ─────────┐  ›  ┌ ② Via (optional) ┐  ›  ┌ ③ To ──────────────────┐ ┌ ④ Load ┐ │
│ │ Supplier  [▾]   │     │ Depot [Direct ▾] │     │ (Branch|Project site)  │ │ tons   │ │
│ └─────────────────┘     └──────────────────┘     │ Destination [▾]        │ │ [ 20 ] │ │
│                                                  └────────────────────────┘ └────────┘ │
│ COST RATES                                                                           │
│ Fuel:   Diesel ₱/L [ 65.00 −+]   Truck [10-wheeler ▾]  (15 t · 3.5 km/L)            │
│ Other:  Driver & helper ₱/km [12]   Tolls & fees ₱/km [5]   Maintenance ₱/km [8]     │
│                                         [ Reset rates ]   [   Generate plan   ]      │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ RESULTS  (only after Generate)                                                       │
│ [Total ₱] [Fuel ₱] [Other costs ₱] [Distance km] [Trips] [₱ per ton]                 │
│ Cost breakdown  ████████████ fuel ███████ driver ██ tolls ████ maintenance           │
│ ▌Contracted corridors only: ₱… (+₱…, +…%)        ▌Tip: GenSan supplier is ₱… cheaper [Use it] │
│ Route legs table: # · From → To · km · Fuel ₱ · Other ₱ · Subtotal ₱                 │
│ [⬇ Download plan CSV] [⬇ Download contracted network CSV]                            │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ ▸ Network plan — contracted corridors (Kruskal)     (expander)                       │
│ ▸ Under the hood — hash table & data files           (expander)                       │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Behaviour
- **Top bar:** brand (hexagon glyph `⬢` + **ProVision** + `2.0` in `PRIMARY`), the subtitle in small muted text, a search box, and a layer selector (`st.segmented_control` if available, otherwise a horizontal `st.radio`).
  - **Search:** resolves through `network.find()`. A hit centres and zooms the map on that hub, opens its popup, and shows a small toast like "Found in bucket 7, position 2". A miss shows "No hub named …".
- **Layers:**
  - *All corridors*: every road in grey.
  - *Contracted network*: the MST in `PRIMARY`, the others dimmed.
  - *My route*: shown after Generate. The cheapest route uses `ACCENT` with AntPath animation; the contracted-only route is dashed `INK`; the via depot gets a ring marker. Generate switches to this layer automatically.
- **Map popups:** each marker popup is built from the hash lookup (name, type, city/province, materials as pills, capacity) and has a one-line hint, e.g. "Set as supplier" for suppliers. Clicking a marker (`returned_objects=["last_object_clicked_tooltip"]`) fills the matching field in the Plan panel: suppliers go to ①, depots to ②, branches and project sites to ③ with the delivery type set. The user can then plan the whole delivery from the map.
- **Plan panel:** the destination list filters by delivery type. "Via" defaults to *Direct (no depot)*. Picking a truck type fills km/L and payload, shown as muted text next to it. Changing a rate does nothing until **Generate plan**. Generate stores the plan in `st.session_state` and redraws the map and results.
- **Results:**
  - Show 6 metric tiles.
  - Draw the cost breakdown as a single horizontal stacked bar in HTML/CSS, using palette shades: fuel `PRIMARY`, driver `#5E8C6A`, tolls `#A98A3C`, maintenance `#B5523B`, with amounts in the legend.
  - The comparison callout uses `compare_routes_via` (`PANEL` fill with an `ACCENT` left border).
  - The cheaper-supplier tip uses `cheapest_supplier`. It only appears when another supplier is cheaper, and **Use it** swaps the supplier and regenerates.
  - The legs table comes from `leg_breakdowns`.
  - Downloads come from `serializers`.
- **Network plan expander:** the contracted totals (₱/ton, km, savings vs. all corridors), the Kruskal slider + Play, the step caption, and a compact map (~360 px) showing accepted corridors so far, with the current edge in `ACCENT` (accepted) or dashed terracotta (rejected). Also a sortable contracted-corridors table.
- **Under the hood expander:** the hash table bucket chart (collided buckets in `ACCENT`), the load factor, a table of non-empty buckets with their chains, and the three data files as tables. This is where you show the instructor the data structures.
- **Empty state:** before the first Generate, the results area shows a muted card: *Choose a supplier and a destination, then press Generate plan.* The default selections are already filled (Davao supplier → Butuan branch, 20 t), so one click shows a result.

### 3.3 Visual style (unchanged from the workspace look)
| Token | Hex | Token | Hex |
|---|---|---|---|
| BG | `#F4F6F1` | INK | `#1E3326` |
| PANEL | `#E3EAE0` | TEXT | `#2B3A30` |
| CARD | `#F7F9F5` | MUTED | `#5F6E63` |
| BORDER | `#D6DDD2` | PRIMARY | `#2F5D46` |
| WHITE | `#FFFFFF` | ACCENT | `#C8742F` |

- **Fonts:** Source Sans 3 for body; Inter Tight 700 with −0.02em tracking for headings. The small uppercase section labels ("PLAN A DELIVERY", "COST RATES", "RESULTS") are 13px, weight 700, with 0.18em tracking.
- **Shapes:** cards and panels have a 14px radius, a 1px `BORDER` and almost no shadow. Inputs are white with a 10px radius and are about 44px tall. "Generate plan" is a large `PRIMARY` button; secondary buttons are white with a border.
- **Map:** sits in a card with a 14px radius and CartoDB Positron tiles. Markers: Supplier `#1F4D36` industry · Branch `#5E8C6A` store · Depot `#A98A3C` warehouse · Project site `#B5523B` helmet-safety (or flag). Corridors `#A9B5AA`.
- **`.streamlit/config.toml`:** `primaryColor = "#2F5D46"`, `backgroundColor = "#F4F6F1"`, `secondaryBackgroundColor = "#EDF1EA"`, `textColor = "#2B3A30"`, `[client] toolbarMode = "minimal"`. Set `st.set_page_config(layout="wide", initial_sidebar_state="collapsed")` and hide the sidebar and default nav with CSS.
- **Laptop fit (1366×768):** below 1200px wide the four plan cards wrap to two per row, and the map height drops to about 460px so the top of the plan panel is visible without scrolling.

### 3.4 Files
```
streamlit_app.py        the single page: calls the sections in order
ui/theme.py             palette, inject_global_css(), render_top_bar(), section_label(), card helpers
ui/state.py             cached network/MST per rates, plan inputs, generated plan, selected hub, layer
ui/map_view.py          build_map(network, layer, plan, mst, focus) + legend
ui/plan_panel.py        the Plan a delivery panel + cost rates + Generate
ui/results.py           metric tiles, stacked cost bar, callouts, legs table, downloads
ui/network_plan.py      Kruskal expander
ui/under_the_hood.py    hash table + data files expander
ui/formatters.py        peso(), km(), tons(), percent() — pure
```
Delete `app_pages/` and any sidebar module. Every file keeps its header comment and `# SECTION:` blocks. The UI still never computes paths, trees or hashes itself.

---

## Step 4 — Tasks
| ID | Owner | Task |
|---|---|---|
| SP1 | dev-core | Config rates + truck types; `CostConfig` fields/property; tests |
| SP2 | dev-core | `cost_breakdown`, `leg_breakdowns`, serializers; tests |
| SP3 | dev-algorithms | `route_via`, `compare_routes_via`; tests |
| SP4 | dev-ui | Theme/CSS, top bar, search via hash table, layer selector |
| SP5 | dev-ui | Big map with layers, popups, click-to-fill |
| SP6 | dev-ui | Plan panel + cost rates + Generate + empty state |
| SP7 | dev-ui | Results: tiles, stacked bar, comparison, supplier tip, legs table, downloads |
| SP8 | dev-ui | Network plan expander (Kruskal slider + compact map) |
| SP9 | dev-ui | Under the hood expander (hash view, data tables) |
| SP10 | dev-ui | Delete old pages; update `tests/test_app_pages.py` (AppTest: page loads, Generate with defaults produces results, search finds "  davao MAIN supply ", Use-it swaps supplier) and `tests/test_ui_logic.py` |

## Step 5 — Gate and visual check (Lead)
1. Unit tests, restriction checker, `python main.py --selftest`, and `streamlit run streamlit_app.py` starts cleanly.
2. If Playwright is available (install in `.venv` only), screenshot the page before and after Generate at 1440×900 and 1366×768 into `docs/design/screens/`. Compare against `docs/design/ui-reference.png` for tone, card style and spacing, and against the wireframe in 3.1 for layout. Fix and repeat once. Otherwise, give the user a visual checklist.
3. Commit `feat(ui): single-page planner (SP1–SP10)`, merge to `main`, tag `provision-2.0-single-page`, **STOP** and report with the screenshot paths and any open questions.
