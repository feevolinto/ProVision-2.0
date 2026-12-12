// ==============================================================
// Mindanao Construction Supply Network Mapping System
// File:        ui/map3d.js
// Description: Draws the 3D map with MapLibre GL JS (D-057 to D-059) and
//              the hub models with deck.gl (D-060). Everything that
//              matters (hubs, corridors, the Dijkstra route, the MST
//              corridors and every peso amount) arrives ready-made from
//              ui/map3d.py in one object, the "payload".
//              This file only draws and animates it: no routes, trees,
//              look-ups or costs are computed here. Streets, buildings
//              and place names are OpenStreetMap data from OpenFreeMap;
//              without internet the stored land outline takes over.
// Group members: Feevol Into
// ==============================================================

// --------------------------------------------------------------
// SECTION: Settings
// --------------------------------------------------------------
// Every time, angle, zoom and size that decides how the map looks and moves.
const TILES_ADDRESS = "https://tiles.openfreemap.org/planet";
const FONTS_ADDRESS = "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf";
const TILES_PATIENCE_MS = 5000;       // no map tile for this long: use the stored outline
const TILES_RETRY_MS = 30000;         // while offline, try the tiles again this often
const TILES_MAX_FAILURES = 3;         // failed tiles in a row before giving up on them

const FRAME_MS = 1000 / 30;           // at most 30 pictures per second
const DRIFT_FRAME_MS = 1000 / 10;     // the drift is so slow that 10 look the same
const GLIDE_MS = 1300;                // camera movement over the island
const CITY_GLIDE_MS = 2600;           // camera movement into or out of a city
const DRAW_DELAY_MS = 700;            // let the camera get going before the route draws
const DRAW_MS = 2000;                 // the route draws once over 2 seconds
const ROUTE_PULSE_MS = 3200;          // one light running from start to end
const REST_PULSE_MS = 5000;           // one faint light along the contracted corridors
const DRIFT_MS = 48000;               // one slow swing of the camera, there and back
const DRIFT_DEGREES = 14;             // how far it swings
const REST_BEFORE_DRIFT_MS = 8000;    // untouched time before the camera drifts again

const ISLAND_PITCH = 48;              // camera tilt in degrees
const CITY_PITCH = 62;
const BEARING = -7;                   // camera direction (0 = north up)
const LENS_DEGREES = 30;              // one lens for the whole map, so models and map always agree
const CITY_ZOOM = 15.4;               // streets and buildings
const REGION_ZOOM = 8.4;              // closest useful view without tiles
const FRAME_MAX_ZOOM = 9;             // a very short route is not enlarged more than this
const ZOOM_LIMITS = [5.2, 17.5];
const LIGHTS_MAX_ZOOM = 12;           // closer than this there are no moving lights
const TRAVEL_LIMITS = [[117, 3.5], [131, 13]];                     // the camera stays near Mindanao
const FREE_SPACE = { left: 60, right: 60, top: 96, bottom: 34 };   // pixels kept around a framed area

const PIXELS_PER_METRE = 1 / 900;     // height of a fallback column on the screen

// Hub models: size in pixels of a model with scale 1, far away and close by.
const MODEL_PIXELS = { small: 30, island: 50, city: 42 };
// Per hub type: the model's height (its longest side is 1), how far it is
// turned to the left to show its best side, and "fill". The warehouse and the
// backhoe are narrow, so at the same length they would look too small.
const MODEL_SHAPES = {
  "Supplier": { height: 0.56, turn: 205, fill: 1 },
  "Branch": { height: 0.52, turn: -28, fill: 1.15 },
  "Depot": { height: 0.62, turn: 22, fill: 1 },
  "Project site": { height: 0.48, turn: 80, fill: 1.4 },
};
const FADED_OPACITY = 120;            // of 255, for hubs that are not on the route
const INTRO_CHECK_MS = 400;           // while the opening animation covers the page
const CLEAR = "rgba(255, 255, 255, 0)";

// --------------------------------------------------------------
// SECTION: Small helpers
// --------------------------------------------------------------
// Colours, numbers and the plain data forms MapLibre asks for (GeoJSON).

// "#2F5D46" with opacity 0.5 -> "rgba(47, 93, 70, 0.5)"
function fade(hex, opacity) {
  const parts = [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));
  return `rgba(${parts.join(", ")}, ${opacity})`;
}

// A colour part of the way from one hex colour to another (share 0 to 1).
function blend(fromHex, toHex, share) {
  const channel = (hex, start) => parseInt(hex.slice(start, start + 2), 16);
  const parts = [1, 3, 5].map((start) =>
    Math.round(channel(fromHex, start) + (channel(toHex, start) - channel(fromHex, start)) * share));
  return `rgb(${parts.join(", ")})`;
}

// The value itself, but never below low or above high.
function clamp(value, low, high) {
  return Math.max(low, Math.min(high, value));
}

// Slow start, slow end: turns even time (0 to 1) into a smooth movement.
function ease(share) {
  return share * share * (3 - 2 * share);
}

// A value that changes with the zoom: byZoom([6, 1], [14, 8]) is 1 at zoom 6, 8 at zoom 14.
function byZoom(...stops) {
  return ["interpolate", ["exponential", 1.4], ["zoom"], ...stops.flat()];
}

// One line in GeoJSON, the form in which the map takes its data.
function lineFeature(path, properties) {
  return { type: "Feature", properties, geometry: { type: "LineString", coordinates: path } };
}

// Several GeoJSON features together.
function collection(features) {
  return { type: "FeatureCollection", features };
}

// What must outlive one map (2D/3D switch): the last route that was drawn and the pause button.
function pageMemory() {
  if (!window.provisionMap3d) window.provisionMap3d = { drawnPlanId: null, paused: false };
  return window.provisionMap3d;
}

// Can this browser draw 3D at all? The test picture is given back at once.
function webglWorks() {
  const context = document.createElement("canvas").getContext("webgl2");
  if (context) context.getExtension("WEBGL_lose_context")?.loseContext();
  return context !== null;
}

// --------------------------------------------------------------
// SECTION: Map style, part 1: streets, water, buildings and names
// --------------------------------------------------------------
// The quiet background. All its colours are mixed from the theme colours that
// Python sends (ui/theme.py).

// Green for parks and orange for food and shops, used for dots and names.
function placeColours(theme) {
  return { green: blend(theme.contracted_halo, theme.contracted, 0.45), warm: blend(theme.route, theme.muted, 0.35) };
}

// Small round markers for parks, shops and other places, painted here because
// the map may not download pictures.
function addPlaceDots(scene) {
  const { theme } = scene.payload;
  const { green, warm } = placeColours(theme);
  for (const [id, color] of [["dot-green", green], ["dot-orange", warm], ["dot-grey", theme.muted]]) {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 28;
    const pen = canvas.getContext("2d");
    for (const [radius, fill] of [[13, theme.card], [10, color], [3.5, theme.card]]) {
      pen.fillStyle = fill;
      pen.beginPath();
      pen.arc(14, 14, radius, 0, 2 * Math.PI);
      pen.fill();
    }
    scene.map.addImage(id, pen.getImageData(0, 0, 28, 28), { pixelRatio: 2 });
  }
}

// Each layer says which part of the OpenFreeMap data it draws and how. They
// are all paler than our corridors, so a street is never mistaken for one.
function baseLayers(theme, hubLabels) {
  const road = (id, classes, minzoom, width, paint = {}) => ({
    id, type: "line", source: "tiles", "source-layer": "transportation", minzoom,
    filter: ["match", ["get", "class"], classes, true, false],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-width": width, ...paint } });
  const area = (id, sourceLayer, classes, color, opacity) => ({
    id, type: "fill", source: "tiles", "source-layer": sourceLayer,
    filter: ["match", ["get", "class"], classes, true, false],
    paint: { "fill-color": color, "fill-opacity": opacity, "fill-antialias": false } });
  const name = (id, sourceLayer, minzoom, layout, color) => ({
    id, type: "symbol", source: "tiles", "source-layer": sourceLayer, minzoom,
    layout: { "text-field": ["coalesce", ["get", "name:latin"], ["get", "name"]],
              "text-font": ["Noto Sans Regular"], ...layout },
    paint: { "text-color": color, "text-halo-color": fade(theme.card, 0.9), "text-halo-width": 1.4 } });

  // In-between shades of the theme colours, for quiet background detail.
  const wood = blend(theme.land, theme.contracted_halo, 0.3);
  const town = blend(theme.land, theme.card, 0.2);
  const roadEdge = blend(theme.land_edge, theme.land, 0.45);
  const tallBuilding = blend(theme.building, theme.land_edge, 0.3);
  const waterName = blend(theme.muted, theme.sea, 0.2);
  const { green, warm } = placeColours(theme);

  const highways = ["motorway", "trunk"];
  const mainRoads = ["primary", "secondary"];
  const sideRoads = ["tertiary", "minor"];
  const tinyRoads = ["service", "track"];
  const edge = { "line-color": roadEdge };
  const parks = ["park", "garden", "golf", "cemetery", "playground"];
  const meals = ["restaurant", "fast_food", "cafe", "bar", "bakery", "grocery", "shop", "ice_cream"];

  return [
    area("wood", "landcover", ["wood"], wood, 0.7),
    area("grass", "landcover", ["grass", "wetland"], wood, 0.45),
    area("town", "landuse", ["residential", "suburb", "neighbourhood", "commercial", "industrial",
                             "retail"], town, 0.75),
    area("campus", "landuse", ["school", "university", "college", "hospital", "stadium"], theme.card, 0.45),
    { id: "park", type: "fill", source: "tiles", "source-layer": "park",
      paint: { "fill-color": wood, "fill-opacity": byZoom([8, 0.25], [13, 0.8]) } },
    { id: "river", type: "line", source: "tiles", "source-layer": "waterway", minzoom: 8,
      paint: { "line-color": theme.sea, "line-width": byZoom([8, 0.6], [15, 5]) } },
    // Pale bands along the coast, then the water itself, then a thin shore line.
    { id: "shore-glow", type: "line", source: "tiles", "source-layer": "water", maxzoom: 12,
      paint: { "line-color": theme.ink, "line-opacity": 0.14, "line-width": byZoom([6, 5], [11, 14]),
               "line-blur": byZoom([6, 4], [11, 12]) } },
    { id: "water", type: "fill", source: "tiles", "source-layer": "water",
      paint: { "fill-color": theme.sea } },
    { id: "shore", type: "line", source: "tiles", "source-layer": "water",
      paint: { "line-color": theme.land_edge, "line-width": 0.9, "line-opacity": 0.8 } },
    { id: "province", type: "line", source: "tiles", "source-layer": "boundary", maxzoom: 11,
      filter: ["all", ["==", ["get", "admin_level"], 4], ["==", ["get", "maritime"], 0]],
      paint: { "line-color": theme.land_edge, "line-width": 1, "line-dasharray": [3, 3], "line-opacity": 0.7 } },

    // Every street: first a slightly darker edge, then the pale road on top.
    road("tiny-edge", tinyRoads, 14, byZoom([14, 1.4], [17, 9]), edge),
    road("side-edge", sideRoads, 12, byZoom([12, 1.2], [15, 7], [17, 20]), edge),
    road("main-edge", mainRoads, 9, byZoom([9, 1.6], [13, 5], [15, 12], [17, 30]), edge),
    road("highway-edge", highways, 7, byZoom([7, 1.8], [13, 7], [15, 15], [17, 36]), edge),
    road("tiny-road", tinyRoads, 14, byZoom([14, 0.7], [17, 7]), { "line-color": theme.road_minor }),
    road("side-road", sideRoads, 11, byZoom([11, 0.5], [13, 1.6], [15, 5.4], [17, 17]),
         { "line-color": theme.road_minor }),
    road("main-road", mainRoads, 7, byZoom([7, 0.7], [13, 3.6], [15, 10], [17, 27]),
         { "line-color": theme.road_major }),
    road("highway", highways, 5, byZoom([5, 0.8], [9, 1.6], [13, 5.2], [15, 12.6], [17, 32]),
         { "line-color": theme.road_major }),
    road("rail", ["rail"], 12, byZoom([12, 0.8], [16, 2]),
         { "line-color": roadEdge, "line-dasharray": [3, 2] }),

    // Real buildings. The tiles have them from street zoom only.
    { id: "buildings", type: "fill-extrusion", source: "tiles", "source-layer": "building", minzoom: 13.5,
      filter: ["!=", ["get", "hide_3d"], true],
      paint: {
        "fill-extrusion-color": ["interpolate", ["linear"], ["coalesce", ["get", "render_height"], 5],
                                 0, theme.building, 40, tallBuilding],
        "fill-extrusion-height": ["interpolate", ["linear"], ["zoom"], 13.5, 0,
                                  14.5, ["*", 1.25, ["coalesce", ["get", "render_height"], 5]]],
        "fill-extrusion-base": ["interpolate", ["linear"], ["zoom"], 13.5, 0,
                                14.5, ["*", 1.25, ["coalesce", ["get", "render_min_height"], 0]]],
        "fill-extrusion-opacity": 0.94, "fill-extrusion-vertical-gradient": true } },

    // Names. Hub cities are left out: they have our own label.
    name("street-name", "transportation_name", 13,
         { "symbol-placement": "line", "text-size": byZoom([13, 10], [17, 13.5]),
           "symbol-spacing": 320 }, theme.map_label),
    { ...name("place-name", "poi", 14.5,
              { "icon-image": ["match", ["get", "class"], parks, "dot-green", meals, "dot-orange", "dot-grey"],
                "text-size": 11, "text-anchor": "top", "text-offset": [0, 0.75], "text-max-width": 8,
                "symbol-sort-key": ["get", "rank"], "text-padding": 9 },
              ["match", ["get", "class"], parks, green, meals, warm, theme.muted]),
      filter: ["<=", ["get", "rank"], 20] },
    name("sea-name", "water_name", 5,
         { "text-font": ["Noto Sans Italic"], "text-size": byZoom([5, 11], [9, 15]),
           "text-letter-spacing": 0.12, "text-max-width": 7 }, waterName),
    { ...name("town-name", "place", 7.6,
              { "text-size": ["match", ["get", "class"], ["city", "town"], 12.5, 10.5],
                "symbol-sort-key": ["get", "rank"], "text-padding": 14 }, theme.map_label),
      filter: ["all",
        ["match", ["get", "class"], ["city", "town", "village", "suburb", "quarter", "neighbourhood"], true, false],
        ["!", ["in", ["coalesce", ["get", "name:latin"], ["get", "name"]], ["literal", hubLabels]]]] },
    // Invisible names at the hubs: they keep other names away from our badges.
    { id: "hub-space", type: "symbol", source: "hubs",
      layout: { "text-field": ["get", "label"], "text-font": ["Noto Sans Regular"], "text-size": 13,
                "text-offset": [0, -2.6], "text-padding": 24, "text-allow-overlap": true },
      paint: { "text-opacity": 0 } },
  ];
}

// --------------------------------------------------------------
// SECTION: Map style, part 2: the stored outline and our own network
// --------------------------------------------------------------
// A corridor is a ribbon of three lines: wide soft halo, strong body, bright core.
function ourStyle(payload) {
  const { theme, outline, corridors } = payload;
  const isGreen = ["get", "contracted"];
  const line = (id, source, color, width, more = {}) => ({
    id, type: "line", source, layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": color, "line-width": width, ...more.paint },
    ...(more.filter ? { filter: more.filter } : {}) });
  const green = { filter: isGreen };
  const blur = (width) => ({ "line-blur": width });
  const lines = (data) => ({ type: "geojson", data, lineMetrics: true });   // lineMetrics: for the drawing

  return {
    version: 8,
    glyphs: FONTS_ADDRESS,
    transition: { duration: 0, delay: 0 },              // colours change at once: fewer repaints
    light: { anchor: "viewport", color: theme.card, intensity: 0.3, position: [1.4, 215, 35] },
    sources: {
      outline: { type: "geojson", data: { type: "Feature", properties: {}, geometry: {
        type: "MultiPolygon", coordinates: outline.map((ring) => [ring]) } } },
      corridors: lines(collection(corridors.map((row, number) =>
        ({ ...lineFeature(row.path, { row: number, contracted: row.contracted }), id: number })))),
      hubs: { type: "geojson", data: collection(payload.hubs.map((hub) =>
        ({ type: "Feature", properties: { label: hub.label }, geometry: { type: "Point", coordinates: hub.position } }))) },
      contracted: lines(collection([])),
      route: lines(collection([])),
    },
    layers: [
      { id: "background", type: "background", paint: { "background-color": theme.sea } },
      line("outline-glow", "outline", theme.ink, 7, { paint: { "line-opacity": 0.16, ...blur(6) } }),
      { id: "outline-land", type: "fill", source: "outline", paint: { "fill-color": theme.land } },
      line("outline-edge", "outline", theme.land_edge, 1.1),

      line("corridor-edge", "corridors", theme.card, byZoom([6, 4.4], [15, 13]), { paint: { "line-opacity": 0.75 } }),
      line("corridor-grey", "corridors", theme.corridor, byZoom([6, 2.3], [15, 8])),
      line("green-halo", "corridors", theme.contracted_halo, byZoom([6, 15], [15, 46]),
           { ...green, paint: { "line-opacity": 0.5, ...blur(byZoom([6, 10], [15, 32])) } }),
      line("green-body", "corridors", theme.contracted, byZoom([6, 4.4], [15, 14]), green),
      line("green-core", "corridors", theme.contracted_core, byZoom([6, 0.9], [15, 4]), green),

      line("contracted-edge", "contracted", theme.card, byZoom([6, 7.5], [15, 20])),
      line("contracted-body", "contracted", theme.contracted_route, byZoom([6, 4], [15, 11])),
      line("route-halo", "route", theme.route_halo, byZoom([6, 30], [15, 90]),
           { paint: { "line-opacity": 0.75, ...blur(byZoom([6, 20], [15, 60])) } }),
      line("route-edge", "route", theme.card, byZoom([6, 10.4], [15, 30])),
      line("route-body", "route", theme.route, byZoom([6, 8], [15, 24])),
      line("route-core", "route", theme.route_core, byZoom([6, 1.3], [15, 6])),
    ],
  };
}

const ROUTE_LAYERS = ["route-halo", "route-edge", "route-body", "route-core"];
const GREEN_LAYERS = ["green-halo", "green-body", "green-core"];
const FIRST_OWN_LAYER = "corridor-edge";
const MODELS_LAYER = "models-in-front";
const OUTLINE_LAYERS = ["outline-glow", "outline-land", "outline-edge"];
const HOVER_LAYERS = ["route-body", "contracted-body", "corridor-grey"];   // strongest first

// Switch some of the map's layers on or off.
function showLayers(scene, ids, visible) {
  for (const id of ids) scene.map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
}

// --------------------------------------------------------------
// SECTION: Online streets and the stored outline
// --------------------------------------------------------------
// scene.tiles is "waiting" (asked, nothing yet), "online" or "offline". The
// outline shows in every state except "online". Our layers never wait for it.
function startTiles(scene) {
  if (scene.map.getSource("tiles")) return;
  scene.tiles = "waiting";
  scene.tileFailures = 0;
  scene.map.addSource("tiles", { type: "vector", url: TILES_ADDRESS });
  const labels = scene.payload.hubs.flatMap((hub) => [hub.label, `${hub.label} City`]);
  for (const layer of baseLayers(scene.payload.theme, labels)) {
    // Streets and buildings go under our ribbons, names above them. Only the
    // hub models (there already when the internet comes back) are above the names.
    const aboveNames = scene.map.getLayer(MODELS_LAYER) ? MODELS_LAYER : undefined;
    scene.map.addLayer(layer, layer.type === "symbol" ? aboveNames : FIRST_OWN_LAYER);
  }
  if (scene.tiles === "waiting") expectTile(scene);
}

// A clock that runs only while tiles are asked for and none arrives.
function expectTile(scene) {
  if (scene.tileClock === null) scene.tileClock = setTimeout(() => stopTiles(scene), TILES_PATIENCE_MS);
}

// A tile is here. When all asked-for tiles are, the stored outline can go.
function tileArrived(scene) {
  clearTimeout(scene.tileClock);
  scene.tileClock = null;
  scene.tileFailures = 0;
  if (scene.tiles === "waiting" && scene.map.isSourceLoaded("tiles")) {
    scene.tiles = "online";
    scene.map.setPaintProperty("background", "background-color", scene.payload.theme.land);
    showLayers(scene, OUTLINE_LAYERS, false);
  }
}

// One lost tile is no problem, several in a row are. A lost tile list is final.
function tileFailed(scene, isOneTile) {
  scene.tileFailures += 1;
  if (!isOneTile || scene.tileFailures >= TILES_MAX_FAILURES) stopTiles(scene);
}

// Back to the stored outline, and try the tiles again later.
function stopTiles(scene) {
  clearTimeout(scene.tileClock);
  scene.tileClock = null;
  if (scene.tiles === "offline" || scene.closed) return;
  scene.tiles = "offline";
  for (const layer of scene.map.getStyle().layers) {
    if (layer.source === "tiles" || layer.id === "hub-space") scene.map.removeLayer(layer.id);
  }
  scene.map.removeSource("tiles");
  scene.map.setPaintProperty("background", "background-color", scene.payload.theme.sea);
  showLayers(scene, OUTLINE_LAYERS, true);
  const goal = scene.glide ? scene.glide.to : viewNow(scene);
  if (goal.zoom > REGION_ZOOM) {                         // an empty city: step back to the region
    glideTo(scene, { ...goal, zoom: REGION_ZOOM, pitch: ISLAND_PITCH });
  }
  scene.retryClock = setTimeout(() => startTiles(scene), TILES_RETRY_MS);
  wake(scene);
}

// Connect the three functions above to what the map reports.
function watchTiles(scene) {
  scene.map.on("sourcedataloading", (event) => {
    if (event.sourceId === "tiles") expectTile(scene);
  });
  scene.map.on("sourcedata", (event) => {
    if (event.sourceId === "tiles" && event.tile) tileArrived(scene);
  });
  scene.map.on("error", (event) => {
    if (event.sourceId === "tiles" && scene.tiles !== "offline") tileFailed(scene, Boolean(event.tile));
    else if (event.sourceId !== "tiles") console.warn("3D map:", event.error && event.error.message);
  });
  window.addEventListener("online", () => {              // the internet is back
    clearTimeout(scene.retryClock);
    startTiles(scene);
  }, { signal: scene.listeners.signal });
}

// --------------------------------------------------------------
// SECTION: Camera
// --------------------------------------------------------------
// Where the camera looks, and how it glides from one position to the next.

// Size of the map on the page, in pixels.
function mapSize(scene) {
  return { width: scene.stage.clientWidth, height: scene.stage.clientHeight };
}

// A camera position is { lon, lat, zoom, pitch, bearing }.
function viewNow(scene) {
  const centre = scene.map.getCenter();
  return { lon: centre.lng, lat: centre.lat, zoom: scene.map.getZoom(),
           pitch: scene.map.getPitch(), bearing: scene.map.getBearing() };
}

// Put the camera there at once.
function setView(scene, view) {
  scene.map.jumpTo({ center: [view.lon, view.lat], zoom: view.zoom, pitch: view.pitch, bearing: view.bearing });
}

// Camera position that shows a box [[west, south], [east, north]]. The tilt
// makes this hard to solve directly, so: look, measure, correct, repeat. The
// real camera is used for measuring and put back before anything is painted.
function viewOfBounds(scene, bounds) {
  const [[west, south], [east, north]] = bounds;
  const { width, height } = mapSize(scene);
  const corners = [[west, south], [east, south], [east, north], [west, north]];
  const roomWidth = width - FREE_SPACE.left - FREE_SPACE.right;
  const roomHeight = height - FREE_SPACE.top - FREE_SPACE.bottom;
  const before = viewNow(scene);
  if (roomWidth <= 0 || roomHeight <= 0) return before;  // the card has no size yet
  const view = { lon: (west + east) / 2, lat: (south + north) / 2, zoom: 7,
                 pitch: ISLAND_PITCH, bearing: BEARING };
  scene.measuring = true;
  for (let attempt = 0; attempt < 6; attempt++) {
    setView(scene, view);
    const pixels = corners.map((corner) => scene.map.project(corner));
    const left = Math.min(...pixels.map((p) => p.x));
    const right = Math.max(...pixels.map((p) => p.x));
    const top = Math.min(...pixels.map((p) => p.y));
    const bottom = Math.max(...pixels.map((p) => p.y));
    // The ground point under the middle of the box goes to the middle of the free space.
    const centre = scene.map.unproject([
      (left + right) / 2 - (FREE_SPACE.left - FREE_SPACE.right) / 2,
      (top + bottom) / 2 - (FREE_SPACE.top - FREE_SPACE.bottom) / 2]);
    const growth = Math.min(roomWidth / (right - left), roomHeight / (bottom - top));
    view.lon = centre.lng;
    view.lat = centre.lat;
    view.zoom = clamp(view.zoom + Math.log2(growth), ZOOM_LIMITS[0], FRAME_MAX_ZOOM);
  }
  setView(scene, before);
  scene.measuring = false;
  return view;
}

// The route when one is shown, otherwise the whole network.
function homeView(scene) {
  const bounds = scene.payload.bounds;
  return viewOfBounds(scene, scene.payload.cheapest_route ? bounds.route : bounds.network);
}

// Close to one hub: tilted streets and buildings, or the region without tiles.
function hubView(scene, hub) {
  const offline = scene.tiles === "offline";
  const place = { lon: hub.position[0], lat: hub.position[1] };
  return offline
    ? { ...place, zoom: REGION_ZOOM, pitch: ISLAND_PITCH, bearing: BEARING }
    : { ...place, zoom: CITY_ZOOM, pitch: CITY_PITCH, bearing: BEARING - 18 };
}

// Move the camera smoothly, or at once when the user prefers no motion.
function glideTo(scene, target) {
  const from = viewNow(scene);
  const far = Math.abs(target.zoom - from.zoom) > 3;
  scene.glide = { from, to: target, elapsed: 0, duration: far ? CITY_GLIDE_MS : GLIDE_MS };
  if (scene.reducedMotion.matches) stepGlide(scene, scene.glide.duration);
}

// One small step of a glide: the camera is somewhere between "from" and "to".
function stepGlide(scene, milliseconds) {
  const { from, to, duration } = scene.glide;
  scene.glide.elapsed += milliseconds;
  const share = ease(clamp(scene.glide.elapsed / duration, 0, 1));
  const between = (part) => from[part] + (to[part] - from[part]) * share;
  const zoom = between("zoom");
  // When zooming, the sideways movement belongs to the far-away part of the
  // trip; close to the ground it would race past. This keeps it even.
  const zoomed = to.zoom - from.zoom;
  const moved = Math.abs(zoomed) < 0.01 ? share
    : (1 - Math.pow(2, from.zoom - zoom)) / (1 - Math.pow(2, -zoomed));
  setView(scene, { lon: from.lon + (to.lon - from.lon) * moved, lat: from.lat + (to.lat - from.lat) * moved,
                   zoom, pitch: between("pitch"), bearing: between("bearing") });
  if (scene.glide.elapsed >= duration) scene.glide = null;
}

// A slow swing left and right. Speed follows a sine wave, so it starts gently.
function stepDrift(scene, milliseconds) {
  const turn = (2 * Math.PI) / DRIFT_MS;
  scene.driftTime += milliseconds;
  const speed = (DRIFT_DEGREES / 2) * turn * Math.sin(scene.driftTime * turn);
  scene.map.setBearing(scene.map.getBearing() + speed * milliseconds);
}

// --------------------------------------------------------------
// SECTION: The route as a moving line
// --------------------------------------------------------------
// Dijkstra's peso amounts are the clock: "draw up to 500" means "draw up to
// where the trip has cost 500". The map wants that place as a share of the
// line's length, so the length at every point is measured once per route.
// Give the map the two routes of a plan (or none) and measure the cheapest one.
function buildRoute(scene) {
  const { cheapest_route: route, contracted_route: contracted } = scene.payload;
  scene.map.getSource("route").setData(collection(route ? [lineFeature(route.path, {})] : []));
  scene.map.getSource("contracted").setData(collection(contracted ? [lineFeature(contracted.path, {})] : []));
  if (!route) return;
  const places = route.path.map((point) => scene.maplibre.MercatorCoordinate.fromLngLat(point));
  scene.routeLengths = [0];
  for (let i = 1; i < places.length; i++) {
    const step = Math.hypot(places[i].x - places[i - 1].x, places[i].y - places[i - 1].y);
    scene.routeLengths.push(scene.routeLengths[i - 1] + step);
  }
}

// Where the running cost reaches an amount: the place and its share of the line.
function placeAtCost(scene, cost) {
  const { costs, path } = scene.payload.cheapest_route;
  const lengths = scene.routeLengths;
  const last = costs.length - 1;
  let next = 1;
  while (next < last && costs[next] < cost) next++;
  const step = costs[next] - costs[next - 1];
  const part = step > 0 ? clamp((cost - costs[next - 1]) / step, 0, 1) : 1;
  const between = (a, b) => a + (b - a) * part;
  return { point: [between(path[next - 1][0], path[next][0]), between(path[next - 1][1], path[next][1])],
           share: between(lengths[next - 1], lengths[next]) / lengths[last] };
}

// Show the route up to a share of its length; share 1 shows all of it.
function showRouteUpTo(scene, share) {
  const { theme } = scene.payload;
  const colours = [theme.route_halo, theme.card, theme.route, theme.route_core];
  ROUTE_LAYERS.forEach((id, number) => {
    scene.map.setPaintProperty(id, "line-gradient", share >= 1 ? undefined
      : ["step", ["line-progress"], colours[number], clamp(share, 0.0001, 0.9999), CLEAR]);
  });
}

// --------------------------------------------------------------
// SECTION: Moving lights
// --------------------------------------------------------------
// The lights are painted on a clear sheet above the map. The map itself can
// then stay still, which costs far less than redrawing it 30 times a second.
// Wipe the sheet.
function lightsOff(scene) {
  scene.pen.clearRect(0, 0, scene.lights.width, scene.lights.height);
}

// The point at a share (0 to 1) of a line. "shares" says how far along each point is.
function pointAtShare(path, shares, share) {
  let next = 1;
  while (next < shares.length - 1 && shares[next] < share) next++;
  const step = shares[next] - shares[next - 1];
  const part = step > 0 ? clamp((share - shares[next - 1]) / step, 0, 1) : 1;
  return [0, 1].map((i) => path[next - 1][i] + (path[next][i] - path[next - 1][i]) * part);
}

// One light: a short tail that gets wider and brighter towards its head.
function paintLight(scene, path, shares, head, look) {
  const pieces = 12;
  let before = null;
  for (let piece = 0; piece <= pieces; piece++) {
    const share = head - look.tail * (1 - piece / pieces);
    if (share < 0 || share > 1) { before = null; continue; }
    const spot = scene.map.project(pointAtShare(path, shares, share));
    if (before) {
      scene.pen.strokeStyle = fade(look.color, look.opacity * (piece / pieces));
      scene.pen.lineWidth = look.width * (0.35 + 0.65 * piece / pieces);
      scene.pen.beginPath();
      scene.pen.moveTo(before.x, before.y);
      scene.pen.lineTo(spot.x, spot.y);
      scene.pen.stroke();
    }
    before = spot;
  }
}

// Paint all lights for this moment: one on the route, or one per contracted corridor.
function showLights(scene) {
  lightsOff(scene);
  const { theme, cheapest_route: route, corridors } = scene.payload;
  const zoom = scene.map.getZoom();
  // In a city a light would rush past in a blink, so there are none.
  if (scene.reducedMotion.matches || scene.draw || zoom > LIGHTS_MAX_ZOOM) return;
  const larger = Math.pow(1.4, zoom - 7);
  if (route) {
    const shares = scene.routeLengths.map((length) => length / scene.routeLengths[scene.routeLengths.length - 1]);
    paintLight(scene, route.path, shares, scene.routeClock * 1.2,
               { color: theme.route_pulse, opacity: 1, width: 4.6 * larger, tail: 0.18 });
    return;
  }
  // Faint lights on the contracted corridors. Each one starts at another moment.
  corridors.filter((row) => row.contracted).forEach((row) => {
    const clock = (scene.restClock + row.edge_id * 0.37) % 1;
    paintLight(scene, row.path, row.progress, clock * 1.35,
               { color: theme.contracted_core, opacity: 0.9, width: 3.2 * larger, tail: 0.3 });
  });
}

// --------------------------------------------------------------
// SECTION: Hub models (deck.gl) and the fallback columns
// --------------------------------------------------------------
// A hub starts as a simple column. As soon as the model of its type has been
// drawn for the first time, the column gives way to it. So if a model file or
// deck.gl itself is missing, the column simply stays: no hub is ever lost.
// Add deck.gl to the map. Any problem here only means: columns instead of models.
function startModels(scene) {
  const { deck } = window;
  if (!deck) return;
  try {
    scene.models = new deck.MapLibreOverlay({
      interleaved: true,                                 // drawn by the map itself, in the same picture
      views: new deck.MapView({ id: "maplibre", fovy: LENS_DEGREES }),
      effects: [new deck.LightingEffect({
        sky: new deck.AmbientLight({ color: [255, 255, 255], intensity: 2.5 }),
        sun: new deck.DirectionalLight({ color: [255, 250, 238], intensity: 3.6, direction: [-1.6, 1.6, -2] }),
      })],
      layers: modelLayers(scene),
      onDeviceInitialized: (device) => { scene.modelDevice = device; },      // kept to switch it off later
    });
    // The models come after this layer. It makes the map forget how far away
    // the houses are, so a house in front can never hide a hub.
    scene.map.addLayer({ id: MODELS_LAYER, type: "custom", renderingMode: "3d",
      render: (gl) => { gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT); } });
    scene.map.addControl(scene.models);
  } catch (error) {
    console.warn("3D map: no hub models,", error.message);
    scene.models = null;
  }
}

// Width in pixels of a model with scale 1. Small when the whole island is far
// away, largest at the normal island view, smaller again near the ground so a
// model never towers over a real city.
function modelPixels(zoom) {
  const { small, island, city } = MODEL_PIXELS;
  if (zoom < 7) return Math.round(clamp(island - (7 - zoom) * 18, small, island));
  return Math.round(clamp(island - (zoom - 7) * 2.6, city, island));
}

// One layer per hub type, because each type has its own model file.
function modelLayers(scene) {
  const { hubs, cheapest_route: route } = scene.payload;
  scene.modelSize = modelPixels(scene.map.getZoom());
  return Object.keys(MODEL_SHAPES).map((type) => {
    const rows = hubs.filter((hub) => hub.type === type);
    const { turn, fill } = MODEL_SHAPES[type];
    const pixels = scene.modelSize * fill;
    return new window.deck.ScenegraphLayer({
      id: `hubs ${type}`, data: rows, scenegraph: rows.length > 0 ? rows[0].model : null,
      getPosition: (hub) => hub.position,
      getScale: (hub) => [hub.scale, hub.scale, hub.scale],
      getOrientation: [0, turn, 90],                     // 90: the files are y-up, the map is z-up
      getColor: (hub) => [255, 255, 255, route && !hub.on_route ? FADED_OPACITY : 255],   // white = no tint
      sizeScale: 1, sizeMinPixels: pixels, sizeMaxPixels: pixels,                // a size in pixels, not metres
      _lighting: "pbr", pickable: false,                 // clicks are handled by the page elements below
      updateTriggers: { getColor: scene.payload.plan_id },
      onFirstDraw: () => modelReady(scene, type),
      onError: (error) => { console.warn("3D map: model not loaded,", type, error.message); return true; },
    });
  });
}

// The first models of a type are on the screen: its columns can go.
function modelReady(scene, type) {
  if (scene.closed || scene.readyModels.includes(type)) return;
  scene.readyModels.push(type);
  for (const item of scene.hubs) showModel(scene, item);
  placeHubs(scene);
}

// Model or column? The class hides the column and opens a clickable area.
function showModel(scene, item) {
  item.body.classList.toggle("as-model", scene.readyModels.includes(item.hub.type));
}

// Hand deck.gl new layers, after a new plan or a new model size.
function updateModels(scene) {
  if (scene.models) scene.models.setProps({ layers: modelLayers(scene) });
}

// Width and height on the screen, in pixels, of what stands at a hub. Upright
// things look taller the more the camera is tilted.
function hubSize(scene, hub) {
  const pitch = (scene.map.getPitch() * Math.PI) / 180;
  if (scene.readyModels.includes(hub.type)) {
    const { height, fill } = MODEL_SHAPES[hub.type];
    const width = scene.modelSize * fill * hub.scale;
    return { width, height: width * (height * Math.sin(pitch) + 0.2 * Math.cos(pitch)) };
  }
  const tilt = Math.sin(pitch) / Math.sin((ISLAND_PITCH * Math.PI) / 180);
  const closer = clamp(1.15 - (scene.map.getZoom() - 8) * 0.09, 0.6, 1.1);
  return { width: 10, height: hub.elevation * PIXELS_PER_METRE * tilt * closer };
}

// --------------------------------------------------------------
// SECTION: Hubs: badge, name and ring (page elements over the map)
// --------------------------------------------------------------
// They are ordinary page elements, so they stay sharp and slim at every zoom
// and need no map fonts or pictures from the internet.
// A new empty box inside another one.
function part(className, parent) {
  const element = document.createElement("div");
  element.className = className;
  parent.appendChild(element);
  return element;
}

// Make the elements of every hub again, for new data from Python.
function buildHubs(scene) {
  const { hubs, cheapest_route: route, via } = scene.payload;
  scene.hubBox.textContent = "";
  scene.hubs = hubs.map((hub) => {
    const state = route ? (hub.on_route ? " on-route" : " faded") : "";
    const ring = part("ring" + (hub.name === via ? " via" : ""), scene.hubBox);
    const body = part("hub" + state, scene.hubBox);
    body.style.setProperty("--hub", hub.color);
    part("column-shadow", body);
    part("column", body);
    part("model-area", body);
    const badge = part("badge", body);
    const icon = scene.root.querySelector(`.icons [data-type="${hub.type}"]`);
    if (icon) badge.appendChild(icon.cloneNode(true));
    const label = part("label" + state, scene.hubBox);
    label.textContent = hub.label;
    for (const element of [body, label]) connectHub(scene, element, hub);
    const item = { hub, ring, body, badge, label, side: "above",
                   width: label.offsetWidth, height: label.offsetHeight };
    showModel(scene, item);
    return item;
  });
  // Hubs on the route choose their label place first, then the largest ones.
  scene.hubs.sort((a, b) => (b.hub.on_route - a.hub.on_route) || (b.hub.elevation - a.hub.elevation));
  showRings(scene);
  updateModels(scene);
  placeHubs(scene);
}

// Only the chosen hub has the dark ring.
function showRings(scene) {
  for (const { hub, ring } of scene.hubs) ring.classList.toggle("chosen", hub.name === scene.chosenHub);
}

// Hover card and click for one hub. A click is the only thing sent to Python.
function connectHub(scene, element, hub) {
  element.addEventListener("pointermove", (event) => {
    scene.lastTouch = performance.now();
    const box = scene.stage.getBoundingClientRect();
    showHoverCard(scene, hub.card, event.clientX - box.left, event.clientY - box.top);
  });
  element.addEventListener("pointerleave", () => showHoverCard(scene, null));
  element.addEventListener("click", (event) => {
    event.stopPropagation();
    chooseHub(scene, hub);
    scene.sendClick(hub.name);                           // Python looks the name up in the hash table
  });
}

// Do two boxes on the screen touch?
function overlaps(a, b) {
  return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
}

// Put every hub at its place on the screen. Each name tries its last side
// first, then the others, and takes the first that covers no hub or name.
function placeHubs(scene) {
  const pitch = (scene.map.getPitch() * Math.PI) / 180;
  if (scene.models && modelPixels(scene.map.getZoom()) !== scene.modelSize) updateModels(scene);
  const spots = scene.hubs.map(({ hub }) => {
    const { x, y } = scene.map.project(hub.position);
    const size = hubSize(scene, hub);
    return { x, y, tall: size.height, half: Math.max(12, size.width * 0.4) };
  });
  const move = (element, x, y) => {
    element.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
  };
  scene.hubs.forEach((item, number) => {
    const { x, y, tall, half } = spots[number];
    move(item.body, x, y);
    item.body.style.setProperty("--tall", `${tall.toFixed(1)}px`);
    item.body.style.setProperty("--half", `${half.toFixed(1)}px`);
    item.body.style.zIndex = String(1000 + Math.round(clamp(y, 0, 5000)));      // nearer hubs in front
    item.ring.style.setProperty("--half", `${half.toFixed(1)}px`);
    item.ring.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scaleY(${Math.cos(pitch).toFixed(3)})`;
  });
  const taken = spots.flatMap(({ x, y, tall, half }) => [
    { left: x - 12, right: x + 12, top: y - tall - 22, bottom: y - tall },       // the badge
    { left: x - half, right: x + half, top: y - tall, bottom: y + 4 }]);         // the model
  scene.hubs.forEach((item, number) => {
    const { x, y, tall, half } = spots[number];
    const { width, height } = item;
    const corners = {
      above: [x - width / 2, y - tall - 25 - height],
      right: [x + 15, y - tall - 11 - height / 2],
      left: [x - width - 15, y - tall - 11 - height / 2],
      below: [x - width / 2, y + 6],
      lowRight: [x + half + 2, y - height / 2],
    };
    let chosen = null;
    for (const side of [item.side, "above", "right", "left", "below", "lowRight"]) {
      const [left, top] = corners[side];
      const box = { left, top, right: left + width, bottom: top + height };
      if (!taken.some((other) => overlaps(box, other))) {
        chosen = box;
        item.side = side;
        break;
      }
    }
    item.label.classList.toggle("no-room", chosen === null);
    if (!chosen) return;
    taken.push(chosen);
    move(item.label, chosen.left, chosen.top);
  });
  if (scene.draw) placeTip(scene);
  scene.haze.style.opacity = clamp((scene.map.getZoom() - 12) / 2.5, 0, 1).toFixed(2);       // only in a city
}

// The white dot at the end of the route while it is being drawn.
function placeTip(scene) {
  const { x, y } = scene.map.project(scene.draw.place.point);
  scene.tip.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
}

// --------------------------------------------------------------
// SECTION: Counter, hover card and buttons
// --------------------------------------------------------------
// The small panels on the map. Their texts come ready-made from Python; only
// the running amount is written here while the route is being drawn.

// Fill the counter for a plan: which truck the price is for, and the stops.
function buildCounter(scene) {
  const route = scene.payload.cheapest_route;
  scene.counter.hidden = !route;
  scene.replayButton.hidden = !route || scene.reducedMotion.matches;
  scene.pauseButton.hidden = scene.reducedMotion.matches;
  scene.stopsBox.textContent = "";
  scene.stopNames = [];
  if (!route) return;
  scene.noteBox.textContent = route.rate_note;           // which truck the price is for
  route.stops.forEach((stop, number) => {
    if (number > 0) scene.stopsBox.append(" › ");
    const name = document.createElement("span");
    name.textContent = stop.label;
    scene.stopsBox.appendChild(name);
    scene.stopNames.push(name);
  });
}

// While drawing: the running cost. When done: exactly the text from Python.
function showCost(scene) {
  const route = scene.payload.cheapest_route;
  scene.tip.hidden = !route || !scene.draw || scene.draw.cost <= 0;
  if (!route) return;
  const cost = scene.draw ? scene.draw.cost : route.total_cost;
  const running = cost.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  scene.counterValue.textContent = scene.draw ? `₱${running}/ton` : route.total_text;
  route.stops.forEach((stop, number) =>
    scene.stopNames[number].classList.toggle("reached", cost >= stop.cumulative_cost));
}

// Show a card next to the pointer, or hide it when there is none.
function showHoverCard(scene, card, x, y) {
  scene.hoverCard.hidden = !card;
  if (!card) return;
  for (const name of ["title", "line1", "line2"]) {
    const line = scene.hoverCard.querySelector(`.hover-${name}`);
    line.textContent = card[name];
    line.hidden = card[name] === "";
  }
  // Next to the pointer, but always inside the map.
  const { width, height } = mapSize(scene);
  const left = clamp(x + 16, 8, width - scene.hoverCard.offsetWidth - 8);
  const fitsBelow = y + 18 + scene.hoverCard.offsetHeight < height - 8;
  const top = fitsBelow ? y + 18 : y - scene.hoverCard.offsetHeight - 14;
  scene.hoverCard.style.transform = `translate(${left}px, ${top}px)`;
}

// The pointer is over the map, not over a hub: is there a corridor or route?
function hoverLine(scene, event) {
  if (scene.glide || event.originalEvent.target.closest(".hub, .label")) return;   // hubs show their own card
  const { x, y } = event.point;
  const found = scene.map.queryRenderedFeatures([[x - 5, y - 5], [x + 5, y + 5]], { layers: HOVER_LAYERS });
  const best = HOVER_LAYERS.map((id) => found.find((item) => item.layer.id === id)).find(Boolean);
  const { cheapest_route: route, contracted_route: contracted, corridors } = scene.payload;
  let card = null;
  if (best && best.layer.id === "route-body") card = route && route.card;
  else if (best && best.layer.id === "contracted-body") card = contracted && contracted.card;
  else if (best) card = corridors[best.properties.row].card;
  showHoverCard(scene, card, x, y);
}

// A hub was clicked: ring it and fly there.
function chooseHub(scene, hub) {
  scene.chosenHub = hub.name;
  showRings(scene);
  showHoverCard(scene, null);                            // the hub is about to move away from it
  glideTo(scene, hubView(scene, hub));
  scene.userMoved = true;
  wake(scene);
}

// The pause button says what is going on now.
function showPauseButton(scene) {
  const paused = pageMemory().paused;
  scene.pauseButton.setAttribute("aria-pressed", String(paused));
  scene.pauseButton.textContent = paused ? "Motion paused" : "Pause motion";
}

// Buttons, and every way to touch the map.
function connectControls(scene) {
  const listen = { signal: scene.listeners.signal };     // all removed together in stopScene()
  const goHome = () => {
    scene.userMoved = false;
    glideTo(scene, homeView(scene));
  };
  scene.resetButton.addEventListener("click", () => { goHome(); wake(scene); }, listen);
  scene.replayButton.addEventListener("click", () => { goHome(); startDraw(scene); wake(scene); }, listen);
  scene.pauseButton.addEventListener("click", () => {
    pageMemory().paused = !pageMemory().paused;
    showPauseButton(scene);
    wake(scene);
  }, listen);

  // Any touch of the map stops the drift; a press or a scroll also stops a glide.
  const touched = () => { scene.lastTouch = performance.now(); };
  const grabbed = () => { touched(); scene.glide = null; scene.userMoved = true; };
  scene.stage.addEventListener("pointermove", touched, { ...listen, passive: true });
  scene.stage.addEventListener("pointerdown", grabbed, { ...listen, passive: true });
  scene.stage.addEventListener("wheel", grabbed, { ...listen, passive: true });
  scene.stage.addEventListener("keydown", (event) => { if (event.key !== "Tab") grabbed(); }, listen);
  scene.stage.addEventListener("pointerleave", () => showHoverCard(scene, null), listen);
}

// --------------------------------------------------------------
// SECTION: Motion (one loop, and only while something moves)
// --------------------------------------------------------------
// frame() runs about 30 times a second and moves everything one small step.
// When nothing is left to move it stops, and wake() starts it again.

// Draw the route from the beginning. It waits a moment for the camera.
function startDraw(scene) {
  scene.draw = { planId: scene.payload.plan_id, elapsed: -DRAW_DELAY_MS, cost: 0, place: placeAtCost(scene, 0) };
  scene.routeClock = 0;
  lightsOff(scene);
  showRouteUpTo(scene, 0);
  if (scene.reducedMotion.matches) finishDraw(scene);
  showCost(scene);
}

// The whole route is there: remember it, and tell screen readers the result.
function finishDraw(scene) {
  const route = scene.payload.cheapest_route;
  pageMemory().drawnPlanId = scene.draw.planId;
  scene.draw = null;
  showRouteUpTo(scene, 1);
  scene.spoken.textContent = `Cheapest route: ${route.total_text}, ${route.rate_note}.`;
}

// One small step of the drawing. The cost leads, the line follows.
function stepDraw(scene, milliseconds) {
  scene.draw.elapsed += milliseconds;
  if (scene.draw.elapsed <= 0) return;
  const share = clamp(scene.draw.elapsed / DRAW_MS, 0, 1);
  scene.draw.cost = scene.payload.cheapest_route.total_cost * ease(share);
  scene.draw.place = placeAtCost(scene, scene.draw.cost);
  if (share === 1) finishDraw(scene);
  else { showRouteUpTo(scene, scene.draw.place.share); placeTip(scene); }
  showCost(scene);
}

// True while the opening animation (ui/intro.py) covers the page. The browser
// keeps this list up to date by itself, so looking at it costs nothing.
const introBoxes = document.getElementsByClassName("pv-intro");

function introCovers() {
  return introBoxes.length > 0 && introBoxes[0].checkVisibility({ visibilityProperty: true });
}

// Is there anything to animate right now? Under the opening animation nothing
// moves, so the route is not drawn where nobody can see it.
function somethingMoves(scene) {
  if (!scene.ready || document.hidden || !scene.onScreen || scene.reducedMotion.matches) return false;
  if (introCovers()) {
    clearTimeout(scene.introClock);
    scene.introClock = setTimeout(() => wake(scene), INTRO_CHECK_MS);        // look again a little later
    return false;
  }
  return Boolean(scene.glide || scene.draw || !pageMemory().paused);
}

// One picture of the animation.
function frame(scene, now) {
  scene.frameRequest = null;
  if (!somethingMoves(scene)) return;                    // the loop ends here
  scene.frameRequest = requestAnimationFrame((time) => frame(scene, time));
  const passed = now - scene.lastFrame;
  if (passed < FRAME_MS - 3) return;                     // too early for the next picture
  scene.lastFrame = now;
  const milliseconds = Math.min(passed, 100);            // no jump after a pause

  if (scene.glide) stepGlide(scene, milliseconds);
  if (scene.draw) stepDraw(scene, milliseconds);
  if (pageMemory().paused) return;
  scene.restClock = (scene.restClock + milliseconds / REST_PULSE_MS) % 1;
  if (!scene.draw) scene.routeClock = (scene.routeClock + milliseconds / ROUTE_PULSE_MS) % 1;
  showLights(scene);
  const untouched = now - scene.lastTouch > REST_BEFORE_DRIFT_MS;
  if (scene.payload.cheapest_route || scene.glide || !untouched) return;
  scene.driftWait += milliseconds;
  if (scene.driftWait >= DRIFT_FRAME_MS - 3) {
    stepDrift(scene, scene.driftWait);
    scene.driftWait = 0;
  }
}

// Start the loop if something has to move and it is not running yet.
function wake(scene) {
  if (scene.frameRequest !== null || !somethingMoves(scene)) return;
  scene.lastFrame = performance.now();
  scene.frameRequest = requestAnimationFrame((time) => frame(scene, time));
}

// --------------------------------------------------------------
// SECTION: New data from Python (called on every Streamlit rerun)
// --------------------------------------------------------------
// Compares the new data with the old and moves only what changed, so an
// ordinary rerun leaves the camera alone and does not draw the route again.
function showPayload(scene, payload) {
  const before = scene.payload;
  const firstTime = !scene.ready;
  scene.payload = payload;
  scene.ready = true;
  const route = payload.cheapest_route;
  const hadRoute = Boolean(before && before.cheapest_route);
  const focusChanged = payload.focus !== (before ? before.focus : null);
  if (focusChanged) scene.chosenHub = payload.focus;
  const focusHub = payload.hubs.find((hub) => hub.name === payload.focus);

  // The route is the star: while it shows, every corridor is the same quiet grey.
  showLayers(scene, GREEN_LAYERS, !route);
  scene.map.setPaintProperty("corridor-grey", "line-opacity", payload.layer === "contracted" ? 0.45 : 1);
  buildRoute(scene);
  if (firstTime) setView(scene, viewOfBounds(scene, payload.bounds.network));
  buildHubs(scene);
  buildCounter(scene);

  const beingDrawn = scene.draw ? scene.draw.planId : pageMemory().drawnPlanId;
  if (route && payload.plan_id !== beingDrawn) {         // a new plan: frame it and draw it once
    scene.userMoved = false;
    scene.chosenHub = focusChanged ? payload.focus : null;
    showRings(scene);
    glideTo(scene, homeView(scene));
    startDraw(scene);
  } else if (Boolean(route) !== hadRoute) {              // the route appeared or went away
    scene.draw = null;
    showRouteUpTo(scene, 1);
    scene.userMoved = false;
    if (!route) scene.chosenHub = payload.focus;
    showRings(scene);
    if (firstTime) setView(scene, homeView(scene));
    else glideTo(scene, homeView(scene));
  } else if (focusChanged) {                             // the search box found (or left) a hub
    scene.userMoved = Boolean(focusHub);
    glideTo(scene, focusHub ? hubView(scene, focusHub) : homeView(scene));
  }
  showCost(scene);
  showLights(scene);
  wake(scene);
}

// --------------------------------------------------------------
// SECTION: Start and clean up
// --------------------------------------------------------------
// A "scene" is one 3D map on the page with everything that belongs to it.

// Make the map itself, once the drawing libraries are on the page.
function createMap(scene, payload) {
  scene.maplibre = window.provisionLibrary.maplibre;
  scene.root.adoptedStyleSheets = [window.provisionLibrary.css];
  const [[west, south], [east, north]] = payload.bounds.network;
  scene.map = new scene.maplibre.Map({
    container: scene.stage,
    style: ourStyle(payload),
    center: [(west + east) / 2, (south + north) / 2], zoom: 6.5, pitch: ISLAND_PITCH, bearing: BEARING,
    minZoom: ZOOM_LIMITS[0], maxZoom: ZOOM_LIMITS[1], maxPitch: 70, maxBounds: TRAVEL_LIMITS,
    attributionControl: false,                           // our own credit line is always visible
    pixelRatio: Math.min(window.devicePixelRatio || 1, 2),
    canvasContextAttributes: { antialias: true },
    fadeDuration: 0, refreshExpiredTiles: false, renderWorldCopies: false,
  });
  scene.map.setVerticalFieldOfView(LENS_DEGREES);
  scene.map.getCanvas().setAttribute("aria-label",
    "Map. Arrow keys move it, plus and minus zoom, Shift with arrows turns and tilts.");
  // Inside the map's own box, so dragging or scrolling over a hub still moves the map.
  scene.hubBox = part("hubs", scene.map.getCanvasContainer());
  scene.lights = document.createElement("canvas");
  scene.lights.className = "lights";
  scene.map.getCanvasContainer().insertBefore(scene.lights, scene.hubBox);
  scene.pen = scene.lights.getContext("2d");
  scene.haze = part("haze", scene.map.getCanvasContainer());
  scene.tip = part("tip", scene.hubBox.parentNode);
  scene.tip.hidden = true;
  sizeLights(scene);
  scene.map.on("move", () => {
    if (!scene.ready || scene.measuring) return;
    placeHubs(scene);
    showLights(scene);
  });
  scene.map.on("mousemove", (event) => { if (scene.ready) hoverLine(scene, event); });
  watchTiles(scene);
  scene.map.once("style.load", () => {                   // our own layers are ready; streets come later
    showPayload(scene, scene.waitingPayload);
    addPlaceDots(scene);
    startTiles(scene);
    startModels(scene);
  });
}

// The clear sheet for the lights is as large as the map.
function sizeLights(scene) {
  const { width, height } = mapSize(scene);
  scene.lights.width = width;
  scene.lights.height = height;
  scene.pen.lineCap = "round";
}

// Everything around the map: its boxes, buttons and the watchers.
function startScene(root) {
  const find = (name) => root.querySelector("." + name);
  const scene = {
    root, stage: find("stage"), message: find("message"), counter: find("counter"),
    counterValue: find("counter-value"), noteBox: find("counter-note"),
    stopsBox: find("counter-stops"), spoken: find("spoken"),
    hoverCard: find("hover-card"), resetButton: find("reset"), pauseButton: find("pause"),
    replayButton: find("replay"),
    map: null, maplibre: null, ready: false, closed: false, payload: null, hubs: [],
    chosenHub: null, userMoved: false, measuring: false, glide: null, draw: null,
    tiles: "waiting", tileFailures: 0, tileClock: null, retryClock: null, introClock: null,
    models: null, modelDevice: null, readyModels: [], modelSize: 0,
    restClock: 0, routeClock: 0, driftTime: 0, driftWait: 0,
    lastTouch: performance.now() - REST_BEFORE_DRIFT_MS / 2, lastFrame: 0, frameRequest: null,
    onScreen: true, listeners: new AbortController(),
    reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)"),
  };
  connectControls(scene);
  showPauseButton(scene);
  const listen = { signal: scene.listeners.signal };
  document.addEventListener("visibilitychange", () => wake(scene), listen);
  scene.reducedMotion.addEventListener("change", () => {
    if (!scene.ready) return;
    if (scene.draw) finishDraw(scene);
    buildCounter(scene);
    showCost(scene);
    showLights(scene);
    wake(scene);
  }, listen);
  // The page fonts may arrive later and change the width of the names.
  document.fonts.addEventListener("loadingdone", () => { if (scene.ready) buildHubs(scene); }, listen);
  scene.screenWatcher = new IntersectionObserver((entries) => {
    scene.onScreen = entries[entries.length - 1].isIntersecting;
    wake(scene);
  }, { threshold: 0.2 });
  scene.screenWatcher.observe(scene.stage);
  let lastSize = "";
  scene.sizeWatcher = new ResizeObserver(() => {
    const { width, height } = mapSize(scene);
    const size = `${width} x ${height}`;
    if (!scene.ready || width === 0 || size === lastSize) return;
    lastSize = size;
    scene.map.resize();
    sizeLights(scene);
    if (!scene.userMoved && !scene.glide) setView(scene, homeView(scene));
    placeHubs(scene);
  });
  scene.sizeWatcher.observe(scene.stage);
  return scene;
}

// Runs when the 3D map leaves the page. Gives everything back: map.remove()
// stops MapLibre's workers, ends open downloads and frees the graphics memory.
function stopScene(scene) {
  scene.closed = true;
  scene.ready = false;
  if (scene.frameRequest !== null) cancelAnimationFrame(scene.frameRequest);
  clearTimeout(scene.tileClock);
  clearTimeout(scene.retryClock);
  clearTimeout(scene.introClock);
  scene.listeners.abort();
  scene.screenWatcher.disconnect();
  scene.sizeWatcher.disconnect();
  if (scene.map) scene.map.remove();                     // also ends the model layers
  // deck.gl keeps watching the screen's sharpness for a map that is gone,
  // which would hold every closed map in memory. This stops it.
  if (scene.modelDevice) scene.modelDevice.getDefaultCanvasContext().destroy();
  scene.modelDevice = null;
  scene.map = null;
  scene.root.map3dScene = null;
}

// Streamlit calls this when the map appears and again on every rerun that
// brings new data. The scene is kept on the component's root element, so a
// rerun updates the same map and the camera stays where it is.
export default function (component) {
  const root = component.parentElement;
  if (!root.map3dScene) root.map3dScene = startScene(root);
  const scene = root.map3dScene;
  scene.sendClick = (name) => component.setTriggerValue("clicked", name);
  scene.waitingPayload = component.data;

  const show = () => {
    if (scene.closed) return;
    if (scene.ready) return showPayload(scene, scene.waitingPayload);
    if (scene.map) return;                               // its style is still loading
    if (window.provisionLibrary.failed || !webglWorks()) {
      scene.message.textContent = "This browser cannot show the 3D map. "
        + "Please switch off 3D view above to use the 2D map.";
      return;
    }
    scene.message.hidden = true;
    createMap(scene, scene.waitingPayload);
  };
  const library = window.provisionLibrary;
  if (library && (library.maplibre || library.failed)) show();
  else window.addEventListener("provision-library-ready", show,
    { once: true, signal: scene.listeners.signal });
  return () => stopScene(scene);
}
