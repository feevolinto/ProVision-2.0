# INTRO ANIMATION — "Mindanao draws itself" splash

**For the Lead.** Add a short intro (about 5.5 s) that plays when someone opens ProVision 2.0:

1. The Mindanao outline draws itself.
2. The 15 hubs appear.
3. Fine lines connect them along the corridors.
4. "ProVision 2.0" and the subtitle appear.
5. The intro fades away and shows the dashboard, which has been loading underneath the whole time.

Branch: `git switch -c feat/intro`. Merge to `main` only after the gate passes.

---

## Step 1 — Log the decision (project-manager)
```
Decision: Add an intro animation shown once per browser session: Mindanao outline draws → hubs appear → corridor
  lines connect them → "ProVision 2.0" + subtitle → fade into the dashboard. It is a pure SVG + CSS overlay
  (no JavaScript, no iframe, no time.sleep): the dashboard renders underneath while the intro plays, so the intro
  also covers the real loading time. The Mindanao outline comes from Natural Earth (public domain), prepared once
  by a data-prep tool and stored in data/. Respects reduced-motion settings; skippable; replayable from the footer.
```
PM updates SPEC (UI section), INTERFACES (below), TASKS (IN1–IN5). Dispatch **dev-core** (IN1) and **dev-ui** (IN2–IN5) in parallel; dev-ui can start with a rough placeholder outline until IN1 lands.

---

## Step 2 — Outline data (dev-core, IN1)
- **`tools/build_mindanao_outline.py`** (data-prep tool, never imported by the app):
  1. Download `ne_10m_admin_0_countries.geojson` from the Natural Earth GitHub repository (`nvkelso/natural-earth-vector`, folder `geojson/`) using `urllib`.
  2. Take the Philippines feature.
  3. Keep the polygon(s) whose bounding box lies within lat 4.5–10.5, lon 121.5–127.0. That's mainland Mindanao. Add the larger nearby islands (e.g. Samal, Siargao, Dinagat) only if they are polygons inside that box with an area above a threshold.
  4. Simplify with your own Ramer–Douglas–Peucker (tolerance about 0.01°) to roughly 300–600 points.
  5. Save `data/mindanao_outline.json`: `{"source": "Natural Earth 1:10m, public domain", "rings": [[[lat, lon], ...], ...]}`.
  6. Print the point count per ring and the bounding box.

  If the download fails, print the manual download steps for the user and stop.
- **`src/data_loader.py`:** `load_outline(path) -> list[list[tuple[float, float]]]`. If the file is missing, return `[]`. The intro then skips the outline step and starts with the hubs.
- **Test:** the loaded rings are closed, every point is inside the bounding box, and every hub's coordinates fall inside (or within 5 km of) the mainland ring.

---

## Step 3 — The intro (dev-ui)

### 3.1 Files
```
ui/intro.py
  def project(lat, lon, bbox, width, height, padding) -> tuple[float, float]   # pure; equirectangular with cos(mid-lat) x-scaling
  def build_intro_svg(network, outline_rings) -> str                          # pure; returns the <svg> string
  def intro_css() -> str                                                      # pure; returns the <style> block
  def render_intro(network) -> None                                           # st.html / st.markdown(unsafe_allow_html=True)
```
Every name the intro shows comes from the `Network` (hubs via `network.nodes`, corridors via `network.shape_of(edge)`), so the intro always matches the real data.

### 3.2 When it shows
- **Session flag:** in `streamlit_app.py`, before the dashboard: if `st.session_state.get("intro_shown")` is false, call `render_intro(network)` and then set it to `True`. Render the dashboard normally right after. The overlay sits on top with `position: fixed` and fades itself out with CSS. On the next rerun (any click) the overlay simply isn't rendered.
- **Turning it off:** the query param `?intro=off` disables it, which is handy during development and for AppTest. A **Replay intro** link in the footer sets `intro_shown = False` and reruns.
- **Skip:** a small "Skip intro" control in the bottom-right corner of the overlay, using the checkbox + label CSS trick (`#pv-skip:checked ~ .pv-intro { display: none; }`). If Streamlit's HTML rendering strips the `<input>`, drop the skip control. The intro is short, and the overlay already has `pointer-events: none` after 4.8 s.

### 3.3 Look
- **Overlay:** full viewport, `z-index` above Streamlit's header, background radial gradient `#1E3326` → `#13241A` (deep forest, from the app's `INK`).
- **SVG:** `viewBox="0 0 1000 800"`, centred, max 78vw × 70vh, `preserveAspectRatio="xMidYMid meet"`.
- **Outline:** stroke `#A9C4AE`, 1.4px, no fill at first, then a faint fill `rgba(169,196,174,0.06)`.
- **Corridors:** stroke `#DDE7DA`, 0.8px, opacity 0.55, round caps. Drawn along the real road shapes (simplify each to ≤ 40 points for the intro).
- **Hubs:** circles r=5 with a soft glow (an SVG `feGaussianBlur` filter), coloured by type: Supplier `#7FB08F`, Branch `#B9D3BF`, Depot `#D9B46A`, Project site `#E08A6E`. These are lighter versions of the map colours so they read on the dark background.
- **Wordmark:** "⬢ ProVision" in white with "2.0" in `#9FCBAE`, Inter Tight 700, about 64px, letter-spacing −0.02em.
- **Subtitle:** "Mindanao Construction Supply Network Mapping System" in `#B9D3BF`, Source Sans 3, about 20px, letter-spacing 0.04em.

### 3.4 Timeline (CSS keyframes and `animation-delay` only; no JavaScript)
| Time | What happens | How |
|---|---|---|
| 0.0 – 1.6 s | Mindanao outline draws clockwise | each ring `<path pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">` animated to `0`; fill fades in at 1.4 s |
| 1.3 – 2.5 s | Hubs pop in: suppliers first, then depots, branches, project sites | `transform: scale(0)` → `scale(1.25)` → `scale(1)`, opacity 0 → 1, staggered 60 ms each (delay set inline per node) |
| 2.2 – 3.8 s | Corridor lines draw outward from the suppliers | same `pathLength="1"` trick; delay grows with each corridor's distance from the nearest supplier (computed in Python) |
| 3.4 – 3.9 s | Contracted network (MST) briefly glows | MST corridors get a second, slightly brighter stroke that pulses once (opacity 0 → 0.9 → 0.35) |
| 3.6 – 4.4 s | Map dims to 40 % and drifts up 4 %; wordmark rises in (translateY 12px → 0, opacity 0 → 1); subtitle follows 0.25 s later | |
| 4.4 – 4.9 s | Hold | |
| 4.9 – 5.5 s | Whole overlay fades out (opacity 1 → 0) and becomes `visibility: hidden; pointer-events: none` | `animation-fill-mode: forwards` |

Easing: `cubic-bezier(0.22, 1, 0.36, 1)` for drawing and rising, `ease-out` for the fades.

**Reduced motion:** under `@media (prefers-reduced-motion: reduce)`, show the final frame (outline, hubs, lines, wordmark) still for 1.2 s, then a simple 0.4 s fade. No drawing or popping.

### 3.5 Must not break
- The dashboard underneath renders exactly as before, and AppTest runs with `?intro=off` or with the flag pre-set.
- No JavaScript, no external requests (fonts already load via the existing CSS; if they don't, fall back to system sans).
- The SVG stays under about 150 KB. If it's bigger, simplify the corridor shapes further.
- Header comment and `# SECTION:` blocks in every new file. The restriction checker covers `tools/build_mindanao_outline.py` as a tool and `ui/intro.py` as UI.

---

## Step 4 — Tasks
| ID | Owner | Task |
|---|---|---|
| IN1 | dev-core | Outline tool + `data/mindanao_outline.json` + `load_outline` + tests |
| IN2 | dev-ui | `project()` and `build_intro_svg()` with per-element delays; tests: 15 hub circles, 22 corridor paths, MST glow paths = 14, all points inside the viewBox |
| IN3 | dev-ui | `intro_css()` timeline + reduced-motion block; test that the reduced-motion media query and the fade-out keyframes exist |
| IN4 | dev-ui | Session flag, `?intro=off`, Skip control, footer "Replay intro"; AppTest: first run includes the overlay, the second run does not |
| IN5 | project-manager | DEMO_SCRIPT: open the app fresh (or press Replay intro) to start the demo; one line on where the outline data comes from |

## Step 5 — Gate (Lead)
Unit tests, restriction checker, `python main.py --selftest`, and `streamlit run` starts cleanly. If Playwright is available, capture frames at 0.8 s, 2.0 s, 3.2 s, 4.4 s and 6.0 s into `docs/design/screens/intro_*.png` and check the sequence: outline only → hubs → lines → wordmark → dashboard. Commit `feat(ui): intro animation (IN1–IN5)`, merge, tag `provision-2.0-intro`, **STOP** and report with the frame paths.
