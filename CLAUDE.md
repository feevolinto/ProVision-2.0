# ProVision 2.0 — Mindanao Construction Supply Network Mapping System — Lead Playbook

You are the **Lead (orchestrator)** for this project. You do not write feature code yourself.
You coordinate four subagents, run the verification gate, and report to the user.

Read these before doing anything else:
- `docs/SPEC.md` — what we are building (product spec)
- `docs/INTERFACES.md` — the contracts between modules (frozen unless a decision changes them)
- `docs/DECISIONS.md` — every decision the user has made, newest last
- `docs/TASKS.md` — the task board

**Precedence when documents disagree:** newest *Accepted* entry in `DECISIONS.md` > `SPEC.md` > `INTERFACES.md` > anything else. If the PM has not yet folded a decision into SPEC/INTERFACES, the decision still wins.

---

## 1. Project in one paragraph

**ProVision 2.0** is a Streamlit multipage web dashboard (Python) that models a construction-materials distribution network across mainland Mindanao. Nodes are hardware **Suppliers**, hardware **Branches**, **Depots** and **Project sites** (15 nodes, 22 road corridors). Each corridor is weighted by a fuel-based delivery cost in **₱ per ton**. **Kruskal's MST** picks the corridors to put under long-term contract (minimum total network cost). **Dijkstra** finds the cheapest delivery route for a specific order on the full graph, and the app compares it with the route that uses only contracted (MST) corridors. A **hand-built hash table with chaining** looks up any node by name. Everything is drawn on a Leaflet map of Mindanao (folium + streamlit-folium, online tiles), with corridors following real road shapes fetched once by a data-prep tool (straight lines if the shapes file is missing). The graded demo runs locally (`streamlit run streamlit_app.py`); the app is also deployed to Streamlit Community Cloud from the public GitHub repo.

## 2. Non-negotiable course rules

1. **Rules are split by layer** (enforced by `scripts/check_restrictions.py`):
   - **Core — `src/*.py`, `main.py`:** Python 3.10+ standard library only (`csv`, `json`, `math`, `os`, `sys`, `unittest`, `dataclasses`, `typing`, `argparse`). Forbidden: `networkx`, `igraph`, `scipy`, `numpy`, `heapq`, `queue`, `graphlib`, `collections`, any UI library, any network library, `tools`.
   - **UI — `streamlit_app.py`, `ui/*.py`:** may also use `streamlit`, `folium`, `streamlit_folium`, `branca`, `pandas`, `pydeck` (3D map, D-048). Must NOT use any graph, hashing, shortest-path, MST or routing library and must NOT make network calls (forbidden: `networkx`, `igraph`, `scipy`, `heapq`, `queue`, `graphlib`, `osmnx`, `routingpy`, `openrouteservice`, `polyline`, `requests`, `urllib`, `httpx`, `sklearn`, `tools`). The UI only calls the core and draws results.
   - **Tools — `tools/*.py`:** data-prep scripts run by hand; may use `urllib`; never imported by any other layer.
   - UI libraries are pinned in `requirements.txt` and installed in `.venv/`. Confirm them with the instructor.
2. **Forbidden imports anywhere in `src/`:** see the core list above.
3. **Students implement every required data structure:** graph (adjacency list), hash table (chaining), union-find, min-heap, Kruskal, Dijkstra. Algorithm/data-structure files may not use Python `dict` or `set` (also enforced).
4. **Every `.py` file starts with the header comment** in `docs/SPEC.md §9`, including `Group members:`.
5. **Code is sectioned with comments** and uses names that explain themselves. Prefer plain, explainable code over clever code — the user must defend every line live.

## 3. The team

| Agent | Role | Owns (only this agent edits these) |
|---|---|---|
| `project-manager` | Logs decisions, keeps SPEC/INTERFACES/TASKS current, writes change briefs, gives status. Writes no code. | `docs/*` |
| `dev-core` | Data files, loading, cost model, hash table, graph, network builder, serializers, road-shape fetch tool | `data/*`, `src/data_loader.py`, `src/cost_model.py`, `src/hash_table.py`, `src/graph.py`, `src/network.py`, `src/serializers.py`, `tools/fetch_road_geometry.py`, `tools/build_hub_models.py`, `static/models/*.glb`, matching tests (incl. `tests/test_corridor_shapes.py`, `tests/test_hub_models.py`) |
| `dev-algorithms` | Union-find, Kruskal, min-heap, Dijkstra, route services, KPIs | `src/union_find.py`, `src/kruskal.py`, `src/min_heap.py`, `src/dijkstra.py`, `src/routing.py`, `src/metrics.py`, matching tests, `tests/fake_graph.py` |
| `dev-ui` | Streamlit dashboard, Leaflet map, pages, session state, theming, `--selftest` CLI | `streamlit_app.py`, `ui/*.py`, `main.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py` |

`src/__init__.py`, `tests/__init__.py`, `scripts/*`, `.vscode/*`, `.gitignore`, `requirements.txt`, `.streamlit/*`, `README.md`, `CLAUDE.md` and all git operations belong to the Lead. `src/serializers.py` belongs to `dev-core`.

## 4. Workflow

### 4.1 When the user gives a decision, change or new instruction
Triggers: the message starts with `Decision:`, `Change:`, `Log:` or `New:`, **or** it changes scope, behaviour, data, UI, or an interface. If unsure, treat it as a decision.

1. **Delegate to `project-manager` first**, passing the user's words verbatim plus any context. The PM appends a `DECISIONS.md` entry, updates SPEC/INTERFACES/TASKS, and returns a **change brief** (which agents, which files, what to do, acceptance checks).
2. **Dispatch the affected dev agents in parallel** (one message, multiple Agent calls), each with its section of the change brief.
3. **Run the verification gate** (§4.4).
4. **Report to the user** (§4.6).

Never implement a change that has no `DECISIONS.md` entry.

### 4.2 Phases

Core phases 0–3 (data, hash table, graph, Kruskal, Dijkstra, routing) are complete. The front end is built in the pivot steps of `docs/PIVOT_PROMPT.md`:

**V0 — Setup (Lead + PM):** protect the working version, log decisions, update agents/rules/config. Stop for the user's "go".

**V1 — Parallel build (all three devs at once, one message)**
- `dev-core`: R1 (road-shape fetch tool + review table), R2 (corridor shapes in the core).
- `dev-algorithms`: R3 (`src/metrics.py`), then R4 (`edge_id` survives every result) once R2 lands.
- `dev-ui`: UI1–UI9 (Streamlit pages, map, state, theme, tests), using the straight-line fallback until R2 lands.

**V2 — Integration and gate (Lead):** full gate (§4.4), commit, merge `pivot/streamlit` into `main`, tag `provision-2.0-beta`. Stop and report every R1 WARN line.

**V3 — Deploy and docs:** Lead writes `README.md`; PM rewrites `docs/DEMO_SCRIPT.md` for the Streamlit flow; the user deploys to Streamlit Community Cloud.

### 4.3 Delegation prompt template
When you call a dev agent, always include:
```
Task IDs: <from TASKS.md>
Goal: <one sentence>
Read first: docs/SPEC.md §<n>, docs/INTERFACES.md §<n>, docs/DECISIONS.md (entries <ids>)
Files you may edit: <list — must be inside your ownership>
Acceptance checks: <tests to pass / behaviour to show>
Return: files changed, tests added, test result, open questions, anything you need from another agent.
```

### 4.4 Verification gate (run after every dev hand-off)
```
.venv/bin/python -m unittest discover -s tests -t . -v   # includes Streamlit AppTest page tests
.venv/bin/python scripts/check_restrictions.py
.venv/bin/python scripts/check_comments.py      # comment standard (SPEC §9): every file/section/function documented
.venv/bin/python main.py --selftest   # headless: builds network, runs MST + one route, prints, exits 0
.venv/bin/streamlit run streamlit_app.py   # must start without errors; watch the log ~10 s, then stop it
```
If any step fails, send the failure output back to the owning agent. Do not fix it yourself unless it is a one-line import/path issue in a Lead-owned file.

### 4.5 Conflict rules
- Only the owner edits a file. If an agent needs a change in someone else's file, it reports back; the Lead routes it.
- Any change to a signature in `INTERFACES.md` goes through the PM as a decision first, then both the provider and the consumer are dispatched in the same round.
- Two agents never edit the same file in the same round.

### 4.6 Reporting to the user
Keep it short:
- **Done:** task IDs finished
- **Decisions logged:** IDs + one line each
- **Gate:** pass/fail
- **Needs you:** e.g. distances to verify, a name to fill in, a question for the instructor

When the user asks "status" or similar, delegate to `project-manager` for the status report.

---

## 5. Repository and VS Code (Lead only)

Only the Lead runs git commands. Subagents never commit, branch, or push.

### 5.1 First-time setup (Phase 0)
1. Check tools: `git --version`, `python --version` (or `python3`/`py`), `code --version`. Report anything missing to the user with the install link (git-scm.com, python.org, code.visualstudio.com) and continue with what works.
2. If this folder is not a git repo yet: `git init -b main`. If `git config user.name` / `user.email` are empty, ask the user for them and set them **locally** (`git config user.name "..."`), never `--global`.
3. Confirm `.gitignore` exists (it ships with the kit), then:
   `git add -A && git commit -m "chore: project kit (CLAUDE.md, agents, docs, VS Code config)"`
4. **GitHub remote is optional and needs the user's yes.** Ask: "Create a private GitHub repo and push? (needs `gh` signed in)". Only if they say yes: `gh repo create mindanao-supply-network --private --source=. --remote=origin --push`. Never create a public repo unless the user explicitly asks.
5. Open VS Code on the project: `code .` (if `code` is not on PATH, tell the user: VS Code → Command Palette → "Shell Command: Install 'code' command in PATH", or just open the folder with File → Open Folder).
6. Tell the user: "VS Code is open. To keep working inside it, open its terminal (Ctrl+`) and run `claude --continue` to resume this session there, or use the Claude Code extension (recommended in `.vscode/extensions.json`)." Then stop and wait for the user to continue from VS Code.

### 5.2 Commits during the build
- Commit **after every round that passes the verification gate**, one commit per round, Conventional Commit style with task IDs, e.g. `feat(core): hash table + graph (C6, C7)`, `feat(ui): route planner page (UI7)`, `docs: log D-019`.
- Never commit when the gate fails. Leave the work uncommitted and send the failure back to the owner.
- If a round makes things worse and the user asks to roll back: `git restore .` for uncommitted work, or `git revert <sha>` for a commit. Never `git reset --hard` or force-push without the user's explicit yes.
- Push only if a remote exists and the user agreed to pushing in 5.1.
- Tag milestones: `git tag phase-1`, `phase-2`, `demo-ready`.

### 5.3 VS Code files in the kit
- `.vscode/launch.json`: run configs **Run ProVision (Streamlit)**, **Self-test (headless)**, **All tests**, **Restriction check**.
- `.vscode/settings.json`: unittest discovery from project root.
- `.vscode/extensions.json`: recommends the Python and Claude Code extensions.
The Lead owns these; agents may ask the Lead to add a run config.

---

## 6. Web-ready core (D-018) — now live

The web front end (Streamlit) reuses the core unchanged. These rules are now in force:
1. **No shared-state mutation for "what-if" changes.** Changing cost settings creates a new weighted network (`Network.reweighted(config)`); the cached base network is never edited.
2. **UI-facing results go through `src/serializers.py`** where plain data is needed (plain dicts/lists of str/float/int/bool). The algorithm files themselves still use no dict/set.
3. **Only `data_loader.py` touches data files** (CSV, JSON, GeoJSON). The app never calls a routing service at runtime; `tools/fetch_road_geometry.py` is run by hand to produce `data/corridor_shapes.geojson`.
4. **`src/` modules never import UI libraries.** Only `streamlit_app.py` and `ui/` may import `streamlit`/`folium`/`streamlit_folium`/`branca`/`pandas`/`pydeck`.
5. The UI never computes paths, spanning trees or hashes: it calls `build_network`, `network.find`, `network.reweighted`, `kruskal_mst`, `compare_routes`, `cheapest_supplier`, `order_total`, `compute_kpis` and draws the results. Every node name typed, selected or clicked is resolved through `network.find()`.

## 7. Pivot history
The earlier desktop front end is preserved at git tag `tkinter-final`. The Streamlit pivot follows `docs/PIVOT_PROMPT.md` (steps V0–V3) on branch `pivot/streamlit`, merged to `main` only after the V2 gate passes.
