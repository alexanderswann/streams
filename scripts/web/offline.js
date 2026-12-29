// The stream maps without a connection (the user, 2026-11-24: "what would it take to make a version of this fully
// downloadable to mobile so it can be used when in the backcountry with no connection"). Every page of the site loads
// this file from the site's root (06_map.py, 13_overview.py, profiles.html); sw.js, beside it, answers from what it
// saves. It
//  - registers the service worker (sw.js) and the web app (manifest.webmanifest: Add to Home Screen);
//  - adds "Offline use" to an area map's layer panel (2D and 3D): Save this area (both maps, their data, the creek
//    profiles, the terrain shading and the libraries the pages use; the size first, a progress bar while saving, then
//    "saved on <date>", and "update available" once the site's copy differs: each area's offline.json, written at
//    publish (weblib.py), lists its files with a hash, and its version is a hash of them all). With a connection the
//    pages run the site's copy all the same (sw.js); the saved one is for no connection, so it updates by itself where
//    the update is small (or on Wi-Fi, where the browser says so), and else a note over the map offers it with its
//    size (the user, 2026-12-02: a saved map ran the page it was saved with after each publish); and the USGS topo base map
//    for the whole area to zoom 13 or lower, or for the view on the screen to zoom 16, with the AWS terrain tiles the 3D
//    map needs at a low zoom (the sizes shown first; whole areas at zoom 15 or more are not offered: about 150 MB for
//    NE Connecticut and 1.4 GB for LA). USGS topo is public domain; Esri's and OpenTopoMap's tiles are never kept, as
//    their terms don't allow it;
//  - with no connection (the browser says so, or a quick request to Esri's tile server fails), switches the maps to the
//    saved topo with our own terrain shading, greys out the Esri and OpenTopoMap layers until the connection is back, and
//    shows a coarser saved tile, enlarged, where the zoom on the screen isn't saved;
//  - in the Home Screen app, opens the site's own links in the app (a link that opens a new tab would leave it).
// The "my location" button (map_phone.js; MapLibre's on the 3D map) reads the phone's GPS and needs no network.
// ?offline-test in a page's address, and "Test offline now", make the site behave as with no connection: the worker
// answers only from what is saved. The test ends by itself after 15 minutes (TEST_MS), at ?offline-test=0, or with "End
// test" on the bar every page shows while it is on (a test left on looked like a phone with no signal: the UI review,
// 2026-12-01, finding 19).
(function () {
  "use strict";
  if (window.StreamsOffline) return;
  const ME = document.currentScript && document.currentScript.src;
  const ROOT = ME ? ME.replace(/offline\.js([?#].*)?$/, "") : new URL("../", location.href).href;
  const FILES = "streams-files-v1", TILES = "streams-tiles-v1", META = "streams-meta-v1", STAGE = "streams-stage-v1";
  const HTTP = /^https?:$/.test(location.protocol);
  const CAN = HTTP && "serviceWorker" in navigator && "caches" in window && !!(window.crypto && crypto.subtle);
  const TOPO = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}";
  const DEM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
  const PROBE = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/0/0/0";
  // average bytes per tile by zoom, from 330 USGS topo and 160 terrain tiles sampled over six areas (2026-11-24)
  const TOPO_B = {6: 27e3, 7: 32e3, 8: 31e3, 9: 35e3, 10: 31e3, 11: 33e3, 12: 26e3, 13: 24e3, 14: 22.4e3, 15: 21.2e3, 16: 13.2e3};
  const DEM_B = {6: 75e3, 7: 83e3, 8: 84e3, 9: 64e3, 10: 52e3, 11: 128e3, 12: 112e3};
  // satellite with no connection (the user, 2026-11-30: "Satellite offline"): USGS orthoimagery (USDA NAIP), which
  // may be kept, saved with a view where asked; Esri's imagery can't be (its terms). Mean tile bytes measured
  // 2026-11-30 on the Smokies and LA (zooms 12-16: 17-24 KB)
  const IMG = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}";
  const IMG_B = {8: 20e3, 9: 20e3, 10: 20e3, 11: 19e3, 12: 19e3, 13: 18e3, 14: 20e3, 15: 22e3, 16: 24e3};
  const imgBytes = (b, z0, z1) => { let n = 0; for (let z = z0; z <= z1; z++) n += count(b, z, z) * (IMG_B[z] || 20e3); return n; };
  const AREA_Z = [10, 11, 12, 13], VIEW_Z = [13, 14, 15, 16];   // the zooms offered (whole area; the view on the screen)
  const AREA_DEM = 10, VIEW_DEM = 12;                            // terrain kept with them (3D map)
  const MAX_TILES = 12000;                                       // one save at most (about 250 MB at zoom 16)
  const areaKey = (() => { const p = location.href.startsWith(ROOT) ? location.href.slice(ROOT.length).split(/[?#]/)[0] : "";
    return p.includes("/") ? p.split("/")[0] : null; })();
  const iOS = /iP(hone|od|ad)/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const standalone = navigator.standalone === true || (window.matchMedia && matchMedia("(display-mode: standalone)").matches);
  // ---- the Home Screen app opens where you left off (the plan's P1): its start address (the manifest's start_url,
  // "./?app") goes on to the last map you had open, where there is a connection or that map is saved on the phone. The
  // menu's "Map of all areas" has no ?app and stays. Kept in localStorage: the last map, and the maps saved here ----
  const LAST = "streams-last", SAVED = "streams-saved";
  const lsGet = k => { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch (e) { return null; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } };
  const savedMark = (key, on) => { const a = (lsGet(SAVED) || []).filter(k => k !== key); if (on) a.push(key); lsSet(SAVED, a); };
  if (standalone && new URLSearchParams(location.search).has("app") && !location.hash) {
    const last = lsGet(LAST);
    if (last && last.u && (navigator.onLine || (lsGet(SAVED) || []).includes(last.area))) location.replace(last.u);
  }
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const MB = b => b == null ? "?" : b >= 995e6 ? (b / 1e9).toFixed(2) + " GB" : b >= 9.95e6 ? Math.round(b / 1e6) + " MB"
    : b >= 0.1e6 ? (b / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1e3)) + " KB";
  const day = s => new Date(s).toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"});
  const dayS = s => new Date(s).toLocaleDateString("en-US", {month: "short", day: "numeric"});      // "Nov 30"
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  // ---- the worker, the test switch ----
  const q = new URLSearchParams(location.search);
  // the test switch: {until: <time>} in the meta cache, which sw.js reads too; past that time it is off (a switch
  // written before 2026-12-02, with no time, counts as off)
  const TEST_MS = 15 * 60e3, TESTKEY = ROOT + "offline-meta/test";
  let TEST = false, TEST_UNTIL = 0;
  const toWorker = msg => { if (CAN && navigator.serviceWorker.controller) navigator.serviceWorker.controller.postMessage(msg); };
  let testRead = Promise.resolve();
  if (CAN) {
    // updateViaCache "none": the browser asks the site for sw.js at every check, never its HTTP cache, so a fixed or
    // kill-switch sw.js (sw.js's head) reaches the phone at its next page load with a connection
    navigator.serviceWorker.register(ROOT + "sw.js", {scope: ROOT, updateViaCache: "none"}).catch(() => {});
    const t = q.get("offline-test");
    testRead = (t != null ? setTest(t !== "0") : readTest()).catch(() => {});
    navigator.serviceWorker.addEventListener("controllerchange", () => toWorker({test: TEST, until: TEST_UNTIL, offline: !net.on}));
  }
  async function readTest() {
    const c = await caches.open(META), r = await c.match(TESTKEY);
    let until = 0;
    if (r) { try { until = +(await r.json()).until || 0; } catch (e) { until = 0; } }
    if (r && until <= Date.now()) await c.delete(TESTKEY);
    TEST_UNTIL = until > Date.now() ? until : 0;
    TEST = !!TEST_UNTIL;
    if (TEST) toWorker({test: true, until: TEST_UNTIL});
    testTimer();
  }
  async function setTest(on) {
    TEST = on;
    TEST_UNTIL = on ? Date.now() + TEST_MS : 0;
    const c = await caches.open(META);
    if (on) await c.put(TESTKEY, new Response(JSON.stringify({until: TEST_UNTIL}), {headers: {"Content-Type": "application/json"}}));
    else await c.delete(TESTKEY);
    toWorker({test: on, until: TEST_UNTIL});
    if (navigator.serviceWorker && navigator.serviceWorker.ready)
      navigator.serviceWorker.ready.then(r => r.active && r.active.postMessage({test: on, until: TEST_UNTIL}));
    testTimer();
  }
  // while the test is on, a bar on every page says so, with the time it ends by itself and "End test"; at that time
  // the page looks for the connection again (sw.js lets requests through from the same time)
  let testEnd = null;
  function testTimer() {
    clearTimeout(testEnd);
    if (TEST) testEnd = setTimeout(() => { TEST = false; TEST_UNTIL = 0; toWorker({test: false}); testBar(); check(); },
                                   Math.max(0, TEST_UNTIL - Date.now()) + 300);
    testBar();
  }
  const endTest = () => { location.href = location.pathname + "?offline-test=0" + location.hash; };
  function testBar() {
    let b = document.getElementById("ofl-testbar");
    if (!TEST) { if (b) { clearInterval(b._t); b.remove(); } room(0); return; }
    if (!document.body) { document.addEventListener("DOMContentLoaded", testBar, {once: true}); return; }
    style();
    if (!b) {
      b = document.createElement("div"); b.id = "ofl-testbar"; b.setAttribute("role", "status");
      b.innerHTML = `<span></span><button type="button">End test</button>`;
      b.querySelector("button").onclick = endTest;
      document.body.appendChild(b);
      addEventListener("resize", () => placeBar(b));
      b._t = setInterval(() => placeBar(b), 1000);   // the page's layout (map_shell.js) comes in after the map
    }
    b.querySelector("span").textContent = `Offline test: this ${standalone ? "app" : "site"} acts as if there's no ` +
      `connection, until ${new Date(TEST_UNTIL).toLocaleTimeString("en-US", {hour: "numeric", minute: "2-digit"})}`;
    placeBar(b);
  }
  // Where the bar goes: never over a button the page needs while testing.
  // - a map's layout (map_shell.js): first in its column of notes under the search bar, clear of the round buttons
  //   at the right (on a computer, the notes in its side panel);
  // - a page that scrolls (the creek profiles): at the bottom of the screen, with room added at the page's end so all
  //   of it scrolls clear of the bar;
  // - any other page: at the top, under the page's own bar there, beside or else below the buttons it would cover.
  function placeBar(b) {
    const notes = document.getElementById("shell-notes");
    if (notes) {
      if (notes.firstElementChild !== b) notes.prepend(b);
      b.className = "ofl-note"; b.removeAttribute("style"); room(0);
      return;
    }
    if (b.parentNode !== document.body) document.body.appendChild(b);
    b.className = "";
    const s = b.style, H = innerHeight, se = document.scrollingElement || document.documentElement;
    s.left = "50%"; s.transform = "translateX(-50%)"; s.maxWidth = "";
    if (se.scrollHeight - roomH() > H + 4) {
      s.top = "auto"; s.bottom = "calc(env(safe-area-inset-bottom, 0px) + 8px)";
      for (let i = 0; i < 3; i++) {   // above any button pinned at the bottom
        const r = b.getBoundingClientRect(), under = buttonsUnder(b, r.top, r.bottom, true);
        if (!under.length) break;
        s.bottom = Math.round(H - Math.min(...under.map(u => u.top)) + 8) + "px";
      }
      room(Math.round(H - b.getBoundingClientRect().top + 8));
      return;
    }
    room(0);
    s.bottom = "";
    let top = 8;
    for (let x = 4; x < innerWidth; x += 24)   // the page's own bar: a fixed or sticky box at the top, not the whole screen
      for (const e of document.elementsFromPoint(x, 1)) {
        if (b.contains(e)) continue;
        const f = pinned(e), r = f && f.getBoundingClientRect();
        if (r && r.height && r.bottom < H / 3) top = Math.max(top, Math.round(r.bottom + 8));
        if (f) break;
      }
    for (let i = 0; i < 3; i++) {
      s.top = top + "px";
      const r = b.getBoundingClientRect(), under = buttonsUnder(b, r.top, r.bottom, false);
      if (!under.length) return;
      const g = widest(under);
      if (g[1] - g[0] >= 220) { s.left = g[0] + "px"; s.transform = "none"; s.maxWidth = (g[1] - g[0]) + "px"; return; }
      top = Math.round(Math.max(...under.map(u => u.bottom)) + 8);
    }
  }
  const pinned = e => {
    for (; e && e.nodeType === 1; e = e.parentElement) { const p = getComputedStyle(e).position; if (p === "fixed" || p === "sticky") return e; }
    return null;
  };
  // the buttons, links and fields the bar would lie over across a band of the screen: at each point what is on top
  // there, the bar aside (not what a panel over the page hides), but the map's own markers and popups; on a page that
  // scrolls, only those pinned in place (the rest scroll clear)
  function buttonsUnder(b, y0, y1, pinnedOnly) {
    const got = new Set();
    for (const y of [y0 + 4, (y0 + y1) / 2, y1 - 4])
      for (let x = 4; x < innerWidth; x += 16) {
        const e = document.elementsFromPoint(x, y).find(e => !b.contains(e));
        const c = e && e.closest("a[href], button, input, select, textarea, [role=button], .leaflet-control");
        if (c && !c.closest(".maplibregl-marker, .maplibregl-popup, .leaflet-marker-pane, .leaflet-popup-pane")
            && (!pinnedOnly || pinned(c))) got.add(c);
      }
    return [...got].map(c => c.getBoundingClientRect()).filter(r => r.width && r.height);
  }
  function widest(rects) {   // the widest stretch across the screen clear of these
    const cuts = rects.map(r => [r.left - 6, r.right + 6]).sort((p, q) => p[0] - q[0]);
    let best = [8, 8], x = 8;
    for (const [a, z] of cuts.concat([[innerWidth - 8, innerWidth]])) {
      if (a - x > best[1] - best[0]) best = [x, a];
      x = Math.max(x, z);
    }
    return best;
  }
  // room at the end of a page that scrolls, so its end scrolls clear of the bar at the bottom
  function room(h) {
    let r = document.getElementById("ofl-testroom");
    if (!h) { if (r) r.remove(); return; }
    if (!r) { r = document.createElement("div"); r.id = "ofl-testroom"; r.setAttribute("aria-hidden", "true"); }
    if (document.body.lastElementChild !== r) document.body.appendChild(r);
    r.style.height = h + "px";
  }
  const roomH = () => { const r = document.getElementById("ofl-testroom"); return r ? r.offsetHeight : 0; };

  // ---- saved records (cache META): an area's files, the base maps kept for it ----
  const metaUrl = (kind, key) => ROOT + "offline-meta/" + kind + "/" + key;
  async function getMeta(kind, key) {
    try { const r = await (await caches.open(META)).match(metaUrl(kind, key)); return r ? await r.json() : null; }
    catch (e) { return null; }
  }
  async function putMeta(kind, key, v) {
    const c = await caches.open(META);
    if (v == null) return c.delete(metaUrl(kind, key));
    return c.put(metaUrl(kind, key), new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
  }
  async function allMeta(kind) {
    const c = await caches.open(META), out = [];
    for (const k of await c.keys()) {
      if (!k.url.startsWith(ROOT + "offline-meta/" + kind + "/")) continue;
      try { out.push(await (await c.match(k)).json()); } catch (e) { /* being written */ }
    }
    return out;
  }

  // ---- an area's files ----
  // <area>/offline.json (weblib.py, at publish): {area, version, files: [[path in the area, bytes, hash]], shared:
  // [[path from the root, bytes, hash]] (the libraries and icons, part of the version)}; and the root's offline.json:
  // {root: [...]} (index.html, the credits page, offline.js, the manifest: kept fresh by the worker, not part of the
  // version; apart, as the map of all areas changes with every publish), read in as the area's list's root
  async function list(key) {
    const get = async url => {
      const r = await fetch(url, {cache: "no-store"});
      if (!r.ok) throw new Error("no list (" + r.status + ")");
      return r.json();
    };
    const [L, top] = await Promise.all([get(ROOT + key + "/offline.json"), get(ROOT + "offline.json")]);
    L.root = top.root || [];
    return L;
  }
  // [address, bytes, hash, kind]: the area's own files, the shared ones (both in the version), the root's. Addresses as
  // the caches keep them (a space as %20: the label fonts' folders)
  const href = p => new URL(p, ROOT).href;
  const wanted = (key, L) => [...L.files.map(([p, n, h]) => [href(key + "/" + p), n, h, "own"]),
                              ...(L.shared || []).map(([p, n, h]) => [href(p), n, h, "shared"]),
                              ...(L.root || []).map(([p, n, h]) => [href(p), n, h, "root"])];
  async function hashOf(blob) {
    const d = new Uint8Array(await crypto.subtle.digest("SHA-256", await blob.arrayBuffer()));
    return Array.from(d.slice(0, 8), b => b.toString(16).padStart(2, "0")).join("");
  }
  // The shared files (lib/, icons/: weblib.py's "shared") are kept once per version, as <address>?offline-v=<hash>:
  // sw.js gives each saved map the version its record names and an unsaved map the site's own, so saving or updating
  // one map never changes the libraries another saved map runs, and a publish reaches the maps not saved at once (the
  // UI review, 2026-12-01, finding 18: one saved copy per address ran last publish's libraries on every map)
  const SHARED = /^(lib|icons)\//;
  const isShared = u => SHARED.test(u.slice(ROOT.length));
  const vKey = (u, h) => u + "?offline-v=" + h;
  // Only a worker that reads them there (sw.js from 2026-12-02 says so when asked) gets them per version. Between a
  // publish and the new worker taking over, a page can run this file under the older worker, which reads each shared
  // file at its plain address: there they stay, and are saved, until the new worker is in charge (else a map saved
  // then could miss its libraries with no connection)
  let swAsk = null;
  function perVersion() {
    return swAsk || (swAsk = askWorker().then(a => !!(a && a.shared === "per-version")));
  }
  // the worker's answer: {version, shared, set}, set being the set this page runs ("site": the site's copy, "saved":
  // its saved copy, which the worker gives a saved map where the network doesn't answer; null: not a saved map's page).
  // Asked afresh each time: a page's set goes to "saved" when the network goes
  function askWorker() {
    return new Promise(ok => {
      const c = CAN && navigator.serviceWorker.controller;
      if (!c || typeof MessageChannel === "undefined") return ok(null);
      const ch = new MessageChannel(), t = setTimeout(() => ok(null), 1500);
      ch.port1.onmessage = e => { clearTimeout(t); ok(e.data || null); };
      c.postMessage({ask: "worker"}, [ch.port2]);
    });
  }
  const runsSaved = () => askWorker().then(a => !!(a && a.set === "saved"));
  // The first load after the publish that brings sw.js 2026-12-03a, on a phone with this map saved: the worker before it
  // answered the page from the saved copy (it ran every saved map on its saved copy, connection or not), and the new one
  // took over during the load (its set for the page is a guess). With a connection, where the site's copy of the map is
  // newer than the one the page was loaded from, the page loads again, once, and so shows the site's copy now (the
  // overview, 2026-12-02: "online it must show the new page", for a phone that saved the map under an older publish).
  // The version the page was loaded from is the saved record's as this file starts: the new worker can take over after
  // the panel's update by itself has already brought the record to the site's version (the test site, 2026-12-02: the
  // page stayed on its saved copy for that load). A save running in the page ends first (cut off, it would leave the
  // saved copy half-stored)
  const FRESH = "streams-fresh/";
  const shownAt = CAN && areaKey ? getMeta("area", areaKey).then(r => r ? r.version : null, () => null) : Promise.resolve(null);
  async function freshPage() {
    try {
      await testRead;
      if (!CAN || !areaKey || TEST || !navigator.onLine || sessionStorage.getItem(FRESH + areaKey)) return;
      const a = await askWorker();
      if (!a || a.set !== "saved" || !a.guessed) return;
      const [shown, site] = await Promise.all([shownAt,
        fetch(ROOT + areaKey + "/offline.json", {cache: "no-store"}).then(r => r.ok ? r.json() : null, () => null)]);
      if (!shown || !site || site.version === shown) return;
      sessionStorage.setItem(FRESH + areaKey, "1");
      for (let i = 0; job && i < 240; i++) await sleep(500);
      location.reload();
    } catch (e) { /* the page stays as it is */ }
  }
  if (CAN) {
    navigator.serviceWorker.addEventListener("controllerchange", () => { freshPage(); });
    if (navigator.serviceWorker.controller) setTimeout(freshPage, 0);
  }
  if (CAN) navigator.serviceWorker.addEventListener("controllerchange", () => { swAsk = null; moved = null; });
  // the saved copy of a file at that hash: a shared one at its version's address, or at its plain one (a save from
  // before, or made under an older worker)
  async function savedCopy(files, u, h) {
    if (!isShared(u)) return files.match(u);
    const r = await files.match(vKey(u, h));
    if (r) return r;
    const p = await files.match(u);
    return p && p.headers.get("x-offline-hash") === h ? p : null;
  }
  // saves made before (or under an older worker) kept each shared file at its plain address: once the worker reads
  // them per version, each moves to its own version's (the hash it was saved with), once a page
  let moved = null;
  async function migrate() {
    if (!(await perVersion())) return;
    return moved || (moved = (async () => {
      const files = await caches.open(FILES);
      for (const req of await files.keys()) {
        const rest = req.url.slice(ROOT.length);
        if (!SHARED.test(rest) || rest.includes("?")) continue;
        const r = await files.match(req), h = r && r.headers.get("x-offline-hash");
        if (h && !(await files.match(vKey(req.url, h)))) await files.put(vKey(req.url, h), r);
        await files.delete(req);
      }
    })().catch(() => {}));
  }
  // what a save would fetch now: the files missing from the saved copy or saved at another hash (a root file only when
  // missing: the worker keeps those fresh itself)
  async function missing(key, L) {
    await migrate();
    const files = await caches.open(FILES), out = [];
    for (const f of wanted(key, L)) {
      const r = await savedCopy(files, f[0], f[2]);
      if (!r || (f[3] !== "root" && r.headers.get("x-offline-hash") !== f[2])) out.push(f);
    }
    return out;
  }
  // ---- a card loading goes first (2026-12-29: at 200 kB/s, tapping card after card while a save ran, the slowest card
  // took 9 s behind the files being saved; 1.3 s since. The save took about 3 minutes instead of 2 1/2) ----
  // yieldTo(what a tap waits for): until it is there, a save starts no new file and breaks off those on their way; they go
  // on from where they stopped. A save must end all the same, whoever taps card after card: it gives way for at most
  // GIVE_MS at a stretch, and earns that time back only by saving, as long as it stood still, so it runs at least half of
  // the time; and never for less than GIVE_MIN. What is there within CARD_MS (a card's piece already loaded) stops nothing.
  const GIVE_MS = 20e3, GIVE_MIN = 5e3, CARD_MS = 150;
  const cut = new Set();                          // how to break off each file on its way
  let cards = 0, give = GIVE_MS, since = 0, held = false, holdT = null, wake = [];
  function turn() {
    const now = performance.now(), dt = now - since;
    since = now;
    give = held ? Math.max(0, give - dt) : Math.min(GIVE_MS, give + dt);
    const was = held;
    held = !!job && cards > 0 && (was ? give > 0 : give >= GIVE_MIN);
    clearTimeout(holdT);
    if (held) holdT = setTimeout(turn, give + 5);
    else if (job && cards > 0) holdT = setTimeout(turn, GIVE_MIN - give + 5);
    if (held && !was) [...cut].forEach(f => f());
    if (!held && was) { const w = wake; wake = []; w.forEach(f => f()); }
  }
  function yieldTo(p) {
    let on = false, over = false;
    setTimeout(() => { if (!over) { on = true; cards++; turn(); } }, CARD_MS);
    const end = () => { over = true; if (on) { on = false; cards--; turn(); } };
    Promise.resolve(p).then(end, end);
    return p;
  }
  // a save's next step waits here while a card loads (a save stopped meanwhile goes on to its job.check())
  async function goOn(signal) {
    turn();
    while (held && !signal.aborted) await new Promise(ok => { wake.push(ok); signal.addEventListener("abort", ok, {once: true}); });
  }
  // Reads what ask(got, signal) fetches (from byte got of it on): broken off for a card, it goes on from where it stopped.
  // ask gives null for an answer that is no rest of what we have: then it starts over and is not broken off again (null at
  // the very start: null). Nor is one that got nowhere since the last time
  async function read(signal, ask, onBytes) {
    let parts = [], got = 0, whole = false, last = -1;
    for (;;) {
      await goOn(signal);
      const c = new AbortController(), stop = () => c.abort(), brk = () => { if (!whole) c.abort(); };
      signal.addEventListener("abort", stop);
      if (signal.aborted) stop();
      cut.add(brk);
      try {
        const r = await ask(got, c.signal);
        if (!r) {
          c.abort();
          if (!got) return null;
          parts = []; got = 0; whole = true;
          continue;
        }
        if (r.status !== 206 && r.headers.get("accept-ranges") !== "bytes") whole = true;
        if (!r.body || !r.body.getReader) { const b = await r.blob(); onBytes(got + b.size); return {r, got: got + b.size, parts: [...parts, b]}; }
        const rd = r.body.getReader();
        for (;;) {
          const {done, value} = await rd.read();
          if (done) return {r, got, parts};
          parts.push(value); got += value.length; onBytes(got);
        }
      } catch (e) {
        if (signal.aborted || !c.signal.aborted) throw e;      // stopped, or a real failure; else broken off for a card
        if (got <= last) whole = true;
        last = got;
      } finally { cut.delete(brk); signal.removeEventListener("abort", stop); }
    }
  }
  // a file whole, size bytes unpacked (offline.json). Its rest is only taken from a server that counts as we do: GitHub
  // counts a page's bytes compressed for a browser that asks for it so
  async function download(url, size, signal, onBytes) {
    let type = "";
    const {parts} = await read(signal, async (got, sg) => {
      if (got >= size) return new Response(new Blob([]), {status: 200, headers: {"accept-ranges": "bytes"}});     // all there already
      const r = await fetch(url, {cache: "no-store", signal: sg, ...(got ? {headers: {Range: `bytes=${got}-`}} : {})});
      if (got && !(r.status === 206 && r.headers.get("content-range") === `bytes ${got}-${size - 1}/${size}`)) return null;
      if (!r.ok) throw new Error(r.status + " for " + url.slice(ROOT.length));
      if (!got) type = r.headers.get("content-type") || "";
      return r;
    }, onBytes);
    return [new Blob(parts, {type}), type];
  }
  // n bytes of a file, from `from` on: a piece of the map's tile files (map_tiles.js saveView). null when the server answers
  // otherwise than asked (a whole file, another version of it): the caller then asks its own way
  async function bytes(url, from, n, signal) {
    let etag = null;
    const a = await read(signal, async (got, sg) => {
      const r = await fetch(url, {signal: sg, headers: {Range: `bytes=${from + got}-${from + n - 1}`}}), tag = r.headers.get("etag");
      if (r.status !== 206 || !(r.headers.get("content-range") || "").startsWith(`bytes ${from + got}-${from + n - 1}/`) || (got && tag !== etag)) return null;
      etag = tag;
      return r;
    }, () => {});
    return a && a.got === n ? {data: await new Blob(a.parts).arrayBuffer(), etag: etag || undefined} : null;
  }
  async function pool(items, n, fn) {
    let i = 0;
    await Promise.all(Array.from({length: Math.min(n, items.length)}, async () => {
      while (i < items.length) { const it = items[i++]; await fn(it); }
    }));
  }
  // Saves (or updates) an area: the files that differ go to a staging cache first, each checked against its hash, and
  // move into the saved copy only when all are in, so a save that stops half-way leaves the last whole copy as it was.
  // lite (a view saved, the area not: "This view"): the area's pages and small files, not its tile files, whose tiles of
  // the view are saved with it (lib/streams/map_tiles.js saveView)
  const TILEFILE = /\.pmtiles$/;
  const want = (key, L, lite) => wanted(key, L).filter(f => !(lite && TILEFILE.test(f[0])));
  // the tile files' hashes a save was made with (a map saved for its views: whether their tiles are still current)
  const tileHashes = L => Object.fromEntries(L.files.filter(f => TILEFILE.test(f[0])).map(f => [f[0], f[2]]));
  async function saveArea(key, label, job, lite) {
    const L = await list(key);
    const todo = (await missing(key, L)).filter(f => !(lite && TILEFILE.test(f[0]))), total = todo.reduce((s, f) => s + f[1], 0);
    // a save cut short (the page closed, the phone locked) left the files it had checked in the staging cache: those
    // this save still needs, in the same version, stay and aren't downloaded again (the plan's P2: resumable)
    const pv = await perVersion();                 // where each is kept: a shared file under its version (new worker)
    const K = f => pv && isShared(f[0]) ? vKey(f[0], f[2]) : f[0];
    const stage = await caches.open(STAGE), got = new Map(), need = new Map(todo.map(f => [K(f), f]));
    for (const req of await stage.keys()) {
      const f = need.get(req.url), r = f && f[3] !== "root" ? await stage.match(req) : null;
      if (r && r.headers.get("x-offline-hash") === f[2]) got.set(req.url, f[1]); else await stage.delete(req);
    }
    const report = () => job.progress([...got.values()].reduce((s, v) => s + v, 0), total, "maps");
    const rest = todo.filter(f => !got.has(K(f))).sort((a, b) => b[1] - a[1]);
    await pool(rest, 3, async f => {
      const [url, size, h, kind] = f, k = K(f);
      for (let attempt = 0; ; attempt++) {
        job.check();
        const [blob, type] = await download(url + "?offline-save=" + h, size, job.signal, b => { got.set(k, b); report(); });
        if (kind === "root" || await hashOf(blob) === h) {
          await stage.put(k, new Response(blob, {headers: {"Content-Type": type, "x-offline-hash": h}}));
          return;
        }
        // the site is being published right now: its files and their list don't match yet
        if (attempt >= 1) throw new Error("changing");
        await sleep(4000);
      }
    });
    job.check();
    job.progress(total, total, "store");
    const files = await caches.open(FILES);
    for (const req of await stage.keys()) await files.put(req, await stage.match(req));
    await caches.delete(STAGE);
    const bytes = want(key, L, lite).reduce((s, f) => s + f[1], 0);
    await putMeta("area", key, {area: key, label: label || L.label || key, version: L.version, saved: new Date().toISOString(),
                                bytes, lite: !!lite, files: Object.fromEntries(want(key, L, lite).map(([u, , h]) => [u, h])),
                                tiles: tileHashes(L)});
    await sweep();
    savedMark(key, true);
    // the area's gauges' latest readings are kept with it (map_gauges.js fetches them on this)
    document.dispatchEvent(new CustomEvent("streams-saved", {detail: {area: key}}));
    return {bytes, fetched: total};
  }
  // drop saved files no saved area lists any more (an area removed, or a library version no saved map runs)
  async function sweep() {
    await migrate();
    const pv = await perVersion(), keep = new Set();
    (await allMeta("area")).forEach(m => Object.entries(m.files || {}).forEach(([u, h]) => {
      keep.add(isShared(u) ? vKey(u, h) : u);
      if (!pv && isShared(u)) keep.add(u);       // an older worker reads them at their plain address
    }));
    const files = await caches.open(FILES);
    for (const req of await files.keys()) if (!keep.has(req.url)) await files.delete(req);
  }
  async function removeArea(key) { await putMeta("area", key, null); await sweep(); savedMark(key, false); }
  // persistent storage (the plan's P1): asked for after a save and at each opening of the app with something saved;
  // WebKit grants it by its own rules (a Home Screen web app among them), and the panel says what it answered
  async function keepForGood(ask) {
    if (!CAN || !navigator.storage || !navigator.storage.persisted) return null;
    try {
      let p = await navigator.storage.persisted();
      if (!p && ask && navigator.storage.persist) p = await navigator.storage.persist();
      return p;
    } catch (e) { return null; }
  }

  // ---- tiles: USGS topo (2D and 3D base map), AWS terrain (3D) ----
  const tx = (lon, z) => Math.max(0, Math.min(2 ** z - 1, Math.floor((lon + 180) / 360 * 2 ** z)));
  const ty = (lat, z) => { const r = lat * Math.PI / 180;
    return Math.max(0, Math.min(2 ** z - 1, Math.floor((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * 2 ** z))); };
  const range = (b, z) => [tx(b[0][1], z), tx(b[1][1], z), ty(b[1][0], z), ty(b[0][0], z)];   // b = [[s, w], [n, e]]
  function count(b, z0, z1) {
    let n = 0;
    for (let z = z0; z <= z1; z++) { const [x0, x1, y0, y1] = range(b, z); n += (x1 - x0 + 1) * (y1 - y0 + 1); }
    return n;
  }
  function estimate(b, z0, z1, d0, d1) {
    let bytes = 0, n = 0;
    for (let z = z0; z <= z1; z++) { const c = count(b, z, z); n += c; bytes += c * (TOPO_B[z] || 25e3); }
    for (let z = d0; z <= d1; z++) { const c = count(b, z, z); n += c; bytes += c * (DEM_B[z] || 100e3); }
    return {n, bytes};
  }
  function* tileUrls(b, z0, z1, tpl) {
    for (let z = z0; z <= z1; z++) {
      const [x0, x1, y0, y1] = range(b, z);
      for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++)
        yield tpl.replace("{z}", z).replace("{x}", x).replace("{y}", y);
    }
  }
  // Saves a region's tiles, those not saved already; a tile that fails is tried 5 times over about 15 s (the USGS
  // server drops a few under load), and the panel offers to fetch the ones still missing. A region saved again under
  // its id at other zooms (the whole area, to another zoom) first gives up the tiles only the old zooms had.
  async function saveTiles(key, region, job) {
    let old = ((await getMeta("tiles", key)) || {regions: []}).regions.find(r => r.id === region.id);
    if (old && (old.z !== region.z || old.dz !== region.dz)) { await removeRegion(key, old.id); old = null; }
    const urls = [...tileUrls(region.b, region.z0, region.z, TOPO), ...tileUrls(region.b, region.d0, region.dz, DEM),
                  ...(region.img ? tileUrls(region.b, region.z0, region.z, IMG) : [])];
    const tiles = await caches.open(TILES);
    let done = 0, bytes = 0, failed = 0;
    // a view's own map data (region.data, the map pages' tiles: lib/streams/map_tiles.js), and the area's pages and
    // small files where the area isn't saved whole
    let data = null;
    if (region.data && window.StreamsTiles) {
      const m = await getMeta("area", key);
      if (!m) await saveArea(key, null, job, true);
      data = await StreamsTiles.saveView(region.b, job);
    }
    await pool(urls, 6, async url => {
      await goOn(job.signal);
      job.check();
      if (!(await tiles.match(url, {ignoreVary: true}))) {
        for (let attempt = 0; ; attempt++) {
          try {
            const r = await fetch(url, {mode: "cors", cache: "no-store", signal: job.signal});
            if (!r.ok) throw new Error(String(r.status));
            const blob = await r.blob();
            await tiles.put(url, new Response(blob, {headers: {"Content-Type": r.headers.get("content-type") || "image/png"}}));
            bytes += blob.size;
            break;
          } catch (e) {
            if (job.signal.aborted || (e && e.name === "QuotaExceededError")) throw e;
            if (attempt >= 4) { failed++; break; }
            await sleep(1000 * 2 ** attempt);
          }
        }
      }
      job.progress(++done, urls.length, "tiles");
    });
    const rec = (await getMeta("tiles", key)) || {area: key, regions: []};
    rec.regions = rec.regions.filter(r => r.id !== region.id);
    if (data) { bytes += data.bytes; failed += data.failed; }
    rec.regions.push(Object.assign({}, region, {n: urls.length + (data ? data.n : 0), bytes: (old ? old.bytes : 0) + bytes,
                                                failed, saved: new Date().toISOString(),
                                                ...(data ? {tpl: StreamsTiles.templates()} : {})}));
    await putMeta("tiles", key, rec);
    return {n: urls.length + (data ? data.n : 0), bytes, failed};
  }
  // a region's tiles go, except those another saved region (of any area) also holds
  async function removeRegion(key, id) {
    const rec = await getMeta("tiles", key);
    if (!rec) return;
    const gone = rec.regions.find(r => r.id === id);
    rec.regions = rec.regions.filter(r => r.id !== id);
    await putMeta("tiles", key, rec);
    if (!gone) return;
    const others = (await allMeta("tiles")).flatMap(m => m.regions);
    const holds = (url, kind) => others.some(r => {
      if (kind === "img" && !r.img) return false;
      const m = url.match(kind !== "dem" ? /\/tile\/(\d+)\/(\d+)\/(\d+)$/ : /\/(\d+)\/(\d+)\/(\d+)\.png$/);
      if (!m) return false;
      const [z, a, c] = m.slice(1).map(Number), x = kind !== "dem" ? c : a, y = kind !== "dem" ? a : c;
      const [lo, hi] = kind !== "dem" ? [r.z0, r.z] : [r.d0, r.dz];
      if (z < lo || z > hi) return false;
      const [x0, x1, y0, y1] = range(r.b, z);
      return x >= x0 && x <= x1 && y >= y0 && y <= y1;
    });
    const tiles = await caches.open(TILES);
    for (const u of tileUrls(gone.b, gone.z0, gone.z, TOPO)) if (!holds(u, "topo")) await tiles.delete(u, {ignoreVary: true});
    for (const u of tileUrls(gone.b, gone.d0, gone.dz, DEM)) if (!holds(u, "dem")) await tiles.delete(u, {ignoreVary: true});
    if (gone.img) for (const u of tileUrls(gone.b, gone.z0, gone.z, IMG)) if (!holds(u, "img")) await tiles.delete(u, {ignoreVary: true});
    // a view's map data: its tiles that no other saved view holds (the same file's address, the zoom in its range)
    for (const [tpl, z0, z1] of gone.tpl || []) {
      const held = (z, x, y) => others.some(r => (r.tpl || []).some(t => t[0] === tpl && z >= t[1] && z <= t[2] &&
        (([x0, x1, y0, y1]) => x >= x0 && x <= x1 && y >= y0 && y <= y1)(range(r.b, z))));
      for (let z = z0; z <= z1; z++) {
        const [x0, x1, y0, y1] = range(gone.b, z);
        for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++)
          if (!held(z, x, y)) await tiles.delete(tpl.replace("{z}", z).replace("{x}", x).replace("{y}", y), {ignoreVary: true});
      }
    }
  }
  // the zooms saved where a tile lies (for drawing a coarser saved tile in its place)
  let REGIONS = [];
  async function loadRegions() { REGIONS = CAN ? (await allMeta("tiles")).flatMap(m => m.regions) : []; return REGIONS; }

  // ---- the network ----
  // The browser's word, then a small request to Esri's tile server (the layers that go when the network does): in the
  // backcountry a phone with a bar of signal and no data still says it is online.
  const net = {on: true, subs: []};
  async function probe() {
    await testRead;
    if (!navigator.onLine || TEST) return false;
    const c = new AbortController(), t = setTimeout(() => c.abort(), 5000);
    try { await fetch(PROBE, {mode: "no-cors", cache: "no-store", signal: c.signal}); return true; }
    catch (e) { return false; }
    finally { clearTimeout(t); }
  }
  let checking = null;
  function check() {
    if (checking) return checking;
    return (checking = probe().then(on => {
      checking = null;
      toWorker({offline: !on, test: TEST});
      if (on !== net.on) { net.on = on; net.subs.forEach(f => f(on)); }
      return on;
    }));
  }
  function onNet(f) { net.subs.push(f); if (!net.on) f(false); }
  addEventListener("online", check);
  addEventListener("offline", check);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
  if (HTTP) setTimeout(check, 0); else net.on = navigator.onLine;

  // ---- one save at a time, with a progress bar ----
  let job = null;
  function startJob(kind, onProgress) {
    const ctl = new AbortController();
    job = {kind, signal: ctl.signal, cancel: () => ctl.abort(), lock: null, bytes: (url, from, n) => bytes(url, from, n, ctl.signal),
           check() { if (ctl.signal.aborted) throw new DOMException("Stopped", "AbortError"); },
           progress: onProgress};
    if (navigator.wakeLock) navigator.wakeLock.request("screen").then(l => { job && (job.lock = l); }, () => {});
    if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
    return job;
  }
  function endJob() { if (job && job.lock) job.lock.release().catch(() => {}); job = null; }
  // ---- automatic (the user, 2026-11-30, on offline-plan.md: auto-keep "On, 300 MB budget"; updates "Auto ≤20 MB") ----
  // With a connection and a map open (iOS lets a web app do nothing while it is closed):
  //  - the view you stop on (zoom 11 or more, still for 8 s) is kept, 10 x 10 mi around its middle to zoom 15 with its
  //    map data, as "This view" keeps a view (saveTiles with data); a spot already kept that deep is only marked used;
  //  - the area around you, the same size, where the app may already read your location (it never asks), at each
  //    opening and every 10 minutes, inside this map's area; the newest three such areas stay;
  //  - past the budget, the kept areas used longest ago go, of every map (removeRegion; a map saved only for its views
  //    goes with its last view);
  //  - a saved map whose update is no bigger than the limit updates by itself (the panel's draw: autoUpdate).
  // Not in a Safari tab on an iPhone (what it keeps there is cleared after 7 days; the Home Screen app keeps it), nor
  // more than once in 90 s or 8 times an hour. A save you start stops an automatic one first.
  const AUTO = {keep: true, budget: 300e6, update: true, maxUpdate: 20e6, img: false};   // img: "with satellite", last choice
  // on Wi-Fi a saved map's update of any size goes by itself (the overview, 2026-12-02: "optionally refresh it
  // automatically on Wi-Fi only, if the browser can tell"): where the browser says so (Chrome on Android; an iPhone's
  // and computers' browsers don't), and not with the phone's data saver on
  const tellsWifi = () => !!(navigator.connection && typeof navigator.connection.type === "string");
  const onWifi = () => { const c = navigator.connection; return !!(c && !c.saveData && (c.type === "wifi" || c.type === "ethernet")); };
  async function settings(change) {
    const s = Object.assign({}, AUTO, (await getMeta("settings", "auto")) || {});
    if (change) { Object.assign(s, change); await putMeta("settings", "auto", s); }
    return s;
  }
  const KEEP_MI = 10, KEEP_Z = 15, KEEP_IDLE = 8000, KEEP_GAP = 90e3, KEEP_HOUR = 8, HERE_MAX = 3;
  // Get ready keeps a map whole up to this (its files and its topo to zoom 13); past it, the view. The 8 maps of
  // 2026-11-30 come to 37-151 MB whole (LA the most); the 3.5-hour maps to come, 350-450 MB, keep views
  const BIG = 250e6;
  const boxAround = (lat, lon, mi) => { const d = mi * 1609.344 / 2 / 111320, dl = d / Math.cos(lat * Math.PI / 180);
    return [[lat - d, lon - dl], [lat + d, lon + dl]]; };
  const inBox = (b, lat, lon) => lat >= b[0][0] && lat <= b[1][0] && lon >= b[0][1] && lon <= b[1][1];
  let autoRuns = [], autoBusy = null, autoNote = "";
  const panels = [];
  // Android (Chrome and others): the browser's own install prompt, offered in the panel (the plan's P1); an iPhone has
  // none, so the panel shows the steps there
  let bip = null;
  addEventListener("beforeinstallprompt", e => { e.preventDefault(); bip = e; panels.forEach(p => p.refresh()); });
  addEventListener("appinstalled", () => { bip = null; panels.forEach(p => p.refresh()); });
  async function autoKeep(key, lat, lon, kind) {
    if (!CAN || !key || !net.on || job || autoBusy || (iOS && !standalone)) return null;
    const s = await settings();
    if (!s.keep) return null;
    const now = Date.now();
    autoRuns = autoRuns.filter(t => now - t < 3600e3);
    const rec = (await getMeta("tiles", key)) || {area: key, regions: []};
    const hit = rec.regions.find(r => r.z >= KEEP_Z && inBox(r.b, lat, lon));
    if (hit) {                                     // kept already: an automatic one is marked used (it stays longer)
      if (hit.auto) { hit.used = new Date().toISOString(); await putMeta("tiles", key, rec); }
      return null;
    }
    if (autoRuns.length >= KEEP_HOUR || (autoRuns.length && now - autoRuns[autoRuns.length - 1] < KEEP_GAP)) return null;
    autoRuns.push(now);
    const nm = nearName(lat, lon);
    const region = {id: (kind === "here" ? "h" : "a") + now.toString(36), name: (kind === "here" ? "Around " : "Looked at near ") + (nm || "this spot"),
                    b: boxAround(lat, lon, KEEP_MI), z0: 8, z: KEEP_Z, d0: 8, dz: VIEW_DEM, data: !!window.StreamsTiles,
                    auto: kind, used: new Date().toISOString()};
    const ctl = new AbortController();
    job = {kind: "auto", auto: true, signal: ctl.signal, cancel: () => ctl.abort(), lock: null, bytes: (url, from, n) => bytes(url, from, n, ctl.signal),
           check() { if (ctl.signal.aborted) throw new DOMException("Stopped", "AbortError"); }, progress() {}};
    panels.forEach(p => p.note("Keeping this spot for use with no connection…"));
    autoBusy = (async () => {
      try { const r = await saveTiles(key, region, job); autoNote = ""; await trim(region.id); return r; }
      catch (e) { if (!e || e.name !== "AbortError") autoNote = why(e); return null; }
      finally { job = null; autoBusy = null; panels.forEach(p => { p.note(""); p.refresh(); }); }
    })();
    return autoBusy;
  }
  // past the budget, the kept areas used longest ago go; of those around you, the newest HERE_MAX stay
  async function trim(keep) {
    const s = await settings();
    const autos = async () => (await allMeta("tiles")).flatMap(m => m.regions.filter(r => r.auto).map(r => [m.area, r]));
    const heres = (await autos()).filter(([, r]) => r.auto === "here").sort((a, b) => String(b[1].used).localeCompare(String(a[1].used)));
    for (const [k, r] of heres.slice(HERE_MAX)) if (r.id !== keep) await removeRegion(k, r.id);
    const left = (await autos()).sort((a, b) => String(a[1].used).localeCompare(String(b[1].used)));
    let total = left.reduce((t, [, r]) => t + (r.bytes || 0), 0);
    for (const [k, r] of left) {
      if (total <= s.budget) break;
      if (r.id === keep) continue;
      await removeRegion(k, r.id); total -= r.bytes || 0;
    }
    // a map saved only for its views (lite) with no view left: its pages go too
    for (const m of await allMeta("area")) {
      if (!m.lite) continue;
      const t = await getMeta("tiles", m.area);
      if (!t || !t.regions.some(r => r.data)) await removeArea(m.area);
    }
  }
  // the area around you: only where the app may already read your location (it never asks for it)
  async function here(key) {
    try {
      if (!CAN || !net.on || !navigator.permissions || !navigator.geolocation) return;
      const p = await navigator.permissions.query({name: "geolocation"});
      if (p.state !== "granted") return;
      navigator.geolocation.getCurrentPosition(pos => {
        const lat = pos.coords.latitude, lon = pos.coords.longitude, box = areaBounds();
        if (box && inBox(box, lat, lon)) autoKeep(key, lat, lon, "here");
      }, () => {}, {maximumAge: 600e3, timeout: 20e3});
    } catch (e) { /* no Permissions API: nothing kept around you */ }
  }
  async function autoTotal() {
    return (await allMeta("tiles")).flatMap(m => m.regions.filter(r => r.auto)).reduce((t, r) => t + (r.bytes || 0), 0);
  }
  const updTried = new Set();

  const why = e => !e ? "" : e.name === "AbortError" ? "Stopped." : e.name === "QuotaExceededError"
    ? "Not enough room on this phone: remove a saved area or base map, then try again."
    : e.message === "changing" ? "The site is being updated right now: try again in a few minutes."
    : !navigator.onLine || /fetch|network|load failed/i.test(e.message) ? "No connection: saving needs one." : "Couldn't save: " + e.message;

  // ---- the note over a saved map whose copy on the site has changed (the overview, 2026-12-02: "a clearer prompt when
  // the site has changed (e.g. a banner 'This map was updated · update your saved copy (N MB)')"): in the layout's
  // column of notes under the search bar (map_shell.js; on a computer, its side panel), after the offline test's bar,
  // with the update's size, Update and ✕ (closed for that version of the map); while the update runs it says how far,
  // then that the saved copy is up to date. s: null (none), or {text, button, close, done, go(), shut()}
  let updState = null, updTries = 0;
  function updNote(s) {
    updState = s;
    let b = document.getElementById("ofl-updbar");
    if (!s) { if (b) b.remove(); return; }
    const notes = document.getElementById("shell-notes");
    if (!notes) {          // the layout comes in after the map
      if (updTries++ < 60) setTimeout(() => { if (updState === s) updNote(s); }, 500);
      return;
    }
    style();
    if (!b) {
      b = document.createElement("div"); b.id = "ofl-updbar"; b.setAttribute("role", "status");
      b.innerHTML = `<span></span><button type="button" class="u"></button><button type="button" class="x" aria-label="Not now">✕</button>`;
      b.addEventListener("click", e => {
        const t = e.target.closest("button");
        if (!t || !updState) return;
        e.stopPropagation();
        if (t.classList.contains("x")) { if (updState.shut) updState.shut(); } else if (updState.go) updState.go();
      });
    }
    const test = document.getElementById("ofl-testbar");
    if (b.parentNode !== notes) { if (test && test.parentNode === notes) test.after(b); else notes.prepend(b); }
    b.querySelector("span").textContent = s.text;
    const u = b.querySelector(".u");
    u.hidden = !s.button; u.textContent = s.button || "";
    b.querySelector(".x").hidden = !s.close;
    b.classList.toggle("done", !!s.done);
  }

  // ---- the panel (an area's maps) ----
  const CSS = `
.ofl { border-top: 1px solid #dee2e6; margin-top: 8px; padding-top: 7px; font: 12px/1.35 system-ui, -apple-system, sans-serif; color: #1d1d1f; }
.ofl .oh { font-weight: 700; font-size: 12.5px; margin-bottom: 4px; display: flex; justify-content: space-between; align-items: baseline; }
.ofl .oh small { font-weight: 400; color: #6b7280; }
.ofl .os { font-weight: 600; color: #495057; margin: 8px 0 2px; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; }
.ofl .orow { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 3px 0; }
.ofl .orow > div { min-width: 0; }
.ofl .odim { color: #6b7280; font-size: 11px; }
.ofl .ook { color: #2b8a3e; } .ofl .oup { color: #c2410c; font-weight: 600; } .ofl .oerr { color: #a61e4d; }
.ofl button.ob { flex: none; border: 1px solid #1864ab; background: #1864ab; color: #fff; border-radius: 6px; padding: 5px 10px;
  font: 600 12px system-ui, -apple-system, sans-serif; cursor: pointer; min-height: 30px; }
.ofl button.ob.alt { background: #fff; color: #1864ab; }
.ofl button.ob:disabled { opacity: .45; cursor: default; }
.ofl select { font: inherit; font-size: 12px; border: 1px solid #c9ced6; border-radius: 5px; background: #fff; color: #1d1d1f; padding: 1px 2px; }
.ofl .olist { margin: 2px 0 0; }
.ofl .olist div { display: flex; justify-content: space-between; gap: 6px; align-items: center; color: #495057; font-size: 11px; padding: 1px 0; }
.ofl .olist a, .ofl a.olink { color: #1864ab; text-decoration: none; cursor: pointer; }
.ofl .obar { height: 6px; background: #e9ecef; border-radius: 3px; overflow: hidden; margin: 6px 0 3px; }
.ofl .obar i { display: block; height: 100%; width: 0; background: #1864ab; transition: width .2s; }
.ofl .oprog { display: none; } .ofl.busy .oprog { display: block; }
.ofl.busy button.ob[data-act]:not([data-act=cancel]) { opacity: .45; pointer-events: none; }
.ofl .oready { background: #e7f5ff; border-radius: 8px; padding: 6px 8px; margin: 2px 0 6px; }
.ofl .oinst { background: #fff4e6; border-radius: 8px; padding: 7px 9px; margin: 4px 0; color: #5c3d0e; }
.ofl .oinst ol { margin: 4px 0 4px 18px; padding: 0; } .ofl .oinst a { display: inline-block; margin-top: 4px; }
.ofl .oapp { margin: 0 0 6px; } .ofl .odet { margin: 4px 0 2px; }
.ofl-test { position: fixed; z-index: 2000; left: 50%; top: 50%; transform: translate(-50%, -50%); width: min(340px, calc(100% - 32px));
  max-height: 80vh; overflow: auto; background: #fff; border-radius: 14px; box-shadow: 0 8px 30px rgba(0,0,0,.3); padding: 14px 16px;
  font: 14px/1.4 system-ui, -apple-system, sans-serif; color: #1d1d1f; }
.ofl-test > div { margin: 7px 0; } .ofl-test .ook { color: #2b8a3e; } .ofl-test .oerr { color: #a61e4d; }
.ofl-test .odim { color: #6b7280; font-size: 12px; margin-left: 16px; }
.ofl-test button.ob { margin-top: 8px; width: 100%; min-height: 44px; border: 0; border-radius: 10px; background: #1864ab; color: #fff;
  font: 600 15px system-ui, -apple-system, sans-serif; }
.ofl label.ochk { display: flex; gap: 7px; align-items: flex-start; margin: 4px 0; cursor: pointer; }
.ofl label.ochk input { margin-top: 2px; flex: none; }
.ofl.auto .oprog { display: block; } .ofl.auto .obar, .ofl.auto [data-act=cancel] { display: none; }
.ofl .otip { background: #fff4e6; border-radius: 6px; padding: 5px 7px; margin-top: 7px; font-size: 11px; color: #5c3d0e; }
.ofl-net { position: absolute; z-index: 1000; left: 50%; top: 10px; transform: translateX(-50%); background: rgba(33,37,41,.88);
  color: #fff; border-radius: 14px; padding: 5px 12px; font: 600 12px/1.3 system-ui, -apple-system, sans-serif; pointer-events: none;
  text-align: center; width: max-content; max-width: calc(100% - 130px); }
.leaflet-control-layers-selector:disabled + span { opacity: .45; }
.ofl-off { opacity: .45; }
#ofl-testbar { position: fixed; z-index: 2100; left: 50%; top: 8px; transform: translateX(-50%); width: max-content;
  max-width: calc(100% - 20px); box-sizing: border-box; display: flex; align-items: center; gap: 10px; padding: 5px 5px 5px 12px;
  background: #fff4e6; color: #5c3d0e; border: 1px solid #f59f00; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,.25);
  font: 600 13px/1.3 system-ui, -apple-system, sans-serif; }
#ofl-testbar button { flex: none; min-height: 40px; border: 0; border-radius: 9px; padding: 0 12px; background: #e8590c;
  color: #fff; font: 600 14px system-ui, -apple-system, sans-serif; cursor: pointer; }
#shell-notes > #ofl-testbar.ofl-note { position: static; transform: none; width: auto; max-width: none; z-index: auto;
  padding: 4px 4px 4px 10px; border-radius: 10px; background: #fff4e6; box-shadow: 0 1px 6px rgba(0,0,0,.18); font-size: 12.5px; }
#ofl-testbar.ofl-note span { flex: 1; }
#shell-notes > #ofl-updbar { display: flex; align-items: center; gap: 6px; padding: 4px 4px 4px 10px; border-radius: 10px;
  background: #e7f5ff; color: #0b3a66; box-shadow: 0 1px 6px rgba(0,0,0,.18); font: 600 12.5px/1.3 system-ui, -apple-system, sans-serif; }
#ofl-updbar span { flex: 1; min-width: 0; }
#ofl-updbar button { flex: none; min-height: 40px; border: 0; border-radius: 9px; cursor: pointer; font: 600 13px system-ui, -apple-system, sans-serif; }
#ofl-updbar button.u { padding: 0 11px; background: #1864ab; color: #fff; }
#ofl-updbar button.x { width: 36px; padding: 0; background: transparent; color: #495057; font-size: 15px; }
#ofl-updbar button[hidden] { display: none; }
#shell-notes > #ofl-updbar.done { background: #ebfbee; color: #2b8a3e; min-height: 30px; }`;
  function style() {
    if (document.getElementById("ofl-css")) return;
    const s = document.createElement("style"); s.id = "ofl-css"; s.textContent = CSS; document.head.appendChild(s);
  }
  // A note over the map for a few seconds ("No connection: ...")
  function toast(container, text, ms = 6000) {
    let el = container.querySelector(".ofl-net");
    if (!el) { el = document.createElement("div"); el.className = "ofl-net"; container.appendChild(el); }
    // under the page layout's bar and the notes under it, where they lie over the map (map_shell.js on a phone)
    let top = 10;
    const ct = container.getBoundingClientRect().top;
    for (const id of ["shell-top", "shell-notes"]) {
      const b = document.getElementById(id);
      if (b && b.offsetHeight && getComputedStyle(b).position === "fixed") top = Math.max(top, Math.round(b.getBoundingClientRect().bottom - ct + 8));
    }
    el.style.top = top + "px";
    el.textContent = text; el.style.display = "";
    clearTimeout(el._t); el._t = setTimeout(() => { el.style.display = "none"; }, ms);
  }
  // nearest named drainage to a point, to name a saved view ("view near Natchaug River")
  function nearName(lat, lon) {
    const ds = (window.DRAINS || (window.MAP3D || {}).drains || []).filter(d => d.lab && d.name);
    let best = null, bd = Infinity;
    ds.forEach(d => { const dd = (d.lab[0] - lat) ** 2 + ((d.lab[1] - lon) * Math.cos(lat * Math.PI / 180)) ** 2;
      if (dd < bd) { bd = dd; best = d.name; } });
    return best;
  }
  // the area's box, from its drainage divides (map3d_data.js); on the tiled maps the divides are in the tiles, and
  // map3d_core.js gives their bounds (tiles.py: tiles.view, [w, s, e, n])
  function areaBounds() {
    const D = window.MAP3D || {}, fs = (D.divides || {}).features || [];
    let s = 90, w = 180, n = -90, e = -180;
    fs.forEach(f => (f.geometry.type === "MultiLineString" ? f.geometry.coordinates.flat() : f.geometry.coordinates)
      .forEach(([x, y]) => { if (y < s) s = y; if (y > n) n = y; if (x < w) w = x; if (x > e) e = x; }));
    if (s < n) return [[s, w], [n, e]];
    const v = (D.tiles || {}).view;
    return v && v.length === 4 && v[1] < v[3] ? [[v[1], v[0]], [v[3], v[2]]] : null;
  }
  const zSel = (zs, b, z0, d0, d1, cap) => {
    const est = zs.map(z => [z, estimate(b, z0, z, d0, d1)]);
    const pick = [...est].reverse().find(([, e]) => e.bytes <= cap && e.n <= MAX_TILES) || est[0];
    return [est, pick[0]];
  };

  // ---- backups for other apps, loaded on first use: lib/streams/export.js (GPX/KML for Gaia GPS and onX) and
  // lib/streams/mappdf.js (a georeferenced map PDF of the view, for Avenza Maps or paper). Each defines its global with
  // open(ctx); ctx: {map, area, label, root, bounds: () => [[s, w], [n, e]] of the view on the screen (2D) or null,
  // online: () => whether there is a connection, note: (text, cls) => a line under the panel}. A row shows only where
  // the site lists the module (an area's offline.json, shared files) or a saved copy holds it.
  const TOOLS = [["export", "lib/streams/export.js", "StreamsExport", "Gaia GPS / onX",
                  "the creeks, falls and trailheads as GPX or KML", "Export"],
                 ["mappdf", "lib/streams/mappdf.js", "StreamsPDF", "Map PDF of this view",
                  "USGS topo with the creeks, for Avenza Maps or paper", "Make"]];
  const toolWait = {};
  function tool(name) {
    const t = TOOLS.find(x => x[0] === name);
    if (!t) return Promise.reject(new Error("no such tool"));
    if (window[t[2]]) return Promise.resolve(window[t[2]]);
    return toolWait[name] || (toolWait[name] = new Promise((ok, no) => {
      const s = document.createElement("script");
      s.src = ROOT + t[1];
      s.onload = () => window[t[2]] ? ok(window[t[2]]) : (delete toolWait[name], no(new Error("not loaded")));
      s.onerror = () => { delete toolWait[name]; s.remove(); no(new Error("offline")); };
      document.head.appendChild(s);
    }));
  }

  // panel(host, opts): host = the element the section goes in; opts.view() = the view's bounds [[s, w], [n, e]] or null
  // (the 3D map: none, its tilted view has no box), opts.label, opts.onSaved(), opts.map (the MapLibre map: the backups)
  function panel(host, opts) {
    style();
    const key = areaKey, box = areaBounds();
    const el = document.createElement("div");
    el.className = "ofl";
    host.appendChild(el);
    if (!key) return;
    if (!CAN) {
      el.innerHTML = `<div class="oh">Offline use</div><div class="odim">${HTTP ? "This browser can't keep maps for offline use."
        : "Open the maps on the website (alexanderswann.github.io/streams) to save them for offline use."}</div>`;
      return;
    }
    el.innerHTML = `<div class="oh">Offline use <small class="ost"></small></div>
      <div class="oready"><div class="orow"><div><b class="ort">Get ready for offline</b><div class="odim ors"></div></div>
        <button class="ob" data-act="ready">Get ready</button></div></div>
      <div class="oinst" hidden><b>First, put the app on your Home Screen</b><ol><li>Tap Share (the square with the arrow)</li>
        <li>Tap <b>Add to Home Screen</b></li><li>Open <b>Streams</b> from your Home Screen and tap Get ready there</li></ol>
        <div class="odim">A map saved in a Safari tab isn't in the app, and Safari clears it after 7 days unused; the Home
        Screen app keeps it.</div><a class="olink" data-act="anyway">Save in Safari anyway</a></div>
      <div class="oapp" hidden></div>
      ${opts.view ? `<div class="orow odet"><div><b>More detail here</b><div class="odim">this view to zoom <select class="ozv"></select>
        <span class="ozvs"></span></div></div><button class="ob alt" data-act="view">Save</button></div>
        <label class="ochk"><input type="checkbox" class="oimg"><span>with satellite (USGS imagery)<div class="odim oimgs"></div></span></label>`
        : `<div class="odim odet"><b>More detail here:</b> on the 2D map, the view on the screen to zoom 16</div>`}
      <div class="os">Or choose</div>
      <div class="orow"><div><b>This area's maps</b><div class="odim oa">2D and 3D maps, creek profiles, terrain shading</div></div>
        <button class="ob" data-act="area">Save</button></div>
      <div class="olist oas"></div>
      <div class="os">Topo base map (USGS)</div>
      <div class="orow"><div>Whole area to zoom <select class="oza"></select><div class="odim ozas"></div></div>
        <button class="ob alt" data-act="whole">Save</button></div>
      <div class="olist oreg"></div>
      <div class="oauto"></div>
      <div class="otools"></div>
      <div class="oprog"><div class="obar"><i></i></div><div class="orow"><span class="odim opt"></span>
        <button class="ob alt" data-act="cancel">Stop</button></div></div>
      <div class="odim omsg"></div>
      <div class="odim ofoot"></div>
`;
    const $ = s => el.querySelector(s);
    const msg = (t, cls) => { $(".omsg").className = "odim omsg" + (cls ? " " + cls : ""); $(".omsg").textContent = t || ""; };
    // pageBytes: the area's pages and small files a view's first save gets too, the area not saved (not its tile files)
    let L$ = null, meta = null, todoBytes = null, pageBytes = 0, upd = false, drawing = 0, plan = {big: false, kit: null};
    const tab = iOS && !standalone;   // a Safari tab on an iPhone: saving there is shown how to install the app first
    let anyway = false, resumed = false, readyRun = false, pc = -1;
    // the page's layout (map_shell.js, option A) shows where this map stands (the plan's P1 badges): a line under the
    // area's name in the sheet ("✓ Ready offline · Nov 30", "Not saved for offline", "No connection · saved Nov 30";
    // a tap opens this panel) and the menu entry's second line; a save in progress shows there too
    let shellAt = null, shellTries = 0;
    function shell(text, kind, note) {
      shellAt = [text, kind, note];
      const S = window.mapShell;
      if (!S) return;
      if (!S.on) { if (shellTries++ < 40) setTimeout(() => shell(...shellAt), 500); return; }
      S.status(text, kind); S.offlineNote(note);
    }
    // the whole area's choices: zooms 10 to 13, the largest under 60 MB picked
    const [aEst, aPick] = box ? zSel(AREA_Z, box, 6, 6, AREA_DEM, 60e6) : [[], null];
    $(".oza").innerHTML = aEst.map(([z, e]) => `<option value="${z}"${z === aPick ? " selected" : ""}>${z}</option>`).join("");
    const showA = () => { const e = aEst.find(([z]) => z === +$(".oza").value);
      $(".ozas").textContent = e ? `≈ ${MB(e[1].bytes)}, 3D terrain included` : ""; };
    $(".oza").onchange = showA; showA();
    // the view's choices (2D): zooms 13 to 16 over what is on the screen, the largest under 120 MB picked
    const showV = () => {
      if (!opts.view) return;
      const b = opts.view(), s = $(".ozv");
      const [est, pick] = zSel(VIEW_Z, b, 8, 8, VIEW_DEM, 120e6);
      const cur = +s.value || pick;
      s.innerHTML = est.map(([z, e]) => `<option value="${z}"${z === (est.some(x => x[0] === cur) ? cur : pick) ? " selected" : ""}` +
        `${e.n > MAX_TILES ? " disabled" : ""}>${z}</option>`).join("");
      const e = est.find(([z]) => z === +s.value);
      const d = window.StreamsTiles ? StreamsTiles.estimate(b) : null;
      $(".ozvs").textContent = e ? (e[1].n > MAX_TILES ? "· zoom in to save more detail"
        : `· ≈ ${MB(e[1].bytes + (d ? d.bytes + pageBytes : 0))}, ${d ? (pageBytes ? "the map's pages, " : "") + "the streams' data and " : ""}3D terrain included`) : "";
      $("[data-act=view]").disabled = !e || e[1].n > MAX_TILES;
      const ib = e ? imgBytes(b, 8, +s.value) : 0;
      $(".oimgs").textContent = e ? `≈ ${MB(ib)} more, used for the satellite choice with no connection` : "";
    };
    if (opts.view) {
      $(".ozv").onchange = () => { $(".ozvs").textContent = ""; showV(); }; showV();
      settings().then(st => { $(".oimg").checked = !!st.img; });
      $(".oimg").onchange = () => settings({img: $(".oimg").checked});
    }
    async function refresh(fetchList) {
      meta = await getMeta("area", key);
      if (fetchList) {
        draw();
        try { L$ = await Promise.race([list(key), sleep(8000).then(() => { throw new Error("slow"); })]); } catch (e) { L$ = null; }
      }
      return draw();
    }
    async function draw() {
      // each draw works from what it read at its start; only the newest one writes (the first, from the saved record
      // alone, can end after the one made once the site's list is in)
      const my = ++drawing, Lx = L$, mx = meta;
      const miss = Lx ? (await missing(key, Lx)).filter(f => !(mx && mx.lite && TILEFILE.test(f[0]))) : null;
      // a saved copy missing files (the phone cleared some, a save cut short) counts as one to update; with no
      // connection, the saved record's own list says what should be there
      let lost = 0;
      if (mx && !Lx) { const files = await caches.open(FILES);
        for (const [u, h] of Object.entries(mx.files || {})) if (!(await savedCopy(files, u, h))) lost++; }
      if (my !== drawing) return;
      todoBytes = miss ? miss.reduce((s, f) => s + f[1], 0) : null;
      const pb = !mx && miss ? miss.filter(f => !TILEFILE.test(f[0])).reduce((s, f) => s + f[1], 0) : 0;
      if (pb !== pageBytes) { pageBytes = pb; if (opts.view) showV(); }
      const total = Lx ? wanted(key, Lx).reduce((s, f) => s + f[1], 0) : mx && mx.bytes;
      upd = !!(mx && Lx && (Lx.version !== mx.version || miss.some(f => f[3] !== "root")));
      $(".ost").innerHTML = mx ? (upd ? `<span class="oup">update available</span>` : lost ? `<span class="oerr">incomplete</span>`
        : `<span class="ook">✓ saved</span>`) : "";
      $(".oa").innerHTML = mx && mx.lite ? `Saved for the views below only · ${MB(mx.bytes)}` +
          (Lx ? ` · the whole map: ${MB(wanted(key, Lx).reduce((s, f) => s + f[1], 0))}` : "") + (upd ? ` · <span class="oup">update available</span>` : "")
        : mx
        ? `Saved ${esc(day(mx.saved))} · ${MB(mx.bytes)}` + (upd ? ` · <span class="oup">update available: ${MB(todoBytes)}</span>`
          : lost ? ` · <span class="oerr">${lost} files missing: update it with a connection</span>` : Lx ? " · up to date" : "")
        : `2D and 3D maps, creek profiles, terrain shading · ${total ? MB(todoBytes != null ? todoBytes : total) : "size unknown offline"}`;
      const b = $("[data-act=area]");
      b.textContent = mx && !mx.lite ? (upd ? "Update" : "Remove") : mx && upd ? "Update" : "Save";
      b.classList.toggle("alt", !!mx && !mx.lite && !upd);
      b.disabled = (!mx || mx.lite) && !Lx;
      $(".oas").innerHTML = mx && upd ? `<div><span></span><a data-act="remove-area">Remove the saved copy</a></div>` : "";
      const have = new Set(Lx ? (Lx.shared || []).map(f => f[0]) : Object.keys((mx && mx.files) || {}).map(u => u.slice(ROOT.length)));
      const tl = TOOLS.filter(t => have.has(t[1]));
      $(".otools").innerHTML = tl.length ? `<div class="os">Backups for other apps</div>` + tl.map(t =>
        `<div class="orow"><div>${t[3]}<div class="odim">${t[4]}</div></div><button class="ob alt" data-act="tool" data-tool="${t[0]}">${t[5]}</button></div>`).join("") : "";
      const rec = await getMeta("tiles", key);
      await loadRegions();
      // Get ready (the plan's P2; the user: "Whole map + topo"): the map's files whole and the USGS topo to zoom 13
      // with terrain, or on a map whose kit passes BIG, the view on the screen with its data and topo to zoom 15
      const whole = rec && rec.regions.find(r => r.id === "area");
      const rview = rec ? rec.regions.filter(r => r.ready) : [];        // a big map's Get ready: the view it kept
      const readyWhole = !!(mx && !mx.lite && whole && whole.z >= 13), ready = readyWhole || !!(mx && rview.length);
      const missAll = Lx ? await missing(key, Lx) : null;
      const kit = missAll ? missAll.reduce((t, f) => t + f[1], 0) + (box && !(whole && whole.z >= 13) ? estimate(box, 6, 13, 6, AREA_DEM).bytes : 0) : null;
      plan = {big: kit != null && kit > BIG, kit};
      // the room the browser gives this site (on an iPhone most of the phone's free space, in the app as in Safari)
      const se = navigator.storage && navigator.storage.estimate ? await navigator.storage.estimate().catch(() => null) : null;
      const room = se && se.quota ? Math.max(0, se.quota - se.usage) : null;
      const rb = $("[data-act=ready], [data-act=selftest]");
      if (ready) {
        $(".ort").textContent = "✓ Ready offline";
        $(".ors").textContent = readyWhole ? `saved ${day(mx.saved)} · ${MB((mx.bytes || 0) + (whole.bytes || 0))} with the topo to zoom ${whole.z}`
          : `${rview.map(r => r.name).join(", ")} to zoom ${rview[0].z} · ${MB(rview.reduce((t, r) => t + (r.bytes || 0), 0))}` +
            ` · this map is big: More detail here keeps more places`;
        rb.dataset.act = "selftest"; rb.textContent = "Test offline now"; rb.classList.add("alt");
      } else {
        $(".ort").textContent = "Get ready for offline";
        $(".ors").textContent = tab && !anyway ? "Install the app first (it shows how)"
          : kit == null ? (net.on ? "" : "Needs a connection to save")
          : (plan.big ? `This map is big (≈ ${MB(kit)} whole): it keeps ${opts.view ? "the view on the screen" : "10 x 10 mi around the middle of the screen"} with its data and topo to zoom 15`
            : `≈ ${MB(kit)}: this map's data and pages, and the USGS topo base map to zoom 13`) +
            (!plan.big && room != null && kit > room ? ` · only ${MB(room)} of room left here: make room first` : "");
        rb.dataset.act = "ready"; rb.textContent = "Get ready"; rb.classList.remove("alt");
        rb.disabled = !Lx && !(tab && !anyway);
      }
      // a Get ready the page was closed in the middle of goes on, once, at the next opening with a connection
      const mk = await getMeta("ready", key);
      if (mk && ready) await putMeta("ready", key, null);
      else if (mk && !resumed && Lx && net.on && (!job || job.auto) && !(tab && !anyway) && Date.now() - mk.t < 7 * 864e5) {
        resumed = true; setTimeout(() => getReady(true), 0);
      }
      const ap = $(".oapp");      // Android: the browser's install prompt
      ap.hidden = !bip || standalone;
      if (!ap.hidden) ap.innerHTML = `<a class="olink" data-act="install">Install the app</a> <span class="odim">· it opens from the` +
        ` home screen like an app, with or without a connection</span>`;
      const nReg = rec ? rec.regions.length : 0, sd = mx && dayS(mx.saved);
      const [sT, sK, sN] = !net.on
        ? (mx && !mx.lite ? (lost ? ["No connection · the saved copy is incomplete", "warn", "incomplete"] : [`No connection · saved ${sd}`, "ok", `saved ${sd}`])
          : ready ? ["No connection · the view you got ready works", "ok", "view saved"]
          : nReg ? ["No connection · only the places you saved", "warn", "places saved"]
          : ["No connection · this map isn't saved", "warn", "not saved"])
        : ready && upd ? ["Ready offline · update available ›", "warn", "update available"]
        : ready ? [`✓ Ready offline · ${sd}`, "ok", "✓ Ready offline"]
        : mx && !mx.lite && (upd || lost) ? [`Saved ${sd} · ${lost ? "incomplete" : "update available"}`, "warn", lost ? "incomplete" : "update available"]
        : mx && !mx.lite ? [`Saved ${sd} · Get ready adds the topo ›`, "", `saved ${sd}`]
        : nReg ? ["Some places kept for offline · Get ready ›", "", "places kept"]
        : ["Not saved for offline · Get ready ›", "", ""];
      if (!job || job.auto) shell(sT, sK, sN);
      $(".oreg").innerHTML = (rec ? rec.regions : []).map(r => `<div><span>✓ ${esc(r.name)} to zoom ${r.z} · ${MB(r.bytes)}` +
        `${r.img ? " · with satellite" : ""}${r.auto ? ` · <span class="odim">kept by itself</span>` : ""}` +
        `${r.failed ? ` · <a data-act="retry" data-id="${esc(r.id)}" class="oerr">get the ${r.failed} missing tiles</a>` : ""}</span>` +
        `<a data-act="rm" data-id="${esc(r.id)}" title="Remove">Remove</a></div>`).join("");
      const st = await settings(), kept = await autoTotal();
      $(".oauto").innerHTML = `<div class="os">By itself</div>
        <label class="ochk"><input type="checkbox" data-set="keep"${st.keep ? " checked" : ""}><span>Keep what I look at and the
          area around me<div class="odim">up to ${MB(st.budget)} of all maps${kept ? ` · kept now: ${MB(kept)}` : ""}` +
          `${iOS && !standalone ? " · in the Home Screen app" : ""}</div></span></label>
        <label class="ochk"><input type="checkbox" data-set="update"${st.update ? " checked" : ""}><span>Update saved maps by
          themselves<div class="odim">up to ${MB(st.maxUpdate)}${tellsWifi() ? ", any size on Wi-Fi" : ""}; a bigger update
          asks first (a note over the map)</div></span></label>
        ${autoNote ? `<div class="odim oerr">${esc(autoNote)}</div>` : ""}`;
      if (upd && Lx && mx && net.on && !job) offerUpdate(Lx, mx, st);
      else if (!job && !(updState && updState.done)) updNote(null);
      if (se) $(".ofoot").textContent = `Kept on this device: ${MB(se.usage)}` + (room != null ? ` · room for ${MB(room)} more` : "");
      if (mx || (rec && rec.regions.length)) {
        const kept = await keepForGood(standalone);
        if (kept != null) $(".ofoot").textContent += kept ? " · kept for good ✓" : " · the phone may clear it if it runs short of space";
      }
      if (opts.onSaved) opts.onSaved();
    }
    // A saved map whose copy on the site differs: updated by itself where the switch is on and the update is no bigger
    // than its limit (any size on Wi-Fi, where the browser says so), once per version and page; else the note over the
    // map offers it, unless closed for this version. A map saved for its views gets its views' map data again too
    // where a tile file changed (the pages and the views' tiles stay one version). Online the page runs the site's copy
    // already (sw.js): the update is for use with no connection
    async function updatePlan(Lx, mx) {
      const rec = await getMeta("tiles", key);
      // the views' map data again only where a tile file changed (or the save is from before the hashes were kept)
      const now = tileHashes(Lx), was = mx.tiles;
      const changed = !was || Object.keys(now).some(f => now[f] !== was[f]);
      const views = mx.lite && changed && window.StreamsTiles ? (rec ? rec.regions.filter(r => r.data) : []) : [];
      return {views, bytes: (todoBytes || 0) + views.reduce((t, r) => t + StreamsTiles.estimate(r.b).bytes, 0)};
    }
    let updErr = "", offering = null, updRun = false;
    function offerUpdate(Lx, mx, st) {     // one at a time (a draw can start while the last one's offer is deciding)
      return offering || (offering = (async () => {
        const p = await updatePlan(Lx, mx), tag = key + "@" + Lx.version;
        if (st.update && !updTried.has(tag) && p.bytes <= (onWifi() ? Infinity : st.maxUpdate)) {
          updTried.add(tag);
          offering = null;
          return updateSaved(Lx, mx, p, true);
        }
        if ((await getMeta("updnote", key)) === Lx.version) return updNote(null);
        updNote({text: (updErr ? updErr + " " : "") + (Lx.version !== mx.version
                  ? `This map was updated · your saved copy is from ${dayS(mx.saved)}` : "Your saved copy of this map is missing files"),
                 button: `Update · ${MB(p.bytes)}`, close: true,
                 go: () => updateSaved(Lx, mx, p, false),
                 shut: () => { updNote(null); putMeta("updnote", key, Lx.version).catch(() => {}); }});
      })().finally(() => { offering = null; }));
    }
    async function updateSaved(Lx, mx, p, auto) {
      updErr = "";
      updRun = !auto;
      try { await run(async j => {
        try {
          const r = await saveArea(key, mx.lite ? null : opts.label, j, mx.lite);
          for (const v of p.views) await StreamsTiles.saveView(v.b, j);
          const old = await runsSaved();      // this page runs its saved copy (the network didn't answer it)
          msg(`Saved copy updated${auto ? " by itself" : ""}: ${MB(r.fetched)} downloaded.` +
              (old ? " Reload the page to see the new maps." : ""), "ook");
          if (!auto || old) {
            updNote({text: "✓ Your saved copy is up to date" + (old ? ": reload the page to see the new maps" : ""), done: true, close: false});
            setTimeout(() => { if (updState && updState.done) updNote(null); }, 6000);
          }
        } catch (e) { updErr = e && e.name === "AbortError" ? "" : why(e); throw e; }
      }); } finally { updRun = false; }
    }
    const bar = (done, total, what) => {
      $(".obar i").style.width = (total ? Math.min(100, done / total * 100) : 0).toFixed(1) + "%";
      $(".opt").textContent = what === "store" ? "Storing on this device…" : what === "maps" ? `Saving ${MB(done)} of ${MB(total)} · keep this page open`
        : `Saving tiles: ${done.toLocaleString("en-US")} of ${total.toLocaleString("en-US")} · keep this page open`;
      if (job && !job.auto) {            // the sheet's line and the menu say it too (the panel may be closed)
        const p = total ? Math.floor(Math.min(1, done / total) * 100) : 0;
        if (p !== pc) { pc = p; shell(`${readyRun ? "Getting ready for offline" : "Saving for offline"}: ${what === "tiles" ? "base map" : "map data"} ${p}% · keep the app open`, "", `saving… ${p}%`); }
        // the note over the map, when the update is the one it offered
        if (updRun && updState && !updState.done) updNote({text: `Updating your saved copy… ${what === "store" ? 100 : p}%`, button: null, close: false});
      }
    };
    // Get ready (the plan's P2; the user: "Whole map + topo"): the map's files whole and the USGS topo to zoom 13 with
    // terrain, or, on a map whose kit passes BIG, the view on the screen with its data and topo to zoom 15. A mark kept
    // with the saved records ("ready/<area>", gone when it ends or is stopped) lets the next opening go on with it when
    // the page was closed half-way; the files it had already checked aren't downloaded again (saveArea's staging cache,
    // saveTiles's tiles)
    async function getReady(again) {
      await putMeta("ready", key, {t: Date.now()});
      readyRun = true;
      try {
        await run(async j => {
          if (again) msg("Going on with Get ready, stopped before it was done…");
          try {
            if (!plan.big) {
              await saveArea(key, opts.label, j);
              if (box) await saveTiles(key, {id: "area", name: "Whole area", b: box, z0: 6, z: 13, d0: 6, dz: AREA_DEM}, j);
            } else {
              const mc = opts.map && opts.map.getCenter();
              const b = opts.view ? opts.view() : mc ? boxAround(mc.lat, mc.lng, KEEP_MI) : null;
              if (!b) throw new Error("no view on the screen");
              const c = [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2], nm = nearName(c[0], c[1]), st = await settings();
              await saveTiles(key, {id: "v" + Date.now().toString(36), name: nm ? "View near " + nm : "View", b, z0: 8, z: 15,
                                    d0: 8, dz: VIEW_DEM, data: !!window.StreamsTiles, img: !!st.img, ready: true}, j);
            }
          } catch (e) { if (e && e.name === "AbortError") await putMeta("ready", key, null); throw e; }
          await putMeta("ready", key, null);
          const kept = await keepForGood(true);
          msg("Ready offline ✓" + (kept === false ? " (the phone may clear it if it runs short of space)" : "") +
              ". Check it with Test offline now.", "ook");
          refresh(true);
        });
      } finally { readyRun = false; }
    }
    async function run(fn) {
      if (job && job.auto) { job.cancel(); await autoBusy; }
      if (job) return;
      msg(""); pc = -1;
      el.classList.add("busy"); bar(0, 0, "maps");
      const pr = $(".oprog");
      if (pr.scrollIntoView) pr.scrollIntoView({block: "nearest"});     // the bar, its words and Stop in sight
      const j = startJob("save", bar);
      try { await fn(j); } catch (e) { msg(why(e), "oerr"); }
      finally { endJob(); el.classList.remove("busy"); await refresh(false).catch(() => {}); }
    }
    el.addEventListener("change", e => {
      const i = e.target.closest("[data-set]");
      if (i) settings({[i.dataset.set]: i.checked}).then(() => refresh(false));
    });
    el.addEventListener("click", async e => {
      const a = e.target.closest("[data-act]");
      if (!a || a.disabled) return;
      e.preventDefault(); e.stopPropagation();
      const act = a.dataset.act;
      if (act === "cancel") { if (job) job.cancel(); return; }
      if (act === "anyway") { anyway = true; $(".oinst").hidden = true; draw(); return; }
      if (tab && !anyway && (act === "ready" || act === "whole" || act === "view" || (act === "area" && !(meta && !upd)))) {
        $(".oinst").hidden = false; if ($(".oinst").scrollIntoView) $(".oinst").scrollIntoView({block: "nearest"}); return;
      }
      if (act === "selftest") { await setTest(true); location.href = location.pathname + "?selftest" + location.hash; return; }
      if (act === "ready") { await getReady(false); return; }
      if (act === "install") {
        const p = bip; bip = null;
        if (p) { try { p.prompt(); await p.userChoice; } catch (err) { /* dismissed */ } }
        draw(); return;
      }
      if (act === "tool") {
        msg("");
        try {
          const m = await tool(a.dataset.tool);
          await m.open({map: opts.map || null, area: key, label: opts.label, root: ROOT, bounds: opts.view || (() => null),
                        online: () => net.on, note: msg});
        } catch (err) { msg(net.on ? "That didn't load: try again." : "It needs a connection the first time.", "oerr"); }
        return;
      }
      if (act === "area" && meta && !upd) await confirmRemove();
      else if (act === "area") await run(async j => {
        const was = meta && !meta.lite;
        const r = await saveArea(key, opts.label, j);
        // online the page runs the site's copy already (sw.js); one running its saved copy shows the update at a reload
        msg(was ? `Saved copy updated (${MB(r.fetched)} downloaded).` + ((await runsSaved()) ? " Reload the page to see the new maps." : "")
          : `Saved: ${MB(r.bytes)}${r.fetched < r.bytes ? ` (${MB(r.fetched)} downloaded)` : ""}. It opens without a connection now.`, "ook");
        refresh(true);
      });
      else if (act === "remove-area") await confirmRemove();
      else if (act === "whole" && box) await run(async j => {
        const z = +$(".oza").value;
        const r = await saveTiles(key, {id: "area", name: "Whole area", b: box, z0: 6, z, d0: 6, dz: AREA_DEM}, j);
        msg(`Base map saved: ${r.n.toLocaleString("en-US")} tiles, ${MB(r.bytes)} downloaded` + (r.failed ? `; ${r.failed} didn't load (try again later)` : "") + ".", r.failed ? "oerr" : "ook");
      });
      else if (act === "view" && opts.view) await run(async j => {
        const b = opts.view(), z = +$(".ozv").value, c = [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2];
        const nm = nearName(c[0], c[1]);
        const r = await saveTiles(key, {id: "v" + Date.now().toString(36), name: nm ? "View near " + nm : "View", b, z0: 8, z,
                                        d0: 8, dz: VIEW_DEM, data: !!window.StreamsTiles, img: $(".oimg").checked}, j);
        refresh(true);
        msg(`View saved: ${r.n.toLocaleString("en-US")} tiles, ${MB(r.bytes)} downloaded` + (r.failed ? `; ${r.failed} didn't load (try again later)` : "") + ".", r.failed ? "oerr" : "ook");
      });
      else if (act === "rm") { if (!job) { await removeRegion(key, a.dataset.id); msg("Removed."); refresh(false); } }
      else if (act === "retry") await run(async j => {
        const r0 = ((await getMeta("tiles", key)) || {regions: []}).regions.find(r => r.id === a.dataset.id);
        if (!r0) return;
        const r = await saveTiles(key, r0, j);
        msg(r.failed ? `${r.failed} tiles still didn't load: try again later.` : "All tiles saved.", r.failed ? "oerr" : "ook");
      });
    });
    async function confirmRemove() {
      if (job || !confirm("Remove the saved copy of this area's maps from this device? The base maps saved for it stay.")) return;
      await removeArea(key); msg("Removed."); refresh(false);
    }
    refresh(true);
    onNet(on => { if (on) refresh(true); });
    return {refresh: () => refresh(false), showView: showV, note: t => { if (!job || job.auto) $(".opt").textContent = t;
      el.classList.toggle("auto", !!t); }};
  }

  // ---- the 2D area map (06_map.py: after initDrainageMap) ----
  function map2d(map, ctrl) {
    style();
    const all = ctrl._layers;
    const isTopo = l => l && /USGSTopo/.test(l._url || "");
    const isFar = l => l && /arcgisonline\.com|opentopomap\.org/.test(l._url || "");    // Esri, OpenTopoMap: never kept
    const topo = (all.find(o => !o.overlay && isTopo(o.layer)) || {}).layer;
    const relief = (all.find(o => o.overlay && o.layer.getLayers && o.layer.getLayers().some(l => /hillshade\.png$/.test(l._url || ""))) || {}).layer;
    // the section, under the layer list (Leaflet rebuilds only the lists above it)
    const section = document.createElement("div");
    ctrl._section.appendChild(section);
    L.DomEvent.disableClickPropagation(section);
    const view = () => { const b = map.getBounds(); return [[b.getSouth(), b.getWest()], [b.getNorth(), b.getEast()]]; };
    const p = panel(section, {view, label: (window.LBL || {}).title});
    if (p && p.showView) map.on("moveend", () => p.showView());
    // the header's "Offline" link: straight to the section
    const head = ctrl.getContainer().querySelector(".lyh b");
    if (head && CAN && areaKey) {
      const a = document.createElement("a");
      a.href = "#"; a.className = "ofl-go"; a.textContent = "Offline ↓";
      a.style.cssText = "font-weight:600;font-size:11px;color:#1864ab;margin-left:8px;text-decoration:none";
      head.after(a);
      L.DomEvent.on(a, "click", e => { L.DomEvent.stop(e); section.scrollIntoView({block: "start", behavior: "smooth"}); });
    }
    // offline: the saved topo with our own terrain shading; the far layers greyed out until the network is back
    let undo = null;
    const grey = () => ctrl._layerControlInputs.forEach(inp => {
      const o = ctrl._getLayer(inp.layerId);
      if (!o) return;
      const off = !net.on && isFar(o.layer);
      inp.disabled = off;
      const lab = inp.closest("label");
      if (lab) { lab.classList.toggle("ofl-off", off); lab.title = off ? "Needs a connection" : ""; }
    });
    const rebuild = ctrl._update;
    ctrl._update = function () { const r = rebuild.apply(this, arguments); grey(); return r; };
    const outlines = L.layerGroup();
    function apply(on) {
      if (!on && !undo) {
        undo = {base: null, over: [], relief: false, opacity: null};
        const base = all.find(o => !o.overlay && map.hasLayer(o.layer));
        if (topo && base && isFar(base.layer)) { undo.base = base.layer; map.removeLayer(base.layer); map.addLayer(topo); }
        all.filter(o => o.overlay && isFar(o.layer) && map.hasLayer(o.layer)).forEach(o => { undo.over.push(o.layer); map.removeLayer(o.layer); });
        if (relief && !map.hasLayer(relief)) { undo.relief = true; map.addLayer(relief); }
        if (relief) { undo.opacity = relief.getLayers().map(l => l.options.opacity);
                      relief.getLayers().forEach(l => l.setOpacity && l.setOpacity(0.3)); }   // over the topo
        if (topo) coarser(topo);
        loadRegions().then(rs => { outlines.clearLayers();
          rs.filter(r => r.id !== "area").forEach(r => L.rectangle(r.b, {color: "#1864ab", weight: 1.2, dashArray: "5 5", fill: false,
            interactive: false}).addTo(outlines)); });
        outlines.addTo(map);
        toast(map.getContainer(), "No connection: saved topo map and our terrain shading");
      } else if (on && undo) {
        const u = undo; undo = null;
        if (u.base && map.hasLayer(topo)) { map.removeLayer(topo); map.addLayer(u.base); }
        u.over.forEach(l => map.addLayer(l));
        if (relief) {
          if (u.opacity) relief.getLayers().forEach((l, i) => l.setOpacity && l.setOpacity(u.opacity[i]));
          if (u.relief) map.removeLayer(relief);
        }
        if (topo) finer(topo);
        map.removeLayer(outlines);
        toast(map.getContainer(), "Back online", 2500);
      }
      grey();
    }
    onNet(apply);
    standaloneLinks();
    return {apply};
  }
  // Where the zoom on the screen isn't saved, the topo layer shows the nearest coarser saved tile, enlarged (a whole
  // area kept to zoom 13 still reads at zoom 15). Only while offline: online the layer is Leaflet's own.
  function coarser(layer) {
    if (layer._oflTile) return;
    layer._oflTile = layer.createTile;
    layer.createTile = function (c, done) {
      const div = document.createElement("div"), img = document.createElement("img"), size = this.getTileSize();
      img.alt = ""; img.setAttribute("role", "presentation");
      img.style.cssText = "position:absolute;left:0;top:0;max-width:none;max-height:none";
      div.style.overflow = "hidden"; div.appendChild(img);
      // the zooms to try: this one, then those saved at this spot, coarsest last
      const lon = (c.x + 0.5) / 2 ** c.z * 360 - 180, n = Math.PI - 2 * Math.PI * (c.y + 0.5) / 2 ** c.z;
      const lat = 180 / Math.PI * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)));
      const zs = [c.z, ...new Set(REGIONS.filter(r => lat >= r.b[0][0] && lat <= r.b[1][0] && lon >= r.b[0][1] && lon <= r.b[1][1])
        .map(r => Math.min(r.z, c.z - 1)).filter(z => z >= 0).sort((a, b) => b - a))];
      let i = 0;
      const show = () => {
        const z = zs[i], k = 2 ** (c.z - z), x = Math.floor(c.x / k), y = Math.floor(c.y / k);
        img.style.width = size.x * k + "px"; img.style.height = size.y * k + "px";
        img.style.left = -(c.x - x * k) * size.x + "px"; img.style.top = -(c.y - y * k) * size.y + "px";
        img.src = L.Util.template(this._url, L.Util.extend({}, this.options, {x, y, z, s: this._getSubdomain ? this._getSubdomain({x, y}) : "a"}));
      };
      img.onload = () => done(null, div);
      img.onerror = () => { if (++i < zs.length) show(); else done(new Error("not saved"), div); };
      show();
      return div;
    };
    layer.redraw();
  }
  function finer(layer) {
    if (!layer._oflTile) return;
    layer.createTile = layer._oflTile; delete layer._oflTile;
    layer.redraw();
  }

  // ---- the 3D map (map3d.html, after the map is made) ----
  // opts: {setBase(key), labels(on), host: the element of the layer panel the section goes in}
  // ---- "Test offline now" (the plan's P2): the page is opened again as with no connection (the test switch, set before
  // it goes) and checks what a trip needs here: the page and its map from the saved copy, a creek's whole record and
  // route, the creek profiles, the topo and terrain at the middle of the screen, a GPS fix. "Done" turns the switch off
  // (?offline-test=0, which sw.js reads too, so no page can be left in the test) ----
  async function selfTest(map, key) {
    const out = [], add = (name, ok, hint) => out.push({name, ok, hint});
    add("This page, from the saved copy", true);
    await new Promise(r => { if (map.loaded()) r(); else map.once("idle", r); });
    await sleep(2500);
    const fs = map.getLayer("streams") ? map.queryRenderedFeatures({layers: ["streams"]}) : [];
    add("The streams on the screen", fs.length > 0, "Get ready, or More detail here, where you'll be");
    let rec = null;
    try {
      const f = fs.slice().sort((a, b) => (b.properties.fs || 0) - (a.properties.fs || 0))[0];
      if (f && window.StreamsTiles) rec = await Promise.race([StreamsTiles.full("streams", f.properties, f.id), sleep(8000).then(() => null)]);
    } catch (e) { rec = null; }
    add("A creek's details and its route", !!(rec && rec.rt), "Save this map or view again with a connection");
    const files = await caches.open(FILES);
    add("Creek profiles", !!(await files.match(href(key + "/profiles.html"))), "Save the whole map (Get ready)");
    const c = map.getCenter(), t = (tpl, z) => tpl.replace("{z}", z).replace("{x}", tx(c.lng, z)).replace("{y}", ty(c.lat, z));
    const tiles = await caches.open(TILES);
    add("USGS topo base map here", !!(await tiles.match(t(TOPO, 13), {ignoreVary: true})), "Get ready, or More detail here for this spot");
    add("3D terrain here", !!((await tiles.match(t(DEM, 10), {ignoreVary: true})) || (await tiles.match(t(DEM, 12), {ignoreVary: true}))),
        "Get ready, or More detail here for this spot");
    let gps = "Allow location for this app, then test again", gpsOk = false;
    try {
      const p = navigator.permissions ? await navigator.permissions.query({name: "geolocation"}) : null;
      if (!p || p.state !== "denied") gps = await new Promise(r => navigator.geolocation.getCurrentPosition(
        pos => { gpsOk = true; r(`a fix, within ${Math.round(pos.coords.accuracy * 3.28084)} ft`); },
        () => r("no fix yet: outdoors it needs a minute of open sky"), {timeout: 15000, maximumAge: 60000}));
    } catch (e) { /* no geolocation */ }
    add("Your location (GPS)", gpsOk, gps);
    style();
    const card = document.createElement("div"), bad = out.filter(o => !o.ok).length;
    card.className = "ofl-test";
    card.innerHTML = `<b>${bad ? "Not all ready for no connection" : "Ready for no connection ✓"}</b>` +
      out.map(o => `<div class="${o.ok ? "ook" : "oerr"}">${o.ok ? "✓" : "✗"} ${esc(o.name)}` +
        `${o.hint && (!o.ok || o.name.startsWith("Your")) ? `<div class="odim">${esc(o.hint)}</div>` : ""}</div>`).join("") +
      `<button class="ob">Done: back to normal</button>`;
    document.body.appendChild(card);
    card.querySelector("button").onclick = () => { location.href = location.pathname + "?offline-test=0" + location.hash; };
    window.__offlineSelfTest = out;     // tests read it
  }

  function map3d(map, opts) {
    style();
    const host = opts.host || document.body;
    const sec = document.createElement("div");
    host.appendChild(sec);
    const P = panel(sec, {label: ((window.MAP3D || {}).lbl || {}).title, view: opts.view, map});
    if (P) panels.push(P);
    // the last map you had open (the Home Screen app goes back to it: LAST)
    const remember = () => setTimeout(() => lsSet(LAST, {u: location.pathname + location.hash, area: areaKey, t: Date.now()}), 60);
    map.on("moveend", remember); remember();
    if (q.has("selftest")) selfTest(map, areaKey);
    // by itself: the view you stop on, and the area around you (at opening and every 10 minutes)
    let still = null;
    const look = () => { clearTimeout(still); still = setTimeout(() => {
      if (map.getZoom() < 11) return;
      const c = map.getCenter();
      autoKeep(areaKey, c.lat, c.lng, "view");
    }, KEEP_IDLE); };
    map.on("movestart", () => clearTimeout(still));
    map.on("moveend", look);
    look();
    here(areaKey);
    setInterval(() => { if (!document.hidden) here(areaKey); }, 600e3);
    let undo = null, satZ = 0;
    // with no connection the satellite choice stays where a view was saved with satellite: USGS imagery is drawn
    // over Esri's (which can't be kept), while that choice is picked
    const showImg = () => {
      const want = !net.on && satZ > 0;
      if (want && !map.getSource("ofl-img")) {
        map.addSource("ofl-img", {type: "raster", tiles: [IMG], tileSize: 256, maxzoom: satZ,
                                  attribution: "USDA, USGS The National Map: Orthoimagery"});
        map.addLayer({id: "base-ofl-img", type: "raster", source: "ofl-img", layout: {visibility: "none"}},
                     map.getLayer("base-topo") ? "base-topo" : undefined);
      }
      if (!map.getLayer("base-ofl-img")) return;
      const sat = (document.querySelector("input[name=base]:checked") || {}).value === "sat";
      map.setLayoutProperty("base-ofl-img", "visibility", want && sat ? "visible" : "none");
    };
    document.querySelectorAll("input[name=base]").forEach(r => r.addEventListener("change", showImg));
    onNet(async on => {
      const rec = on ? null : await getMeta("tiles", areaKey);
      satZ = rec ? rec.regions.filter(r => r.img).reduce((m, r) => Math.max(m, r.z), 0) : 0;
      const far = [...document.querySelectorAll("input[name=base]")].filter(r => r.value !== "topo" && !(satZ && r.value === "sat"));
      [...document.querySelectorAll("input[name=base]")].forEach(r => { if (!far.includes(r) && r.value !== "topo") {
        r.disabled = false; const l = r.closest("label"); if (l) l.classList.remove("ofl-off"); } });
      far.forEach(r => { r.disabled = !on; const l = r.closest("label"); if (l) l.classList.toggle("ofl-off", !on); });
      const lbl = document.getElementById("lbl");
      if (lbl) { lbl.disabled = !on; const l = lbl.closest("label"); if (l) l.classList.toggle("ofl-off", !on); }
      if (!on && !undo) {
        const cur = document.querySelector("input[name=base]:checked");
        undo = {base: cur ? cur.value : null, labels: lbl ? lbl.checked : null};
        if (cur && cur.value !== "topo" && !(satZ && cur.value === "sat")) opts.setBase("topo");
        if (lbl && lbl.checked) { lbl.checked = false; opts.labels(false); }
        const regions = await loadRegions(), b = map.getBounds();
        const dem = regions.some(r => r.dz && r.b[0][0] <= b.getNorth() && r.b[1][0] >= b.getSouth() && r.b[0][1] <= b.getEast() && r.b[1][1] >= b.getWest());
        if (!dem && map.getTerrain && map.getTerrain()) { undo.terrain = map.getTerrain(); map.setTerrain(null); }
        toast(map.getContainer(), (dem ? "No connection: saved topo map and terrain"
          : "No connection, and no terrain saved here: the map is flat") + (satZ ? "; satellite where you saved it" : ""), dem ? 6000 : 9000);
      } else if (on && undo) {
        const u = undo; undo = null;
        if (u.base && u.base !== "topo") opts.setBase(u.base);
        if (lbl && u.labels) { lbl.checked = true; opts.labels(true); }
        if (u.terrain) map.setTerrain(u.terrain);
        toast(map.getContainer(), "Back online", 2500);
      }
      showImg();
    });
    standaloneLinks();
  }

  // ---- the map of all areas (13_overview.py) ----
  // opts: {topo, far: [layers that need a connection], buttons: the list's buttons (data-i: the area's index)}
  // The marks (the plan's P1 badges): "✓ Ready offline · Nov 30" (the map whole with its topo, or a big map's Get ready
  // view), "✓ saved", "✓ places saved" (views only); with no connection the maps not saved are greyed. The phone's list
  // (#start, option A) is drawn again when sorted by distance: 13_overview.py sends "start-cards" then
  function overview(map, areas, opts) {
    style();
    let undo = null;
    const mark = async () => {
      if (!CAN) return;
      const saved = Object.fromEntries((await allMeta("area")).map(m => [m.area, m]));
      const regs = Object.fromEntries((await allMeta("tiles")).map(m => [m.area, m.regions || []]));
      opts.buttons = [...new Set([...(opts.buttons || []).filter(b => b.isConnected), ...document.querySelectorAll("#start .a[data-i]")])];
      opts.buttons.forEach(bn => {
        const a = areas[+bn.dataset.i];
        if (!a) return;
        const m = saved[a.key], rs = regs[a.key] || [], card = !!bn.closest("#start");
        bn.classList.toggle("ofl-off", !net.on && !m);
        let s = bn.querySelector(".ofl-b");
        if (!m) { if (s) s.remove(); return; }
        if (!s) {
          s = document.createElement("span"); s.className = "ofl-b";
          if (card) { s.style.cssText = "display:block;color:#2b8a3e;font-size:13px;font-weight:600"; (bn.querySelector("small") || bn.querySelector("b")).after(s); }
          else { s.style.cssText = "float:right;color:#2b8a3e;font-size:11px;font-weight:600"; bn.querySelector("b").after(s); }
        }
        const ready = (!m.lite && rs.some(r => r.id === "area" && r.z >= 13)) || rs.some(r => r.ready);
        s.textContent = ready ? `✓ Ready offline · ${dayS(m.saved)}` : m.lite ? "✓ places saved" : "✓ saved";
        s.title = "Saved for offline use " + day(m.saved);
      });
    };
    mark();
    document.addEventListener("start-cards", mark);
    onNet(on => {
      mark();
      const sl = document.querySelector("#start .areas");
      if (sl) {
        let n = document.querySelector("#start .ofl-sn");
        if (!n) { n = document.createElement("p"); n.className = "ofl-sn"; n.style.cssText = "margin:0 0 8px;color:#b35c00;font-size:13px"; sl.before(n); }
        n.textContent = "No connection: the maps marked saved open; the others need a connection.";
        n.hidden = on;
      }
      if (!on && !undo) {
        undo = opts.far.filter(l => map.hasLayer(l));
        undo.forEach(l => map.removeLayer(l));
        if (opts.topo && !map.hasLayer(opts.topo)) map.addLayer(opts.topo);
        // the list, folded at first on a phone, opens: the saved areas are marked in it
        const list = document.querySelector(".panel .list");
        if (list && list.style.display === "none") { const h = document.querySelector(".panel h1"); if (h) h.click(); }
        toast(map.getContainer(), "No connection: the areas marked saved open from the list");
      } else if (on && undo) {
        if (undo.length && opts.topo && map.hasLayer(opts.topo) && !undo.includes(opts.topo)) map.removeLayer(opts.topo);
        undo.forEach(l => map.addLayer(l)); undo = null;
      }
    });
    standaloneLinks();
    return {mark};
  }

  // ---- in the Home Screen app, the site's links open in the app ----
  // (a link with target=_blank, as the stream popups' "Open <creek> profile ↗", would leave the app for Safari, where
  // nothing is saved); and a page opened that way gets a way back
  let linksDone = false;
  function standaloneLinks() {
    if (linksDone || !standalone) return;
    linksDone = true;
    document.addEventListener("click", e => {
      const a = e.target.closest && e.target.closest("a[target=_blank]");
      if (!a || !a.href || !a.href.startsWith(ROOT) || e.defaultPrevented) return;
      e.preventDefault();
      location.href = a.href;
    }, true);
  }
  function page() {     // a page with no map of its own (profiles.html)
    standaloneLinks();
    if (standalone && history.length > 1 && !document.getElementById("ofl-back")) {
      const b = document.createElement("a");
      b.id = "ofl-back"; b.href = "#"; b.textContent = "‹ Back to the map";
      b.style.cssText = "position:fixed;z-index:50;left:10px;bottom:14px;background:#1864ab;color:#fff;border-radius:16px;" +
        "padding:6px 12px;font:600 13px system-ui,-apple-system,sans-serif;text-decoration:none;box-shadow:0 1px 6px rgba(0,0,0,.3)";
      b.onclick = e => { e.preventDefault(); history.back(); };
      (document.body ? Promise.resolve() : new Promise(r => addEventListener("DOMContentLoaded", r))).then(() => document.body.appendChild(b));
    }
  }

  window.StreamsOffline = {map2d, map3d, overview, page, check, onNet, yieldTo, test: setTest, root: ROOT, area: areaKey, tool,
                           auto: {settings, keep: autoKeep, here, busy: () => autoBusy, total: autoTotal,
                                  reset: () => { autoRuns = []; updTried.clear(); }},   // reset: tests (the hourly limits)
                           net: () => net.on, canSave: CAN,
                           saved: async key => !!(CAN && await getMeta("area", key || areaKey))};   // (map_gauges.js)
})();

// ---- visits (the user, 2026-12-28: "i also want to see who visits my site") ----
// Counted with GoatCounter (docs/visits-and-sign-in.md: why it, what it shows, the steps to make the account), here
// because every page of the site loads this file, and gets the site's own copy of it at each visit. While SITE is empty
// nothing is counted and nothing is asked of anyone. It counts visits, pages, places and kinds of device; it can't say
// who a person is.
// What is sent, once per page opened, to https://<SITE>.goatcounter.com/count: the page's address without what follows
// "?" or "#" (a map's address says where the visitor is looking, and a pin's name: neither is sent), its title, the
// screen's size, and the page of another site the visitor came from, without its "?" and "#". No cookie, nothing kept in
// the browser but the switch below, no script of theirs. Not counted: a browser that asks not to be tracked, a robot, a
// page opened with no connection or from another place than the site, and a browser that said so: opening any page of
// the site with #dont-count-me at the end of its address stops it there, #count-me starts it again.
(function () {
  const SITE = "";                  // the account's name at GoatCounter: "mymaps" for mymaps.goatcounter.com
  const HOST = "alexanderswann.github.io", OFF = "streams.nocount";
  const has = w => location.hash.split(/[#&]/).includes(w);
  try {
    if (has("dont-count-me")) { localStorage.setItem(OFF, "1"); alert("Visits from this browser are no longer counted."); }
    if (has("count-me")) { localStorage.removeItem(OFF); alert("Visits from this browser are counted again."); }
    if (localStorage.getItem(OFF)) return;
  } catch (e) { /* storage blocked: counted like any visit */ }
  if (!SITE || location.hostname !== HOST || navigator.onLine === false || navigator.webdriver ||
      navigator.globalPrivacyControl || navigator.doNotTrack === "1") return;
  const send = () => {
    let from = "";
    try { const r = new URL(document.referrer); if (r.host !== location.host) from = r.origin + r.pathname; } catch (e) { /* none */ }
    const q = new URLSearchParams({p: location.pathname, t: document.title, r: from, s: [screen.width, screen.height, devicePixelRatio || 1].join(","),
                                   rnd: Math.random().toString(36).slice(2, 8)});
    new Image().src = `https://${SITE}.goatcounter.com/count?${q}`;        // (their documented address for a page's own count)
  };
  if (document.readyState === "complete") send(); else addEventListener("load", send, {once: true});
})();
