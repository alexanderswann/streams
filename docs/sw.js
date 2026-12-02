// The stream maps' service worker (the user, 2026-11-24: "what would it take to make a version of this fully
// downloadable to mobile so it can be used when in the backcountry with no connection"). Its scope is the site's root
// (https://alexanderswann.github.io/streams/). It stores nothing by itself: a page's "Save for offline" (offline.js) puts
// an area's files, the shared libraries and USGS topo / terrain tiles into the caches below, and this worker answers
// from them:
//  - an area's files (<area>/...): the saved copy where there is one (a byte range of it where the page asks for one:
//    the vector tiles, part() below). A saved area's pages, data and libraries are one set, kept as saved until the
//    user updates them (the offline panel says when the site has changed); unsaved files come from the network;
//  - the libraries and icons every map shares (lib/..., icons/...): offline.js keeps them once per version
//    (<address>?offline-v=<hash>), and a saved map's page gets the version its saved record names; any other page (a
//    map not saved, the map of all areas) gets the site's copy, which it was made with, and a saved one only with no
//    connection (shared() below; the UI review, 2026-12-01, finding 18: one saved copy per address ran last publish's
//    libraries on every map);
//  - the few files at the root (index.html, offline.js, the manifest): from the network when it answers within 3 s (the
//    saved copy refreshed with it), else the saved copy, so the map of all areas and the offline code stay current;
//  - USGS topo, USGS imagery and AWS terrain tiles: the saved tile where there is one, else the network;
//  - anything else (Esri and OpenTopoMap tiles, other sites) is not touched: their terms don't allow keeping tiles.
// With no network and no saved copy, a page of the site gets a short page that lists the saved areas.
// A request with "offline-save" in its query goes to the network whatever is saved (offline.js, saving or updating),
// and so do the offline.json lists (the areas' and the root's: compared with the saved copy's) and this file.
// Replacing it (README, "Offline, as an app"): any change to this file reaches every phone at its next page load with
// a connection (offline.js registers it with updateViaCache "none", so the browser asks the site for it each time, past
// its HTTP cache), and skipWaiting / clients.claim below put the new worker in charge at once, open pages included.
// web/sw-passthrough.js, published in its place, is the kill switch: a worker that answers nothing.
const VERSION = "2026-12-02b";   // shown on the no-connection page; change it to send this file out again as it is
const FILES = "streams-files-v1", TILES = "streams-tiles-v1", META = "streams-meta-v1";
const ROOT = new URL("./", self.location).href;
const TILE = /^https:\/\/(basemap\.nationalmap\.gov\/arcgis\/rest\/services\/(USGSTopo|USGSImageryOnly)\/MapServer\/tile\/|s3\.amazonaws\.com\/elevation-tiles-prod\/terrarium\/)/;
const SHARED = /^(lib|icons)\//;   // the files every map shares (weblib.py's "shared"), kept per version
let offline = false;   // a page found no network (offline.js): a tile that isn't saved gets a short try, not a long wait
// the offline test (?offline-test in a page's address, "Test offline now": offline.js) until this time: no network for
// this site. It ends by itself 15 minutes after it starts (offline.js's TEST_MS; the UI review, 2026-12-01, finding
// 19: a test left on looked like a phone with no signal); the switch in the meta cache is {until: <time>}, and one past
// its time, or written before 2026-12-02 with none, is dropped
const TEST_MS = 15 * 60e3, TESTKEY = ROOT + "offline-meta/test";
let testUntil = 0;
const testOn = () => Date.now() < testUntil;
const readTest = () => caches.open(META).then(async c => {
  const r = await c.match(TESTKEY);
  let until = 0;
  if (r) { try { until = +(await r.json()).until || 0; } catch (e) { until = 0; } }
  if (r && until <= Date.now()) await c.delete(TESTKEY);
  testUntil = until > Date.now() ? until : 0;
  return testOn();
}).catch(() => testOn());
const ready = readTest();
// before failing a request for the test, the switch is read again: the page turns it off in the cache first, and its
// message can come after its next request
const offTest = req => readTest().then(t => t ? Response.error() : fetch(req));

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("message", e => {
  const d = e.data || {};
  if ("offline" in d) offline = !!d.offline;
  if ("test" in d) testUntil = d.test ? Math.min(+d.until || Date.now() + TEST_MS, Date.now() + TEST_MS) : 0;
  // offline.js asks which worker is in charge: this one reads the shared files per version (an older one doesn't answer)
  if (d.ask === "worker" && e.ports && e.ports[0]) e.ports[0].postMessage({version: VERSION, shared: "per-version"});
});

self.addEventListener("fetch", e => {
  const req = e.request, url = req.url;
  if (req.method !== "GET") return;
  // ?offline-test=0 ends the offline test whatever page it is on (offline.js's "Done"; a page that isn't saved too)
  if (url.startsWith(ROOT) && /[?&]offline-test=0(&|$)/.test(url)) {
    testUntil = 0;
    e.waitUntil(caches.open(META).then(c => c.delete(TESTKEY)).catch(() => {}));
  }
  if (url.startsWith(ROOT)) {
    const u = new URL(url);
    if (u.search.includes("offline-save") || u.pathname.endsWith("/offline.json") || url === ROOT + "sw.js") {
      if (testOn()) e.respondWith(offTest(req));
      return;
    }
    e.respondWith(siteFile(req, u, e.clientId));
  } else if (TILE.test(url)) e.respondWith(tile(req));
  else if (testOn()) e.respondWith(offTest(req));
});

const within = (p, ms) => new Promise((ok, no) => { const t = setTimeout(() => no(new Error("timeout")), ms);
  p.then(v => { clearTimeout(t); ok(v); }, err => { clearTimeout(t); no(err); }); });

async function siteFile(req, u, clientId) {
  await ready;
  const key = u.origin + u.pathname + (u.pathname.endsWith("/") ? "index.html" : "");
  if (SHARED.test(key.slice(ROOT.length))) return shared(req, key, clientId);
  const saved = await caches.match(key, {cacheName: FILES, ignoreVary: true});
  const top = !key.slice(ROOT.length).includes("/");
  if (saved && !top) return part(saved, req);
  if (testOn() && await readTest()) return saved ? part(saved, req) : fallback(req);
  try {
    if (!saved) return await ranged(req);
    const net = await within(fetch(req), 3000), tag = net.headers.get("etag");
    if (net.ok && net.type === "basic" && !net.redirected && !(tag && tag === saved.headers.get("etag"))) {
      const body = await net.clone().blob(), h = new Headers(net.headers);
      h.delete("x-offline-hash");
      (await caches.open(FILES)).put(key, new Response(body, {status: 200, headers: h})).catch(() => {});
    }
    return net;
  } catch (err) {
    return saved || fallback(req);
  }
}

// A shared file (lib/..., icons/...). The page that asks: a saved map's page gets the version its area's saved record
// names (each saved area's record lists the hash of every file it was saved with), so it runs the libraries its saved
// pages were made with, whatever was saved or published since; any other page gets the site's copy, and a saved copy
// only with no connection or in the offline test.
async function shared(req, key, clientId) {
  const files = await caches.open(FILES), want = await pageWants(key, clientId);
  if (want) {
    const hit = (await files.match(key + "?offline-v=" + want)) || (await legacy(files, key, want));
    if (hit) return part(hit, req);
  }
  if (testOn() && await readTest()) { const s = await anySaved(files, key); return s ? part(s, req) : fallback(req); }
  try {
    return await ranged(req);
  } catch (err) {
    const s = await anySaved(files, key);
    return s ? part(s, req) : fallback(req);
  }
}
// the hash of <key> in the saved record of the area whose page asks (null: not an area's page, or not saved)
async function pageWants(key, clientId) {
  try {
    const c = clientId && await self.clients.get(clientId);
    if (!c || !c.url.startsWith(ROOT)) return null;
    const p = c.url.slice(ROOT.length).split(/[?#]/)[0];
    if (!p.includes("/") || SHARED.test(p)) return null;
    const r = await caches.match(ROOT + "offline-meta/area/" + p.split("/")[0], {cacheName: META});
    return r ? ((await r.json()).files || {})[key] || null : null;
  } catch (e) { return null; }
}
// a save made before 2026-12-02 kept a shared file at its plain address (offline.js moves it to its version's at the
// next page with offline.js): it serves where its hash is the one asked for
async function legacy(files, key, want) {
  const r = await files.match(key);
  return r && r.headers.get("x-offline-hash") === want ? r : null;
}
// with no connection, for a page that isn't a saved map's (the map of all areas, the no-connection page): the version
// of the area saved last, else any saved version
async function anySaved(files, key) {
  const m = await caches.open(META), recs = [];
  for (const k of await m.keys()) {
    if (!k.url.startsWith(ROOT + "offline-meta/area/")) continue;
    try { const a = await (await m.match(k)).json(); if (a.files && a.files[key]) recs.push(a); } catch (e) { /* being written */ }
  }
  recs.sort((a, b) => String(b.saved).localeCompare(String(a.saved)));
  for (const a of recs) { const r = await files.match(key + "?offline-v=" + a.files[key]); if (r) return r; }
  for (const k of await files.keys()) if (k.url.startsWith(key + "?offline-v=")) return files.match(k);
  return (await files.match(key)) || null;
}

// A file of the site from the network. A byte range (an area's tile files where they aren't saved: map.pmtiles,
// detail.pmtiles...) must come back as that range (206): pmtiles refuses a whole file ("Server returned no
// content-length header or content-length exceeding request"). Every publish gives every file on the site a new ETag
// (Pages' ETag is the file's time and size), and a browser holding parts of the old file in its HTTP cache asks for a
// part it lacks "If-Range" the old ETag; the site then sends the whole new file (200), which Chrome hands on as the
// answer to the range (2026-12-02: the first load after the publish of 39cd2ca drew few creeks, a reload all). Such an
// answer is dropped unread and the range asked again past the HTTP cache.
async function ranged(req) {
  const r = await fetch(req);
  if (r.status !== 200 || !req.headers.has("range")) return r;
  if (r.body) r.body.cancel().catch(() => {});
  return fetch(req, {cache: "no-store"});
}

// A saved file asked for by a byte range (the maps' vector tiles, map.pmtiles and detail.pmtiles: lib/streams/
// map_tiles.js reads them a few KB at a time) gets those bytes, as the site would send them (206); the whole file
// otherwise.
async function part(saved, req) {
  const m = /^bytes=(\d+)-(\d*)$/.exec(req.headers.get("range") || "");
  if (!m) return saved;
  const blob = await saved.blob(), a = +m[1], b = Math.min(m[2] === "" ? blob.size - 1 : +m[2], blob.size - 1);
  if (a > b) return new Response(null, {status: 416, headers: {"Content-Range": `bytes */${blob.size}`}});
  const h = new Headers({"Content-Type": saved.headers.get("content-type") || "application/octet-stream",
                         "Content-Range": `bytes ${a}-${b}/${blob.size}`, "Content-Length": String(b - a + 1),
                         "Accept-Ranges": "bytes"});
  if (saved.headers.get("etag")) h.set("ETag", saved.headers.get("etag"));
  return new Response(blob.slice(a, b + 1), {status: 206, headers: h});
}

async function tile(req) {
  await ready;
  const hit = await caches.match(req.url, {cacheName: TILES, ignoreVary: true});
  if (hit) return hit;
  if (testOn() && await readTest()) return Response.error();
  return offline ? within(fetch(req), 2500) : fetch(req);
}

const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));

async function fallback(req) {
  if (req.mode !== "navigate") return Response.error();
  const m = await caches.open(META), areas = [];
  for (const k of await m.keys()) {
    if (!k.url.startsWith(ROOT + "offline-meta/area/")) continue;
    try { areas.push(await (await m.match(k)).json()); } catch (e) { /* a record being written */ }
  }
  areas.sort((a, b) => String(a.label).localeCompare(String(b.label)));
  const day = s => new Date(s).toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"});
  const list = areas.length ? "<p>Saved on this phone:</p><ul>" + areas.map(a =>
    `<li><a href="${ROOT}${esc(a.area)}/stream_map.html">${esc(a.label || a.area)}</a> · <a href="${ROOT}${esc(a.area)}/stream_map_3d.html">3D</a>` +
    ` · <a href="${ROOT}${esc(a.area)}/profiles.html">profiles</a> <small>(saved ${esc(day(a.saved))})</small></li>`).join("") + "</ul>"
    : "<p>No area is saved on this phone yet. With a connection, open an area's map, then the menu (☰, top left) " +
      "and <b>Save for offline</b>.</p>";
  // in the offline test this page says so, with its end and a way out (the test answers as with no connection)
  const t = testOn(), until = t ? new Date(testUntil).toLocaleTimeString("en-US", {hour: "numeric", minute: "2-digit"}) : "";
  const test = t ? `<p class="t">The offline test is on: this site acts as if there's no connection until ${esc(until)}. ` +
    `<a href="${ROOT}?offline-test=0">End the test</a></p>` : "";
  return new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" ` +
    `content="width=device-width, initial-scale=1"><title>Offline · Stream maps</title><style>body{font:15px/1.5 ` +
    `system-ui,-apple-system,sans-serif;margin:0;padding:24px 18px;color:#1d1d1f}h1{font-size:19px;margin:0 0 8px}` +
    `a{color:#1864ab;font-weight:600}li{margin:8px 0}small{color:#6b7280}.t{background:#fff4e6;color:#5c3d0e;` +
    `border:1px solid #f59f00;border-radius:10px;padding:8px 12px}.t a{color:#c2410c;display:inline-block;padding:6px 0}` +
    `</style></head><body><h1>${t ? "Offline test" : "No connection"}</h1>${test}` +
    `<p>This page isn't saved for offline use.</p>${list}<p><a href="${ROOT}">Map of all areas</a></p>` +
    `<p><small>web app ${VERSION}</small></p></body></html>`,
    {status: 200, headers: {"Content-Type": "text/html; charset=utf-8"}});
}
