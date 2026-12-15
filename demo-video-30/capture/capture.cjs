const { chromium } = require("playwright");
const { spawn } = require("child_process");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// Browser state is local to one recording group. The overlay draws only a cursor and click rings.
let browser, page;
const W = 1536,
  H = 768,
  S = 1.25;
async function init() {
  browser = await chromium.launch({
    headless: false,
    args: [
      "--force-device-scale-factor=1.25",
      "--enable-unsafe-swiftshader",
      "--window-size=1990,1280",
      "--window-position=0,0",
      "--disable-infobars",
      "--no-first-run",
      "--disable-session-crashed-bubble",
      "--ozone-platform=x11",
      "--disable-dev-shm-usage",
    ],
  });
  page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: S });
  page.setDefaultTimeout(5000);
  page.on("pageerror", (e) => console.log("error", e.message.substring(0, 180)));
  await page.goto("http://127.0.0.1:" + (process.env.PORT || 8866) + "/");
  await page.getByText("3D view", { exact: true }).first().waitFor({ timeout: 18000 });
  if (!first(1)) await sleep(6200);
}
async function snap(id) {
  await page.screenshot({ path: "out/" + id + ".png" });
  console.log(
    id,
    await page.evaluate(() => [
      window.outerWidth,
      window.outerHeight,
      window.innerWidth,
      window.innerHeight,
      window.screenX,
      window.screenY,
    ]),
  );
}
const first = (n) => n >= +(process.argv[2] || 1) && n <= +(process.argv[3] || 15);
const txt = (s) => page.getByText(s, { exact: true }).first();
const part = (s) => page.getByText(s).first();
const inp = (s) => page.locator('input[aria-label="' + s + '"]').first();
const marker = (i) => page.frames()[1].locator(".leaflet-marker-icon").nth(i);
let recorder,
  startTime,
  scene,
  px = 1370,
  py = 666;
// At 125% display scaling, Chrome content begins 109 pixels below its top edge.
async function record(n) {
  scene = String(n).padStart(2, "0");
  console.log("scene", scene);
  recorder = spawn(
    "ffmpeg",
    [
      "-nostdin",
      "-hide_banner",
      "-loglevel",
      "error",
      "-y",
      "-f",
      "x11grab",
      "-framerate",
      "60",
      "-video_size",
      "1920x960",
      "-draw_mouse",
      "0",
      "-i",
      process.env.DISPLAY + "+0,109",
      "-an",
      "-c:v",
      "libx264",
      "-threads",
      "6",
      "-pix_fmt",
      "yuv420p",
      "-preset",
      "ultrafast",
      "-crf",
      "15",
      "-movflags",
      "faststart",
      "out/" + scene + ".mp4",
    ],
    { stdio: "inherit" },
  );
  startTime = Date.now() + 100;
}
async function cue(seconds) {
  const delta = startTime + 1000 * seconds - Date.now();
  if (delta < -600) console.log("late", seconds, Math.round(-delta));
  if (delta > 0) await sleep(delta);
}
async function stop(seconds) {
  if (!recorder) return;
  if (seconds) await cue(seconds);
  let done = new Promise((r) => recorder.once("close", r));
  recorder.kill("SIGINT");
  await done;
  recorder = null;
}
async function overlay() {
  await page.evaluate(
    ([x, y]) => {
      const cursor = document.createElement("div");
      cursor.id = "demo-pointer";
      cursor.style.cssText =
        "position:fixed;left:0;top:0;z-index:2147483600;pointer-events:none;filter:drop-shadow(0 2px 2px #18332977);will-change:transform;transform:translate(" +
        x +
        "px," +
        y +
        "px)";
      cursor.innerHTML =
        '<svg width="24" height="30" viewBox="0 0 24 30"><path d="M1 1 L2 23 L8 18 L13 28 L18 25 L13 16 L21 16 Z" fill="#152a21" stroke="#fff" stroke-width="1.65" stroke-linejoin="round"/></svg>';
      document.body.append(cursor);
    },
    [px, py],
  );
}
async function pos(l, fx = 0.5, fy = 0.5) {
  const b = await l.boundingBox();
  if (!b) throw Error("Hidden " + l);
  return [b.x + fx * b.width, b.y + fy * b.height];
}
async function move(x, y, d = 760) {
  if (x < 0 || x > W || y < 0 || y > H) throw Error("pointer out of range " + x + "," + y);
  const dx = x - px,
    dy = y - py;
  let t0 = Date.now();
  while (true) {
    const t = Math.min((Date.now() - t0) / d, 1),
      s = t * t * (3 - 2 * t);
    const a = px + s * dx + dy * 0.047 * Math.sin(s * Math.PI),
      b = py + s * dy - dx * 0.047 * Math.sin(s * Math.PI);
    await Promise.all([
      page.mouse.move(a, b),
      page.evaluate(
        ([a, b]) =>
          (document.getElementById("demo-pointer").style.transform =
            "translate(" + a + "px," + b + "px)"),
        [a, b],
      ),
    ]);
    if (t === 1) break;
    await sleep(9);
  }
  px = x;
  py = y;
}
async function point(l, d, fx, fy) {
  await move(...(await pos(l, fx, fy)), d);
}
async function press(count = 1) {
  await sleep(100);
  await page.evaluate(
    ([x, y]) => {
      const ring = document.createElement("div");
      ring.style.cssText =
        "position:fixed;top:" +
        (y - 17) +
        "px;left:" +
        (x - 17) +
        "px;z-index:2147483599;pointer-events:none;border:2px solid #1c7950;border-radius:50%;width:34px;height:34px;background:#70e49d33";
      document.body.append(ring);
      ring.animate(
        [
          { transform: "scale(.35)", opacity: 1 },
          { transform: "scale(1.6)", opacity: 0 },
        ],
        { duration: 490 },
      ).onfinish = () => ring.remove();
    },
    [px, py],
  );
  await page.mouse.click(px, py, { clickCount: count, delay: 65 });
}
async function click(l, wait = 690, d = 710) {
  await point(l, d);
  await press();
  await sleep(wait);
}
async function scroll(l, y = 90) {
  let dy = l ? (await l.boundingBox()).y - y : -9999;
  await page.evaluate(
    (dy) => document.querySelector('[data-testid="stMain"]').scrollBy({ top: dy, behavior: "smooth" }),
    dy,
  );
  await sleep(1090);
}
async function select(key, option) {
  await click(inp(key), 400);
  await click(page.getByRole("option").filter({ hasText: option }).first(), 810, 560);
}
async function search() {
  await click(inp("Find a hub"), 300);
  await page.keyboard.type("Davao", { delay: 205 });
  await sleep(550);
  await click(page.getByRole("option").filter({ hasText: "Davao Main Supply" }).first(), 1300);
}
async function tour() {
  if (first(1)) {
    await record(1);
    await cue(6);
    await overlay();
    await cue(8);
    await point(marker(0), 1210);
    await cue(11);
    await point(marker(6), 1100);
    await cue(14);
    await point(marker(3), 1200);
    await cue(18);
    await move(1326, 592, 1200);
    await stop(20);
  } else await overlay();
  if (first(2)) {
    await record(2);
    await cue(1);
    await click(marker(3), 2900, 1120);
    if (await page.frames()[1].locator(".leaflet-popup-close-button").count())
      await click(page.frames()[1].locator(".leaflet-popup-close-button").first(), 520);
    await cue(6);
    await point(marker(1), 1200);
    await cue(10);
    await point(marker(0), 1120);
    await cue(13);
    await point(marker(6), 850);
    await cue(15);
    await point(marker(3), 1250);
    await cue(18);
    await scroll(inp("Supplier"), 266);
    await cue(20);
    await point(txt("Recommend truck"), 1100);
    await cue(22);
    await point(txt("Tolls & fees"), 1100);
    await stop(25);
    await scroll();
  }
  if (first(3)) {
    await record(3);
    for (const [time, i] of [
      [1, 0],
      [3, 3],
      [5, 8],
      [7, 11],
      [10, 2],
      [13, 7],
    ]) {
      await cue(time);
      await point(marker(i), 960);
    }
    await cue(15);
    const a = await pos(marker(7)),
      b = await pos(marker(2));
    await move((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 1100);
    await cue(19);
    await move(150, 617, 1600);
    await cue(24);
    await point(marker(0), 1440);
    await cue(27);
    await point(marker(6), 900);
    await stop(30);
  }
  if (first(4)) {
    await record(4);
    await cue(0.6);
    await point(inp("Find a hub"), 1200);
    await cue(4.5);
    await search();
    await cue(14);
    await move(762, 485, 1000);
    await press();
    await sleep(2100);
    await snap("detail");
    await cue(20);
    await scroll(inp("Supplier"), 290);
    await point(inp("Supplier"));
    await cue(24);
    await point(inp("Depot"), 1000);
    await cue(28);
    await point(inp("Destination"), 1100);
    await cue(31);
    await scroll();
    await cue(33);
    await click(txt("Contracted network"), 1500);
    await point(txt("My route"));
    await click(txt("All corridors"));
    await stop(40);
  }
}
async function main() {
  await init();
  await tour();
  await planning();
  await rates();
}
if (require.main === module)
  main()
    .catch(async (e) => {
      console.error(e);
      if (page) await snap("failure");
      process.exitCode = 1;
    })
    .finally(async () => {
      await stop();
      if (browser) await browser.close();
    });
const map = (s) => page.locator(".map3d " + s).first();
const hub = (i) => page.locator(".map3d .hub").nth(i);
const results = () => txt("Total cost");
async function use3d() {
  await scroll();
  if (!(await inp("3D view").isChecked())) await click(txt("3D view"), 2800);
  await map(".reset").waitFor();
}
async function planning() {
  if (first(5)) {
    await record(5);
    await use3d();
    await cue(4.2);
    await point(hub(0), 920);
    await cue(7);
    await point(hub(8), 880);
    await cue(10);
    await move(692, 480);
    await page.mouse.down({ button: "right" });
    await move(835, 460, 1180);
    await page.mouse.up({ button: "right" });
    await cue(13);
    await click(hub(0), 2800);
    await snap("city");
    await cue(18);
    await click(map(".pause"), 1400);
    await cue(23);
    await click(map(".reset"), 1900);
    await cue(27);
    await click(map(".pause"));
    await move(1430, 670);
    await stop(30);
  }
  if (first(6)) {
    if (!first(5)) await use3d();
    await record(6);
    await cue(1);
    await scroll(inp("Supplier"), 169);
    await cue(3);
    await point(inp("Destination"));
    await cue(6);
    await select("Supplier", "Davao Main Supply");
    await cue(10);
    await click(inp("Depot"), 720);
    await page.keyboard.press("Escape");
    await cue(13);
    await click(page.locator("[data-testid=stRadio]").getByText("Branch", { exact: true }), 350);
    await select("Destination", "Butuan Branch");
    await cue(17);
    await click(inp("Tons"), 300);
    await page.keyboard.press("Control+a");
    await page.keyboard.type("20", { delay: 220 });
    await page.keyboard.press("Enter");
    await cue(20);
    await select("Truck type", "10-wheeler");
    await cue(23);
    await point(inp("Diesel price (₱ per liter)"));
    await cue(26);
    await scroll(txt("Trucks"), 150);
    await cue(28);
    await point(part("Rates are estimates"), 1130);
    await cue(31.8);
    await click(txt("Generate plan"), 80, 1200);
    await scroll();
    await stop(35);
  }
  if (first(7)) {
    if (!first(6)) await generate(true);
    await record(7);
    await click(map(".replay"), 2400, 300);
    await cue(5);
    await press();
    await cue(8);
    await move(1340, 642, 1210);
    await cue(11);
    await point(hub(0), 1100);
    await cue(16);
    await point(hub(6), 1230);
    await cue(20);
    await point(hub(3), 1290);
    await cue(24);
    await move(1280, 350, 1260);
    await cue(28);
    await click(map(".reset"), 1600);
    await cue(32);
    await click(map(".replay"), 3900);
    await snap("route");
    await stop(40);
  }
  if (first(8)) {
    if (!first(7) && !first(6)) await generate(true);
    await record(8);
    await scroll(results(), 189);
    if ((await results().boundingBox()).y > 235) await scroll(results(), 189);
    await cue(3);
    await move(555, 149, 1120);
    await snap("calc");
    await cue(7);
    await point(txt("Trips × days"), 1250);
    await cue(12);
    await point(results(), 1160);
    await cue(17);
    await point(txt("Cost breakdown"), 1060);
    await cue(19);
    await move(1220, 320, 2620);
    await cue(23);
    await move(415, 413, 1480);
    await cue(29);
    await scroll(txt("Route legs"), 365);
    await point(txt("Route legs"), 810);
    await cue(32);
    await move(1208, 510, 1950);
    await stop(35);
  }
  if (first(9)) {
    if (!first(8)) {
      await generate(true);
      await scroll(txt("Route legs"), 365);
    }
    await record(9);
    await scroll(txt("Recommend truck"), 109);
    await cue(2);
    await click(txt("Recommend truck"));
    await cue(4);
    await click(txt("Generate plan"));
    await cue(6);
    await scroll(txt("Use this truck"), 365);
    await snap("rec");
    await cue(9);
    await point(page.locator(".pv-rec-truck").first(), 900);
    await cue(11);
    await point(page.locator(".pv-rec-truck").last(), 970);
    await cue(15);
    await point(page.locator(".pv-rec-truck").first(), 1030);
    await cue(18);
    await move(650, 372, 1340);
    await cue(23);
    await click(txt("Use this truck"), 1540, 1160);
    await cue(27);
    await move(952, 187, 1130);
    await cue(31);
    await click(txt("Use it"), 1500, 920);
    await snap("tip");
    await stop(35);
  }
}
async function generate(three = false) {
  if (three) await use3d();
  await scroll(txt("Generate plan"), 480);
  await click(txt("Generate plan"));
  await results().waitFor();
  if (three) {
    await scroll();
    await sleep(2000);
  }
}

module.exports = {
  init,
  getPage: () => page,
  close: async () => browser.close(),
  first,
  record,
  stop,
  overlay,
  cue,
  snap,
  point,
  move,
  click,
  scroll,
  txt,
  part,
  inp,
  search,
  sleep,
  map,
  use3d,
  generate,
  select,
};
// Streamlit data editors draw their grid on a canvas. Type through real double-clicks.
async function editCell(x, row, value) {
  const b = await page
    .locator("canvas:visible")
    .filter({})
    .evaluateAll((ns) =>
      ns
        .map((n) => n.getBoundingClientRect())
        .find((r) => r.width > 1100 && r.height > 80 && r.y > 0 && r.y < 700),
    );
  if (!b) throw Error("Table not in frame");
  await move(x, b.y + 52 + row * 35, 560);
  await press(2);
  await sleep(225);
  await page.keyboard.press("Control+a");
  await page.keyboard.type(value, { delay: 92 });
  await page.keyboard.press("Enter");
  await sleep(535);
}
async function choose(key, option) {
  await click(inp(key), 130, 420);
  await click(page.getByRole("option").filter({ hasText: option }).first(), 440, 405);
}
async function rates() {
  if (!first(10) && !first(11)) return;
  await use3d();
  if (first(10)) {
    await scroll(inp("Supplier"), 135);
    await choose("Truck type", "Trailer");
    await record(10);
    await cue(0.4);
    await choose("Truck type", "10-wheeler");
    await cue(2.5);
    await scroll(txt("Trucks"), 136);
    await cue(4);
    await point(txt("Trucks"));
    await cue(5.5);
    await editCell(415, 1, "0");
    await snap("invalid");
    if (!(await page.getByRole("button", { name: "Generate plan" }).isDisabled()))
      throw Error("Expected invalid entry");
    await cue(9);
    await editCell(415, 1, "15");
    await cue(12);
    await click(txt("Crew pay"));
    await cue(15);
    await click(txt("Maintenance"));
    await cue(17.5);
    await click(txt("Tolls & fees"), 330);
    await click(inp("Filter corridors"), 180, 515);
    await page.keyboard.type("Tagum", { delay: 120 });
    await page.keyboard.press("Enter");
    await sleep(890);
    await cue(21.7);
    await editCell(855, 2, "100000");
    await snap("feeEdited");
    await cue(25.7);
    await click(txt("Generate plan"), 190, 800);
    await scroll();
    await cue(30);
    await snap("detour");
    await part("465.0 km").first().waitFor();
    await cue(32);
    await click(map(".replay"), 2550);
    await cue(36);
    await move(1190, 559, 980);
    await cue(40.4);
    await scroll(txt("Reset tables"), 566);
    await cue(42);
    await click(txt("Reset tables"));
    await stop(45);
  }
  if (first(11)) {
    await record(11);
    await scroll(inp("Supplier"), 135);
    await cue(2);
    await point(inp("Supplier"), 720);
    await cue(4.6);
    await choose("Depot", "Valencia Depot");
    await cue(7);
    await click(
      page.locator("[data-testid=stRadio]").getByText("Project site", { exact: true }),
      690,
      600,
    );
    await choose("Destination", "Surigao Project Site");
    await scroll(txt("Generate plan"), 488);
    await cue(11.8);
    await click(txt("Generate plan"), 175);
    await scroll();
    await cue(16);
    await snap("via");
    await move(1165, 568, 1120);
    await stop(20);
  }
}
