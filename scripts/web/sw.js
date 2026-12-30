// The stream maps' service worker (the user, 2026-11-24: "what would it take to make a version of this fully
// downloadable to mobile so it can be used when in the backcountry with no connection"). Its scope is the site's root
// (https://alexanderswann.github.io/streams/). It stores nothing by itself: a page's "Save for offline" (offline.js) puts
// an area's files, the shared libraries and USGS topo / terrain tiles into the caches below, and this worker answers
// from them:
//  - an area's files (<area>/...): with a connection, the site's (the network), saved or not; the saved copy where the
//    network doesn't give a saved file (no connection, an error, a page not answered within 3 s or its files within
//    10 s; a saved map's page is asked of the site itself, past the browser's HTTP cache: asked() below), a byte range
//    of it where the page asks for one (the vector tiles, part() below). The user, 2026-12-02: a
//    map saved on the test site went on running the page it was saved with after each deploy ("the test site is not
//    useful if it is behind the main site"), and the live site did the same to everyone with a saved map. A page and
//    its files are one set, the site's or the saved copy, never a mix (setOf() below). The saved copy stays as it was
//    saved until it is updated (offline.js: by itself when small, else a note over the map offers it);
//  - the libraries and icons every map shares (lib/..., icons/...): offline.js keeps them once per version
//    (<address>?offline-v=<hash>), and a page running a saved map's saved copy gets the version its saved record names;
//    any other page (online, a map not saved, the map of all areas) gets the site's copy, which it was made with, and a
//    saved one only with no connection (shared() below; the UI review, 2026-12-01, finding 18: one saved copy per
//    address ran last publish's libraries on every map). One exception, NET_CODE below: the export's code;
//    (One page goes from region to region without a page load: lib/streams/onemap.js. So the set is asked of the region
//    whose file it is, not of the page's address, and a region's page it fetches ("?one-map") counts as a page load;
//    the library that page names comes with "?one-map=<region>");
//  - the few files at the root (index.html, overview.pmtiles, offline.js, the manifest): from the network when it answers within 3 s (the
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
const VERSION = "2026-12-29a";   // shown on the no-connection page; change it to send this file out again as it is
const FILES = "streams-files-v1", TILES = "streams-tiles-v1", META = "streams-meta-v1";
const ROOT = new URL("./", self.location).href;
const TILE = /^https:\/\/(basemap\.nationalmap\.gov\/arcgis\/rest\/services\/(USGSTopo|USGSImageryOnly)\/MapServer\/tile\/|s3\.amazonaws\.com\/elevation-tiles-prod\/terrarium\/)/;
const SHARED = /^(lib|icons)\//;   // the files every map shares (weblib.py's "shared"), kept per version
// shared code that works only with a connection, on the site's own data files, which no saved copy holds ("Export for
// Gaia GPS / onX"): the site's copy wherever the network gives it, for a page running its saved copy too. The version a
// map was saved with asks for the files the site had then (2026-12-25: map3d_data.js, since then export_data.json)
const NET_CODE = /^lib\/streams\/export\.js$/;
let offline = false;   // a page found no network (offline.js): a tile that isn't saved gets a short try, not a long wait
// A saved file from the network: a page (a navigation) that starts to come within PAGE_MS, one of its files within
// FILE_MS (its page came from the network, so it waits longer before running on the saved copy); else the saved copy (in
// the backcountry a phone with a bar of signal and no data still says it is online)
const PAGE_MS = 3000, FILE_MS = 10000;
// The set a saved area's open pages run: "site" when the network gave the last page loaded, "saved" when it didn't or
// when one of its files found no network since (the rest of that page's load comes from the saved copy). So a page
// never mixes the saved copy's files with the site's newer ones: pmtiles reads a tile file's header and its tiles apart,
// and a page's code, data and libraries are one publish. Set at each page load, and kept in the meta cache (a worker
// started afresh, as browsers do after a minute idle, reads it there). None known is "saved", a guess: the page was
// answered by the worker before this one, which ran every saved map on its saved copy (the first load after this
// file's publish); offline.js then loads the page again, once, where the site's copy is newer and the network answers
const SETS = new Map(), GUESSED = new Set(), setKey = area => ROOT + "offline-meta/set/" + area;
async function setOf(area) {
  if (!SETS.has(area)) {
    let v = null;
    try { const r = await caches.match(setKey(area), {cacheName: META}); if (r) v = (await r.json()).set === "site" ? "site" : "saved"; }
    catch (e) { /* none kept */ }
    if (!SETS.has(area)) { SETS.set(area, v || "saved"); if (!v) GUESSED.add(area); }
  }
  return SETS.get(area);
}
function setTo(area, v) {
  SETS.set(area, v); GUESSED.delete(area);
  return caches.open(META).then(c => c.put(setKey(area), new Response(JSON.stringify({set: v, t: Date.now()}),
    {headers: {"Content-Type": "application/json"}}))).catch(() => {});
}
// the area a page of the site is in (<area>/...: null for the map of all areas, a worker's own script, another site)
const areaOf = url => {
  if (!url || !url.startsWith(ROOT)) return null;
  const p = url.slice(ROOT.length).split(/[?#]/)[0];
  return p.includes("/") && !SHARED.test(p) ? p.split("/")[0] : null;
};
// the region a page is in: as it said last (offline.js enter(): the one map goes on without a page load), else its address
const IN = new Map();
async function pageArea(clientId) {
  if (IN.has(clientId)) return IN.get(clientId);
  try { const c = clientId && await self.clients.get(clientId); return c ? areaOf(c.url) : null; } catch (e) { return null; }
}
const isSaved = area => caches.match(ROOT + "offline-meta/area/" + area, {cacheName: META}).then(r => !!r, () => false);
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
  if ("in" in d && e.source) IN.set(e.source.id, d.in || null);
  if ("test" in d) testUntil = d.test ? Math.min(+d.until || Date.now() + TEST_MS, Date.now() + TEST_MS) : 0;
  // offline.js asks which worker is in charge: this one reads the shared files per version (an older one doesn't
  // answer), and says which set the asking page's saved map runs ("site", "saved"; null: not a saved map's page) and
  // whether that is a guess (the worker before this one answered the page: setOf() above)
  if (d.ask === "worker" && e.ports && e.ports[0]) {
    const port = e.ports[0], area = d.area || areaOf(e.source && e.source.url);
    e.waitUntil((async () => {
      const set = area && await isSaved(area) ? await setOf(area) : null;
      port.postMessage({version: VERSION, shared: "per-version", set, guessed: !!(set && GUESSED.has(area))});
    })());
  }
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
  const rest = key.slice(ROOT.length);
  if (SHARED.test(rest)) return shared(req, key, clientId, u.searchParams.get("one-map"));
  const saved = await caches.match(key, {cacheName: FILES, ignoreVary: true});
  if (testOn() && await readTest()) return saved ? part(saved, req) : fallback(req);
  if (!rest.includes("/")) return rootFile(req, key, saved);
  const nav = req.mode === "navigate" || u.search === "?one-map", area = areaOf(key);
  if (!saved) {                       // not saved: the network (with none, a page gets the list of what is saved)
    if (nav && area) { SETS.set(area, "site"); GUESSED.delete(area); }
    try { return await ranged(req); } catch (err) { return fallback(req); }
  }
  // saved: the site's copy where the network gives it, else the saved copy; a page's files go with its page's set
  if (!nav && area && await setOf(area) === "saved") return part(saved, req);
  try {
    const net = await within(nav ? asked(req) : ranged(req), nav || !area ? PAGE_MS : FILE_MS);
    if (net.ok || net.type === "opaqueredirect") { if (nav && area) await setTo(area, "site"); return net; }
  } catch (err) { /* no network, or no answer in time */ }
  if (area) await setTo(area, "saved");
  return part(saved, req);
}
// the few files at the root (index.html, offline.js, the manifest): the network's within 3 s, the saved copy refreshed
// with it, else the saved copy
async function rootFile(req, key, saved) {
  try {
    if (!saved) return await ranged(req);
    const net = await within(fetch(req), 3000), tag = net.headers.get("etag");
    if (req.headers.has("range")) {             // the country's tiles: some of the file, so the saved copy is asked for whole
      if (tag && tag !== saved.headers.get("etag")) whole(key);
      if (net.status === 206) return net;
      return ranged(req);
    }
    if (net.ok && net.type === "basic" && !net.redirected && !(tag && tag === saved.headers.get("etag"))) {
      const body = await net.clone().blob(), h = new Headers(net.headers);
      h.delete("x-offline-hash");
      (await caches.open(FILES)).put(key, new Response(body, {status: 200, headers: h})).catch(() => {});
    }
    return net;
  } catch (err) {
    return saved ? part(saved, req) : fallback(req);
  }
}
const asking = new Set();
async function whole(key) {
  if (asking.has(key)) return;                  // once a worker's life
  asking.add(key);
  try {
    const r = await fetch(key, {cache: "no-cache"});
    if (r.status === 200) await (await caches.open(FILES)).put(key, new Response(await r.blob(), {status: 200, headers: r.headers}));
  } catch (e) { /* next time */ }
}

// A shared file (lib/..., icons/...). The page that asks: a saved map's page running its saved copy gets the version
// its area's saved record names (each saved area's record lists the hash of every file it was saved with), so it runs
// the libraries its saved pages were made with, whatever was saved or published since; any other page gets the site's
// copy, and a saved copy only where the network doesn't give it or in the offline test.
async function shared(req, key, clientId, of) {
  const files = await caches.open(FILES), area = of || await pageArea(clientId), want = area && await savedHash(area, key);
  const mine = want ? (await files.match(key + "?offline-v=" + want)) || (await legacy(files, key, want)) : null;
  if (testOn() && await readTest()) { const s = mine || await anySaved(files, key); return s ? part(s, req) : fallback(req); }
  if (mine && await setOf(area) === "saved" && !NET_CODE.test(key.slice(ROOT.length))) return part(mine, req);
  try {
    if (!mine) return await ranged(req);
    const net = await within(ranged(req), FILE_MS);
    if (net.ok) return net;
    await setTo(area, "saved");
    return part(mine, req);
  } catch (err) {
    if (mine) { await setTo(area, "saved"); return part(mine, req); }
    const s = await anySaved(files, key);
    return s ? part(s, req) : fallback(req);
  }
}
// the hash of <key> in the area's saved record (null: the area isn't saved, or its record doesn't list the file)
async function savedHash(area, key) {
  try {
    const r = await caches.match(ROOT + "offline-meta/area/" + area, {cacheName: META});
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
// A saved map's page asked of the site itself, past the browser's HTTP cache ("no-cache": the browser asks with its
// copy's ETag, and the site answers 304, no page sent again, where that copy is current). Pages lets a browser keep a
// page 10 minutes without asking, and in that time the HTTP cache answered for the site: with no connection right
// after a visit the page was the site's, not the saved copy (the test site, 2026-12-03: airplane mode), and online a
// publish showed only once those 10 minutes were up. From the address: a navigation's own request can't be given other
// options in every browser; "manual", as a navigation's own, hands a redirect back to the browser.
const asked = req => fetch(req.url.split("#")[0], {cache: "no-cache", credentials: "same-origin", redirect: req.mode === "navigate" ? "manual" : "follow"});

// A saved file asked for by a byte range (the maps' vector tiles, map.pmtiles and detail.pmtiles: lib/streams/
// map_tiles.js reads them a few KB at a time) gets those bytes, as the site would send them (206); the whole file
// otherwise. Its ETag is the hash it was saved with where the site's isn't kept, so pmtiles, which reads a file's header
// and its tiles apart, tells the saved copy from the site's should a page's reads ever go from one to the other (it
// then reads the header again).
async function part(saved, req) {
  const m = /^bytes=(\d+)-(\d*)$/.exec(req.headers.get("range") || "");
  if (!m) return saved;
  const blob = await saved.blob(), a = +m[1], b = Math.min(m[2] === "" ? blob.size - 1 : +m[2], blob.size - 1);
  if (a > b) return new Response(null, {status: 416, headers: {"Content-Range": `bytes */${blob.size}`}});
  const h = new Headers({"Content-Type": saved.headers.get("content-type") || "application/octet-stream",
                         "Content-Range": `bytes ${a}-${b}/${blob.size}`, "Content-Length": String(b - a + 1),
                         "Accept-Ranges": "bytes"});
  const hash = saved.headers.get("x-offline-hash"), tag = saved.headers.get("etag") || (hash && `"offline-${hash}"`);
  if (tag) h.set("ETag", tag);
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
