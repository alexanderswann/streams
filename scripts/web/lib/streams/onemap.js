// One map for everything (the user, 2026-12-29: "i want to not use leaflet at all, i want it all to be map libre, the
// zooming into a region is clunky and i want to fix that"). Until then the front page was a map of its own (Leaflet, 21 MB)
// that loaded a region's page once you had zoomed in far enough: a new page, a blank screen, a new map.
//
// Now one MapLibre map lives as long as the page does, whichever page was opened first, and what is in it changes:
//   the country    overview.pmtiles (frontmap.py): every region's outlines, main rivers, long trail, drainage names;
//   the creeks     near a region, and around the one that is open, each region's creeks, lakes and drainages from its own
//                  map.pmtiles, drawn as its map first shows them, or, beside an open region, as that one is set now
//                  (colours, filters): the "twins";
//   the region     the full map of the region you are in: its page's own code, run on this map.
// A region opens once it about fills the screen, when the map has come to rest, and closes when you zoom well out of it or
// move on into the next. Its creeks are on the screen before it opens and after it closes, from the same tiles, so opening
// and closing it only adds and takes away what is around them: its panels, names, trails, cards.
//
// How a region runs here. Its page (<region>/stream_map.html: pages.py) is the program: opened by its own address it runs
// as any page; entered from the map, enter() below fetches the page, puts its panels into this document and runs its
// scripts. Either way map3d.html asks regionMap() for its map and gets a stand-in for the one map (standIn): its sources and
// layers go in under the region's own name ("la/streams"), and everything it does to the map, the document and the window
// is written down in its record (Region), so leaving takes all of it out again. Code of a region that is gone and still
// runs (a download that came in late) talks to a stand-in that does nothing.
//
// The address is always that of the region you are in (<region>/stream_map.html#lat,lon,zoom...), or the front page's, so a
// link, a reload and Back work as before. Every old link works: it opens that page.
// Phones: one map in memory, not one a region, and never a page load between two regions.
(function () {
  "use strict";
  if (window.StreamsOne) return;
  const ROOT = document.currentScript.src.replace(/lib\/streams\/onemap\.js([?#].*)?$/, "");
  const at = location.href.split(/[?#]/)[0], rest = at.startsWith(ROOT) ? at.slice(ROOT.length) : "";
  const HERE = /^([^/]+)\/stream_map(_3d)?\.html$/.exec(rest);          // the region whose page this is (null: the front page)
  // 2D or 3D: the same map, flat or tilted over its terrain, and the page its address names (turn, below, goes over)
  const PAGES = {flat: "stream_map.html", tilted: "stream_map_3d.html"};
  let PAGE = HERE && HERE[2] ? PAGES.tilted : PAGES.flat, FLAT = PAGE === PAGES.flat;
  const ONE = 1;                         // what map3d.html and this file agree on (its data-one): change both when that changes
  const HOME = ROOT, QUERY = location.search;
  const narrow = () => window.innerWidth <= 640;
  // the address goes from region to region, and what the <head> links stays where it is
  document.querySelectorAll("link[href]:not([rel=stylesheet])").forEach(l => { l.setAttribute("href", l.href); });
  const sleep = ms => new Promise(r => setTimeout(r, ms)), frame = () => new Promise(r => requestAnimationFrame(r));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  const SQMI = km2 => { const v = km2 * 0.386102; return (v >= 100 ? Math.round(v).toLocaleString("en-US") : v.toFixed(1)) + " sq mi"; };

  // ================================================================ the tiles
  // A tile file, read by byte ranges. A range answered with the whole file is asked once more past the browser's HTTP
  // cache (pmtiles' "reload"): after a publish every file on the site has a new ETag, and a browser holding parts of the old
  // file asks for a part it lacks "If-Range" the old one, which the site answers with the whole new file; pmtiles refuses
  // that ("Server returned no content-length header or content-length exceeding request"), and for the file's header it lost
  // the file's creeks for that load (2026-12-02). sw.js does the same for the pages it answers; this covers a page it
  // doesn't (the first load after the publish that brings it, the kill switch).
  // A tile file is of the page's own build too (load.js, "A page and its files are one build"): its address carries the mark, and
  // its first 16 KB (the header and the root directory, which pmtiles reads first and again whenever the file's ETag has
  // changed) must have the hash the mark names. Another build's: the page loads again, no tile of it is drawn.
  let Ranged = null, proto = null;
  const HEAD = 16384;
  const files = new Map();
  // job: a save for offline use (offline.js), which reads by itself, apart from the map's (job.bytes, where it has one)
  function tileFile(url, job) {
    if (!job && files.has(url)) return files.get(url);
    if (!Ranged) Ranged = class extends pmtiles.FetchSource {
      async getBytes(offset, length, signal, etag) {
        if (this.all) return {data: this.all.slice(offset, offset + length), etag};
        const L = window.StreamsLoad, mine = L && L.markOf ? L.markOf(this.at) : null;
        this.url = mine ? L.marked(this.at) : this.at;
        const r = this.job && this.job.bytes ? await this.job.bytes(this.at, offset, length) : null;
        if (r && !(etag && r.etag && r.etag !== etag)) return offset === 0 && length === HEAD ? this.mine(r, signal) : r;
        try {
          const b = await super.getBytes(offset, length, signal, etag);
          return offset === 0 && length === HEAD ? await this.mine(b, signal) : b;
        }
        catch (e) {
          // a read that failed (no connection) would stay failed: pmtiles keeps the answer to a header or a directory,
          // an error too, and the page now lives on from region to region. Forgotten, it is asked for again
          if (!(e && e.name === "AbortError")) setTimeout(() => { const c = this.file && this.file.cache; if (c && c.cache) c.cache.clear(); });
          if (e && e.other || this.mustReload) throw e;
          if (/content-length/.test(String(e && e.message))) { this.mustReload = true; return super.getBytes(offset, length, signal, etag); }
          // the request itself failed with a connection there (2026-12-31: one piece of the country's file, over and over for some
          // minutes after a publish, while every other came): once more, past the browser's copy
          if (!(e instanceof TypeError) || navigator.onLine === false || signal && signal.aborted || this.job) throw e;
          await new Promise(ok => setTimeout(ok, 300));
          const again = Object.assign(new pmtiles.FetchSource(this.url), {mustReload: true}), b = await again.getBytes(offset, length, signal, etag);
          return offset === 0 && length === HEAD ? this.mine(b, signal) : b;
        }
      }
      getKey() { return this.at; }                    // the file's plain address, whatever mark it is asked for with
      // the header b, if it is the page's own build's; else once more past the caches, then the page loads again
      async mine(b, signal) {
        const L = window.StreamsLoad, want = L && L.markOf ? L.markOf(this.at) : null;
        this.head = L && L.digest ? await L.digest(b.data) : null;
        if (!want || !this.head || want.startsWith(this.head)) return b;
        const was = this.mustReload;
        this.mustReload = true;
        try { b = await super.getBytes(0, HEAD, signal); } finally { this.mustReload = was; }
        this.head = await L.digest(b.data);
        if (want.startsWith(this.head)) return b;
        L.changed(this.at);
        throw Object.assign(new Error(this.at.replace(/^.*\//, "") + ": the site has another build's"), {other: true});
      }
    };
    const src = new Ranged(url), f = new pmtiles.PMTiles(src);
    src.at = url; src.job = job; src.file = f;
    if (!job) files.set(url, f);
    return f;
  }
  // a region's tile file opened before its page was here to say which build is its own (prepare): read again if it isn't
  async function settle(url) {
    const f = files.get(url), L = window.StreamsLoad, want = L && L.markOf ? L.markOf(url) : null;
    if (!f || !want || !f.source.head || want.startsWith(f.source.head)) return;
    f.cache.cache.clear();
    await f.getHeader();
  }
  // a small file (the country's, 0.8 MB) read whole once there is time: its next tiles then come at once, and a flight
  // from region to region doesn't cross an empty country. Only the file its header was read from (a publish in between)
  async function keepWhole(url) {
    try {
      const f = tileFile(url), h = await f.getHeader(), r = await fetch(url);
      if (r.ok && (r.headers.get("etag") || undefined) === (h.etag || undefined)) f.source.all = await r.arrayBuffer();
    } catch (e) { /* by ranges, as before */ }
  }
  // pmtiles:// for the map: the network first; where it fails (no connection), the tiles saved for a view (map_tiles.js
  // saveView: offline.js "This view"). One for all the regions: a region that closed leaves its creeks on the map
  const savedTile = async u => { try { return await caches.match(u, {cacheName: "streams-tiles-v1", ignoreVary: true}); } catch (e) { return null; } };
  function protocol() {
    if (proto) return proto;
    proto = new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles", async (params, abort) => {
      const m = /^pmtiles:\/\/(.+?)(?:\/(\d+)\/(\d+)\/(\d+))?$/.exec(params.url);
      if (m && !files.has(m[1])) proto.add(tileFile(m[1]));
      try { return await proto.tile(params, abort); }
      catch (e) {
        const hit = m && !abort.signal.aborted && await savedTile(m[2] ? `${m[1]}/${m[2]}/${m[3]}/${m[4]}` : m[1] + "/tilejson");
        if (!hit) throw e;
        return {data: m[2] ? await hit.arrayBuffer() : JSON.parse(await hit.text())};
      }
    });
    return proto;
  }
  // a tile file's address for a source; the file is opened (and shared) from here on
  const archive = url => { protocol().add(tileFile(url)); return "pmtiles://" + url; };

  // ================================================================ the one map
  let map = null, started = false;                       // started: MapLibre's "load" has come
  const broken = new Set();                              // sources whose last tiles failed (no connection)
  const MAXTILE = 13;                                    // the regions' tiles' last zoom (tiles.py)
  const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
  const raster = (tiles, attribution, maxzoom = 19) => ({type: "raster", tiles: [].concat(tiles), tileSize: 256, attribution, maxzoom});
  // The terrain's elevation goes no deeper than the maps' own tiles (tiles.py: zoom 13), the hillshade to zoom 15. MapLibre
  // raises each icon and label by the elevation tile at its vector tile's zoom (one per tile, on the graphics card),
  // while lines and fills drape on the terrain as drawn: with the terrain from zoom 15 and the tiles stopping at 13,
  // every icon read a coarser (or, before it loaded, a far coarser) elevation than the creek under it and floated off
  // it, most in gorges and away from the screen's middle (2026-12-03, Middlebury: 93 px above its own creek line).
  const DEM = {type: "raster-dem", tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"],
               encoding: "terrarium", tileSize: 256, maxzoom: MAXTILE, attribution: "Terrain: Mapzen / AWS Terrain Tiles (USGS 3DEP)"};
  const BASES = [
    ["gray", "Light gray + terrain (default)", raster(`${ESRI}/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}`, "Esri, HERE, Garmin", 16)],
    ["sat", "Satellite (Esri)", raster(`${ESRI}/World_Imagery/MapServer/tile/{z}/{y}/{x}`, "Esri, Maxar, Earthstar Geographics")],
    ["topo", "USGS Topo (its own streams)", raster("https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}", "USGS The National Map", 16)],
    // with the credit OpenTopoMap's terms ask for
    ["otm", "OpenTopoMap", raster(["a", "b", "c"].map(s => `https://${s}.tile.opentopomap.org/{z}/{x}/{y}.png`),
      "Map data: © <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors, SRTM | Map display: © " +
      "<a href='https://opentopomap.org'>OpenTopoMap</a> (<a href='https://creativecommons.org/licenses/by-sa/3.0/'>CC-BY-SA</a>)", 17)],
  ];
  // The hillshade is made from the elevation tiles (75-85 KB each); farther out than zoom 6 it is Esri's own shading (a few
  // KB a tile), and between 6 and 7 one fades into the other
  const HS = 0.45, HS_FADE = [6, 7];
  const shadeLo = v => ["interpolate", ["linear"], ["zoom"], HS_FADE[0], v, HS_FADE[1], 0], shadeHi = v => ["interpolate", ["linear"], ["zoom"], HS_FADE[0], 0, HS_FADE[1], v];
  function shade(v) { map.setPaintProperty("hillshade", "hillshade-exaggeration", shadeHi(v)); map.setPaintProperty("hs-lo", "raster-opacity", shadeLo(v)); }
  // What every region shares, by the names map3d.html uses: these sources and layers are not a region's own
  const SHARED_SOURCES = new Set([...BASES.map(b => b[0]), "labels", "dem", "hs", "ofl-img"]);
  const SHARED_LAYERS = new Set(["bg", "hillshade", "labels-ref", "base-ofl-img", ...BASES.map(b => "base-" + b[0])]);
  const style = () => ({
    version: 8,
    // the label fonts (Noto Sans, protomaps.github.io/basemaps-assets, SIL OFL) from the site's lib/: Latin-1, Latin
    // Extended-A and punctuation, all the labels use; an absolute address, as MapLibre may fetch it from a worker. Their
    // folders are named with hyphens for spaces (no spaces in the site's paths): transformRequest below
    glyphs: ROOT + "lib/glyphs/{fontstack}/{range}.pbf",
    sources: {...Object.fromEntries(BASES.map(([k, , s]) => [k, s])),
      labels: raster(`${ESRI}/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}`, "Esri", 16),
      hslo: raster(`${ESRI}/Elevation/World_Hillshade/MapServer/tile/{z}/{y}/{x}`, "Esri", 7),
      dem: DEM, hs: {...DEM, maxzoom: 15}},
    layers: [
      {id: "bg", type: "background", paint: {"background-color": "#eef0f2"}},
      ...BASES.map(([k], i) => ({id: "base-" + k, type: "raster", source: k, layout: {visibility: i ? "none" : "visible"}})),
      {id: "hs-lo", type: "raster", source: "hslo", maxzoom: HS_FADE[1], paint: {"raster-opacity": shadeLo(HS)}},
      {id: "hillshade", type: "hillshade", source: "hs", minzoom: HS_FADE[0], paint: {
        "hillshade-exaggeration": shadeHi(HS),
        "hillshade-shadow-color": "#4a5563", "hillshade-highlight-color": "#ffffff", "hillshade-accent-color": "#6b7785"}},
      {id: "labels-ref", type: "raster", source: "labels", paint: {"raster-opacity": 0.55}},
      // places in the order of the layers: the country and the creeks go under "om-regions", a region under "om-top"
      {id: "om-regions", type: "background", layout: {visibility: "none"}},
      {id: "om-top", type: "background", layout: {visibility: "none"}},
    ],
    ...(FLAT ? {} : {terrain: relief}),
    sky: {"sky-color": "#a9c9e8", "horizon-color": "#e9eef3", "fog-color": "#eef2f5", "sky-horizon-blend": 0.6,
          "horizon-fog-blend": 0.7, "fog-ground-blend": 0.85, "atmosphere-blend": 0.6},
  });
  const fontDir = url => url.replace(/\/glyphs\/([^/]+)\//, (m, f) => "/glyphs/" + decodeURIComponent(f).replace(/[ ,]+/g, "-") + "/");
  function makeMap(opts) {
    map = quiet(() => new maplibregl.Map(Object.assign({container: "map", style: style(),
      transformRequest: (url, kind) => ({url: kind === "Glyphs" ? fontDir(url) : url}),
      fitBoundsOptions: {padding: 30}, pitch: FLAT ? 0 : 50, bearing: FLAT ? 0 : -12,
      // MapLibre's own credit link, as its default credits have it (options given here replace those defaults)
      attributionControl: {compact: true, customAttribution: `<a href="${ROOT}credits.html">Data sources</a> · <a href="https://maplibre.org/" target="_blank">MapLibre</a>`}}, opts)));
    window.map3d = map;                                  // handy from the browser console
    protocol();
    // MapLibre fires "load" from a frame drawn once every tile has settled, and a tile that fails asks for no frame: with
    // no connection (every Esri tile failing) the map was left loaded without its "load", so without its layers. Until
    // then a failed tile asks for one (and its error is still logged, as MapLibre does when nothing listens)
    map.once("load", () => { started = true; });
    map.once("style.load", lend);
    map.on("error", e => {
      console.error(e && e.error ? e.error : e);
      if (!started) map.triggerRepaint();
      if (!e.sourceId) return;
      broken.add(e.sourceId);
      if (/\/vt$/.test(e.sourceId)) map.triggerRepaint();       // (a failed tile asks for no frame, so no "idle": creeksIn)
      const t = twins.get(e.sourceId.replace(/\/vt$/, ""));
      if (t && t.shown) { t.shown = false; countrySync(); }          // the country's rivers again, where the region's don't come
      askSoon(e.sourceId);
    });
    map.on("sourcedata", e => { if (e.tile && broken.has(e.sourceId) && e.tile.hasData()) { broken.delete(e.sourceId); if (!broken.size) againN = 0; } });
    // the connection is back: what didn't come is asked for again
    if (window.StreamsOffline && StreamsOffline.onNet) StreamsOffline.onNet(on => {
      if (!on) { quiet(() => setTimeout(creeksIn, 300)); return; }
      if (failed.size) { failed.clear(); quiet(rest_); creeksIn(); }       // the region it stands over is tried again
      askAgain();
    }, null);
    ways();
    wheel();
    [map.getContainer(), map.getCanvasContainer(), map.getCanvas()].forEach(listen);
    map.getContainer().querySelectorAll(".maplibregl-control-container, .maplibregl-control-container *").forEach(listen);
    map.on("movestart", () => clearTimeout(restT));
    map.on("move", ahead);
    map.on("moveend", rest_);
    map.on("click", tap);
    map.on("idle", creeksIn);
    return map;
  }
  // ---- 2D and 3D: this map flat, or tilted over its terrain ----
  // (their pages are one page: map3d.html.) What can tilt and turn the map, and the terrain, are there in 3D only: a
  // phone's graphics memory holds about 120 MB more with the terrain (the map drawn onto its tiles, then the screen)
  let relief = {source: "dem", exaggeration: 1.6};      // the terrain in 3D as last set (map3d.html's "Height ×"; null: none)
  function terrain(t) {
    const now = map.terrain;
    if (!t || !now) { if (t || now) { map.setTerrain(t); lend(); } return; }
    // Set again over itself, MapLibre makes a second terrain and drops the first without giving its textures back (30 steps
    // of the height slider: 140 -> 2,600 MB on a phone's screen). Only the height differs: it is a number the drawing reads
    now.options = t;
    high(now, 1);
  }
  // Whenever a neighbor of an elevation tile comes in, MapLibre (5.24.1) gives the tile a new texture and drops the old one
  // without giving it back: 4 MB each time the map tilts, more as it is moved in 3D. Handed back, it is used again
  function lend() {
    const tiles = map.terrain && map.terrain.tileManager, get = tiles && tiles.getSourceTile;
    if (get) tiles.getSourceTile = (...a) => {
      const t = get.apply(tiles, a);
      if (t && t.demTexture && t.needsTerrainPrepare) t.clearTextures(map.painter);
      return t;
    };
  }
  // k: how much of its height the terrain has, 0 to 1 (each frame puts the middle of the map on its ground again)
  function high(t, k) { t.k = k; t.exaggeration = t.options.exaggeration * k; map.triggerRepaint(); }
  // The ground comes up once the map stands and its tiles are in (4 s at most), and goes down before it is taken away, so that nothing jumps
  let rises = 0;
  function rise(up, ms) {
    const t = map.terrain, n = ++rises;
    if (!t) return;
    const from = up ? 0 : t.k === undefined ? 1 : t.k, start = performance.now();
    const on = () => map.terrain === t && n === rises;
    function go() {
      const t0 = performance.now();
      (function step() {
        if (!on()) return;
        const x = Math.min(1, (performance.now() - t0) / ms), e = x * x * (3 - 2 * x);
        high(t, up ? e : from * (1 - e));
        if (x < 1) quiet(() => requestAnimationFrame(step));
      })();
    }
    if (!up) { go(); return; }
    high(t, 0);
    let in_ = 0;                                    // (twice in a row: the first look comes before they are asked for)
    (function wait() {
      if (!on()) return;
      in_ = !map.isMoving() && map.isSourceLoaded("dem") ? in_ + 1 : 0;
      if (in_ > 1 || performance.now() - start > 4000) go(); else quiet(() => setTimeout(wait, 60));
    })();
  }
  function ways() {
    const what = FLAT ? "disable" : "enable";
    map.setMaxPitch(FLAT ? 0 : 80);
    map.dragRotate[what](); map.touchPitch[what](); map.touchZoomRotate[what + "Rotation"]();
    map.getContainer().classList.toggle("om-flat", FLAT);
    if (FLAT) window.MAP_FLAT = 1; else delete window.MAP_FLAT;      // for the region's code (map_gauges.js)
  }
  const TILT = [60, -12];                 // the tilt and turn of a 3D map whose address has none
  // Over from one to the other in place, and true; false where it can't be (a region's page from before this, one being
  // opened): the link's page is loaded then, as ever. hash: the link's words after "#" (lat,lon,zoom[,pitch,bearing]&...),
  // the region's code having put in it what is on; push: Back returns; fast: no movement (Back itself)
  function turn(flat, {hash = "", push = true, fast} = {}) {
    if (flat === FLAT) return true;
    if (!map || !started || busy || flying || (rec && !(rec.up && rec.turned))) return false;
    const v = hash.split("&")[0].split(","), at = {center: map.getCenter(), zoom: map.getZoom()};
    quiet(() => map.stop());
    FLAT = flat; PAGE = flat ? PAGES.flat : PAGES.tilted;
    if (rec) { if (push) address(page(rec.key) + QUERY + "#" + (hash || viewPart()), true); rec.turned(flat); }
    // (a finger on the map stops the movement where it is: the flat map is flat and north up all the same)
    const end = () => { if (FLAT !== flat) return; if (flat) terrain(null); ways(); if (flat && map.getBearing()) map.jumpTo({bearing: 0}); };
    if (!flat) { ways(); if (rec) terrain(relief); }
    if (!fast) rise(!flat, flat ? 700 : 500);
    const to = Object.assign(at, flat ? {pitch: 0, bearing: 0} : {pitch: v[3] ? +v[3] : TILT[0], bearing: v[4] ? +v[4] : TILT[1]});
    if (fast) { map.jumpTo(to); end(); } else { map.once("moveend", end); map.easeTo(Object.assign({duration: 900, essential: true}, to)); }
    if (window.StreamsOffline && StreamsOffline.turned) StreamsOffline.turned();
    return true;
  }
  // ---- the mouse wheel: one kind and one direction a gesture (the user, 2026-12-02: "sometimes when im scrolling in 3d
  // while holding control my mouse randomly reverses direction") ----
  // MapLibre's scroll zoom guesses, event by event, whether a wheel event comes from a mouse wheel (an eased step of
  // ~0.15 zoom a notch) or a trackpad (applied at once, 4-5 times as fast a pixel): a notch of 100 px could take either,
  // a smooth-scrolling mouse's small events and a notch's momentum tail flipped it inside one gesture (steps of 0.01
  // and 0.55 zoom in one Ctrl + scroll, tested), and an odd event of the other sign (a wheel's bounce) zoomed back.
  // Here every wheel event is read before MapLibre sees it: a gesture (events under 300 ms apart) keeps the kind and
  // the direction of its first event, events the other way are dropped (a full notch the other way starts a new
  // gesture), and MapLibre gets the gesture in the form it reads as that kind, every time: a mouse wheel's (deltaMode
  // lines, or a first event of 50 px or more) as whole multiples of 4.000244 px (always "wheel"), anything finer (a
  // trackpad, a pinch: Ctrl set by the browser, a smooth-scrolling mouse) in pieces under 4 px (always "trackpad").
  // Ctrl + scroll zooms as scroll does; Option/Alt + scroll tilts the 3D map. A phone sends no wheel events.
  function wheel() {
    const box = map.getContainer(), inner = map.getCanvasContainer(), ours = new WeakSet(), VR = 4.000244140625;
    let g = null;     // the gesture: {t: last event's time, sign, fine}
    box.addEventListener("wheel", e => {
      if (ours.has(e) || !inner.contains(e.target)) return;      // a popup or panel over the map scrolls as it does
      const px = e.deltaY * (e.deltaMode === 1 ? 40 : e.deltaMode === 2 ? 800 : 1);
      if (!px) return;
      e.preventDefault(); e.stopPropagation();
      if (!FLAT && e.altKey) {                      // Option/Alt + scroll: tilt
        map.jumpTo({pitch: Math.max(0, Math.min(map.getMaxPitch(), map.getPitch() - px * 0.08))});
        return;
      }
      const now = e.timeStamp, s = Math.sign(px);
      if (!g || now - g.t > 300 || (s !== g.sign && !g.fine && Math.abs(px) >= 50))
        g = {sign: s, fine: e.deltaMode === 0 && Math.abs(px) < 50};
      g.t = now;
      if (s !== g.sign) return;                     // the other way inside a gesture: a bounce, dropped
      const send = d => { const w = new WheelEvent("wheel", {deltaY: d, deltaMode: 0, clientX: e.clientX, clientY: e.clientY,
        shiftKey: e.shiftKey, bubbles: true, cancelable: true}); ours.add(w); inner.dispatchEvent(w); };
      if (g.fine) { let left = Math.abs(px); while (left > 0) { const d = Math.min(3.9, left); send(s * d); left -= d; } }
      else send(s * Math.max(1, Math.round(Math.abs(px) / VR)) * VR);
    }, {capture: true, passive: false});
  }
  // the controls every region's page asks for, once for the whole visit: the position dot stays as you go on into the next
  const KINDS = ["NavigationControl", "FullscreenControl", "GeolocateControl", "ScaleControl"], controls = {};
  const kindOf = c => KINDS.find(k => c instanceof maplibregl[k]);
  function share(k, c, where) {
    if (controls[k]) return;
    if (k === "NavigationControl") c = new maplibregl.NavigationControl({visualizePitch: true});      // its compass shows in 3D only (CSS)
    controls[k] = c;
    quiet(() => map.addControl(c, where));
    if (c._container) [c._container, ...c._container.querySelectorAll("*")].forEach(listen);
    if (!c.on) return;                                  // what a region's code asks of it goes with the region
    const hear = c.on;
    c.on = function (type, f) { note(() => c.off(type, f)); return hear.call(c, type, f); };
  }
  function ownControls() {
    const put = (k, c, where) => share(k, c, where);
    put("NavigationControl", new maplibregl.NavigationControl(), "top-left");
    put("FullscreenControl", new maplibregl.FullscreenControl(), "top-left");
    put("GeolocateControl", new maplibregl.GeolocateControl({positionOptions: {enableHighAccuracy: true}, trackUserLocation: true}), "top-left");
    put("ScaleControl", new maplibregl.ScaleControl({unit: "imperial"}), "bottom-right");
  }

  // ================================================================ a region's record: what its code did, to be undone
  // rec: the region whose code runs now (null: none open). quiet(f): f is the map's or this file's own work, not written down
  let rec = null, own = 0;
  function quiet(f) { own++; try { return f(); } finally { own--; } }
  // the libraries' own listeners and timers aren't a region's either (MapLibre's, while a drag or a fetch of its runs):
  // told by the file that asks
  const LIB = /maplibre-gl[^/]*\.js|pmtiles\.js|\/offline\.js|\/load\.js/;
  const theirs = () => {
    if (!rec || own) return false;
    const by = (new Error().stack || "").split("\n").find(l => /\d+:\d+/.test(l) && !/onemap\.js:\d/.test(l.replace(/eval at \w+ \([^)]*\)/, "")));
    return !(by && LIB.test(by));
  };
  const note = undo => { if (theirs()) rec.undo.push(undo); };
  // listeners on what outlives the region (the document, the window, the map's box) go with it
  function listen(t) {
    const add = t.addEventListener, off = t.removeEventListener;
    t.addEventListener = function (type, f, o) { note(() => off.call(this, type, f, o)); return add.call(this, type, f, o); };
  }
  listen(document); listen(window); if (window.visualViewport) listen(visualViewport);
  for (const [k, stop] of [["MutationObserver", "disconnect"], ["ResizeObserver", "disconnect"], ["IntersectionObserver", "disconnect"], ["BroadcastChannel", "close"]]) {
    const C = window[k];
    if (C) window[k] = class extends C { constructor(...a) { super(...a); const me = this; note(() => me[stop]()); } };
  }
  const every = window.setInterval;
  window.setInterval = function (...a) { const id = every.apply(window, a); note(() => clearInterval(id)); return id; };
  // what a region's code put off until later doesn't happen once it is gone
  for (const k of ["setTimeout", "requestAnimationFrame", "requestIdleCallback"]) {
    const start = window[k];
    if (start) window[k] = function (f, ...a) {
      const s = typeof f === "function" && theirs() ? rec : null;
      if (!s) return start.call(window, f, ...a);
      const id = start.call(window, function (...x) { if (s.dead) return; s.timers.delete(id); return f.apply(this, x); }, ...a);
      if (k === "setTimeout") s.timers.add(id);
      return id;
    };
  }
  const GLOBALS0 = new Set(Object.getOwnPropertyNames(window));
  // the names the page's code puts on the window ("window.X" in it), so a region without some module doesn't run the last one's
  const KEEP = /^(StreamsOne|StreamsLoad|StreamsInflate|StreamsOffline|StreamsExport|StreamsPDF|maplibregl|pmtiles|map3d)$/;
  const namesIn = code => new Set([...code.matchAll(/\bwindow\.([A-Za-z_$][\w$]*)/g)].map(m => m[1]).filter(k => !KEEP.test(k) && !GLOBALS0.has(k)));

  class Region {
    constructor(key) {
      this.key = key; this.undo = []; this.on = []; this.layers = []; this.sources = new Set(); this.images = new Set();
      this.controls = []; this.states = new Set(); this.dead = false; this.still = false; this.ready = new Promise(ok => { this.done = ok; });
      this.names = null; this.map = null; this.timers = new Set(); this.loads = [];
    }
    get p() { return this.key + "/"; }
  }

  // A layer put in. MapLibre checks each against the whole style, reading all of it out again: for a region's hundred
  // layers half the time its opening takes (90 of 170 ms on a laptop, four times that on a phone). The page opened by its
  // own address has them checked (known: false); entered from the map, the same layers go in without
  function putLayer(l, before, known) {
    if (!known || !map.style || !map._update) { map.addLayer(l, before); return; }
    map.style.addLayer(l, before, {validate: false});
    map._update(true);
  }
  // The map a region's code gets: the one map, with the region's own names for its sources and layers and a note of all it
  // adds. (A Proxy: what isn't named here goes to the map itself. The code may set functions on it, as map_tiles.js does.)
  function standIn(s) {
    const L = id => SHARED_LAYERS.has(id) ? id : s.p + id, S = id => SHARED_SOURCES.has(id) ? id : s.p + id;
    const bare = id => typeof id === "string" && id.startsWith(s.p) ? id.slice(s.p.length) : id;
    const feature = f => ({type: "Feature", id: f.id, layer: Object.assign({}, f.layer, {id: bare(f.layer.id), source: bare(f.layer.source)}),
      source: bare(f.source), sourceLayer: f.sourceLayer, properties: f.properties, state: f.state, get geometry() { return f.geometry; }});
    let face = null;
    const mine = {
      addSource(id, spec) {
        const k = S(id);
        if (map.getSource(k)) return face;                 // the creeks' tiles are there already (a twin's), or a shared one
        map.addSource(k, spec);
        if (id !== "vt" && !SHARED_SOURCES.has(id)) s.sources.add(k);
        return face;
      },
      removeSource(id) { s.sources.delete(S(id)); map.removeSource(S(id)); return face; },
      getSource: id => map.getSource(S(id)),
      isSourceLoaded: id => map.isSourceLoaded(S(id)),
      addLayer(l, before) {
        const k = L(l.id);
        if (SHARED_LAYERS.has(l.id) && map.getLayer(k)) {      // the shared layer as this region wants it
          Object.entries(l.paint || {}).forEach(([p, v]) => map.setPaintProperty(k, p, v));
          Object.entries(l.layout || {}).forEach(([p, v]) => map.setLayoutProperty(k, p, v));
          return face;
        }
        const b = before && map.getLayer(L(before)) ? L(before) : SHARED_LAYERS.has(l.id) ? undefined : "om-top";
        putLayer(Object.assign({}, l, {id: k}, typeof l.source === "string" ? {source: S(l.source)} : {}), b, s.still);
        if (!SHARED_LAYERS.has(l.id)) s.layers.push(k);
        restyled(s);
        return face;
      },
      removeLayer(id) { s.layers = s.layers.filter(k => k !== L(id)); map.removeLayer(L(id)); restyled(s); return face; },
      moveLayer(id, before) { map.moveLayer(L(id), before && map.getLayer(L(before)) ? L(before) : "om-top"); return face; },
      getLayer: id => map.getLayer(L(id)),
      setFilter(id, f, o) { map.setFilter(L(id), f, o); restyled(s); return face; },
      getFilter: id => map.getFilter(L(id)),
      setPaintProperty(id, k, v, o) {
        if (k === "hillshade-exaggeration" && typeof v === "number") shade(v);      // near and far
        else map.setPaintProperty(L(id), k, v, o);
        restyled(s);
        return face;
      },
      getPaintProperty: (id, k) => map.getPaintProperty(L(id), k),
      setLayoutProperty(id, k, v, o) {
        map.setLayoutProperty(L(id), k, v, o);
        if (id === "hillshade") map.setLayoutProperty("hs-lo", k, v, o);      // the same shading, farther out
        restyled(s);
        return face;
      },
      getLayoutProperty: (id, k) => map.getLayoutProperty(L(id), k),
      setLayerZoomRange(id, a, b) { map.setLayerZoomRange(L(id), a, b); restyled(s); return face; },
      queryRenderedFeatures(g, o) {
        if (g && o === undefined && !Array.isArray(g) && g.x === undefined && !(g instanceof maplibregl.Point)) { o = g; g = undefined; }
        const ids = o && o.layers ? [...o.layers].map(L) : s.layers, layers = ids.filter(id => map.getLayer(id));
        if (!layers.length) return [];
        return map.queryRenderedFeatures(...(g === undefined ? [] : [g]), Object.assign({}, o, {layers})).map(feature);
      },
      querySourceFeatures: (id, o) => map.querySourceFeatures(S(id), o),
      setFeatureState(f, st) { s.states.add(S(f.source) + "\n" + (f.sourceLayer || "")); map.setFeatureState(Object.assign({}, f, {source: S(f.source)}), st); return face; },
      removeFeatureState(f, k) { map.removeFeatureState(Object.assign({}, f, {source: S(f.source)}), k); return face; },
      getFeatureState: f => map.getFeatureState(Object.assign({}, f, {source: S(f.source)})),
      hasImage: id => s.images.has(id) && map.hasImage(id),
      addImage(id, img, o) {                          // (one of the same name from the region before: this one's drawing)
        if (map.hasImage(id)) {
          const old = map.getImage(id), w = img.width, h = img.height;
          if (old && old.data && old.data.width === w && old.data.height === h) map.updateImage(id, img);
          else { map.removeImage(id); map.addImage(id, img, o); }
        } else map.addImage(id, img, o);
        s.images.add(id);
        return face;
      },
      on(type, a, b) { return hook("on", type, a, b); },
      once(type, a, b) {
        if (a === undefined) return new Promise(ok => face.once(type, ok));
        return hook("once", type, a, b);
      },
      off(type, a, b) {
        const [l, f] = typeof a === "function" ? [null, a] : [a, b];
        if (type === "load") s.loads = s.loads.filter(x => x !== f);
        l == null ? map.off(type, f) : map.off(type, L(l), f);
        return face;
      },
      addControl(c, where) {
        const k = kindOf(c);
        if (k) { share(k, c, where); return face; }
        s.controls.push(c);
        quiet(() => map.addControl(c, where));
        return face;
      },
      setTerrain(t) { relief = t || null; if (!FLAT) terrain(relief); return face; },       // (flat: for when it is 3D again)
      removeControl(c) { if (!kindOf(c)) { s.controls = s.controls.filter(x => x !== c); map.removeControl(c); } return face; },
    };
    // a region opened from the map starts where the map is: until it is ready its code moves nothing (map3d.html go())
    ["jumpTo", "easeTo", "flyTo", "panTo", "panBy", "fitBounds", "zoomTo", "setCenter", "setZoom", "setPitch", "setBearing", "rotateTo", "resetNorth"]
      .forEach(k => { mine[k] = (...a) => { if (!s.still) map[k](...a); return face; }; });
    function hook(how, type, a, b) {
      const [l, f] = typeof a === "function" ? [null, a] : [a, b];
      if (type === "load" && l == null) {              // the map has long loaded: the region's part starts once its code has been read
        if (!started) map.once("load", e => { try { if (!s.dead) f(e); } finally { s.done(); } });
        else { s.loads.push(f); queueMicrotask(() => { if (!s.dead && s.loads.includes(f)) { try { f({type: "load", target: face}); } finally { s.done(); } } }); }
        return {unsubscribe() {}};
      }
      s.on.push([type, l == null ? null : L(l), f]);
      const r = l == null ? map[how](type, f) : map[how](type, L(l), f);
      return r && r.unsubscribe ? r : {unsubscribe() { l == null ? map.off(type, f) : map.off(type, L(l), f); }};
    }
    const bound = new Map(), stub = () => face, nowhere = document.createElement("div");
    // the map of a region that is gone: it can still be asked where it is, and nothing it is told happens
    const GONE = {getContainer: () => nowhere, getCanvasContainer: () => nowhere, getCanvas: () => nowhere, getLayer: () => undefined,
      getSource: () => ({setData() {}}), getStyle: () => ({layers: [], sources: {}}), queryRenderedFeatures: () => [], querySourceFeatures: () => [], hasImage: () => true, on: () => ({unsubscribe() {}}),
      once: (t, f) => f === undefined ? new Promise(() => {}) : {unsubscribe() {}}, getLayoutProperty: () => undefined, getPaintProperty: () => undefined, getFilter: () => undefined, getFeatureState: () => ({})};
    face = new Proxy(mine, {
      get(t, k) {
        if (s.dead) {
          if (k in GONE) return GONE[k];
          const v = map[k];
          return typeof v !== "function" ? v : /^(get|is|project|unproject|loaded|cameraFor)/.test(String(k)) ? v.bind(map) : stub;
        }
        if (k in t) return t[k];
        const v = map[k];
        if (typeof v !== "function") return v;
        if (!bound.has(k)) bound.set(k, v.bind(map));
        return bound.get(k);
      },
      has: (t, k) => k in t || k in map,
    });
    return face;
  }

  // map3d.html's map: the stand-in for the region whose code runs; the real one is made here if the page has none yet
  function regionMap(D) {
    const s = rec, v = (D.tiles || {}).view;
    if (!map) makeMap({bounds: [[v[0], v[1]], [v[2], v[3]]]});
    s.view = v;
    s.map = standIn(s);
    window.map3d = s.map;
    return s.map;
  }

  // ---- out again: everything in the record, last first. Its layers can stay a moment (until its creeks are drawn as a
  // twin: closeLayers), so nothing blinks ----
  function close(s) {
    if (s.dead) return;
    quiet(() => {
      [...document.querySelectorAll(".maplibregl-popup")].forEach(e => { if (!e.classList.contains("om-tip")) e.remove(); });
      s.on.forEach(([type, l, f]) => l == null ? map.off(type, f) : map.off(type, l, f));
      s.controls.forEach(c => { try { map.removeControl(c); } catch (e) { /* its box is gone already */ } });
      s.timers.forEach(id => clearTimeout(id));
      s.undo.reverse().forEach(f => { try { f(); } catch (e) { console.error(e); } });
      s.dead = true;
      s.undo = []; s.on = []; s.loads = []; s.timers.clear();
      map.getContainer().querySelectorAll(".maplibregl-marker:not(.om-mark)").forEach(e => { if (!e.classList.contains("maplibregl-user-location-dot") && !e.classList.contains("maplibregl-user-location-accuracy-circle")) e.remove(); });
      // the shared buttons back in the map's corner (map_shell.js moves "my location" into its round buttons)
      homeControls();
      [...document.body.children].forEach(e => { if (!stays(e)) e.remove(); });
      ["shell", "sh-tall", "pop-open", "om-new"].forEach(c => document.body.classList.remove(c));
      document.body.style.removeProperty("--sheet");
      map.getCanvas().style.cursor = "";
      map.doubleClickZoom.enable();
      (s.names || new Set()).forEach(k => { try { delete window[k]; } catch (e) { window[k] = undefined; } });
      window.map3d = map;
      map.setPaintProperty("labels-ref", "raster-opacity", 0.55);         // (a region can set its own)
      map.setPaintProperty("labels-ref", "raster-brightness-max", 1);
      if (window.StreamsOffline && StreamsOffline.leave) StreamsOffline.leave();
      if (rec === s) rec = null;
    });
  }
  function closeLayers(s) {
    if (rests.get(s.key) === s) rests.delete(s.key);
    if (s.gone) return;
    s.gone = true;
    quiet(() => {
      s.layers.forEach(k => { if (map.getLayer(k)) map.removeLayer(k); });
      s.sources.forEach(k => { if (map.getSource(k)) map.removeSource(k); });
      if (!(rec && rec.key === s.key)) s.states.forEach(k => { const [source, sourceLayer] = k.split("\n"); if (map.getSource(source)) map.removeFeatureState(sourceLayer ? {source, sourceLayer} : {source}); });
    });
  }
  // the region's menu "Go to another area" (map3d.html areasel) holds the regions there were when it was built: the ones
  // since, too
  function fillGo() {
    const sel = rec && document.getElementById("areasel");
    if (sel) AREAS.forEach(a => { if (a.k !== rec.key && ![...sel.options].some(o => o.value === a.k)) sel.add(new Option(a.t, a.k)); });
  }
  // what of the page's body is not a region's: the map, the front page's list, a note of offline.js, the test site's bar
  const stays = e => /^(map|om-.*|ofl-testbar|ofl-testroom|test-site-bar)$/.test(e.id) || e.tagName === "SCRIPT" || e.tagName === "TEMPLATE";
  function homeControls() {
    const g = controls.GeolocateControl && controls.GeolocateControl._container, corner = map.getContainer().querySelector(".maplibregl-ctrl-top-left");
    if (!g || !corner) return;
    const fabs = document.getElementById("om-fabs");
    if (narrow() && fabs && !rec) fabs.appendChild(g);
    else if (g.parentElement !== corner) {
      const f = controls.FullscreenControl && controls.FullscreenControl._container;
      if (f && f.parentElement === corner) f.after(g); else corner.appendChild(g);
    }
    g.style.visibility = "";
  }

  // ================================================================ the regions there are
  let AREAS = [], ZW = null, CREDIT = "", frontP = null, frontT = "Stream maps: all areas";
  const areaOf = k => AREAS.find(a => a.k === k) || null;
  const boxOf = a => [[a.v[0], a.v[1]], [a.v[2], a.v[3]]];
  const within = (b, c, pad = 0) => c.lng >= b[0] - (b[2] - b[0]) * pad && c.lng <= b[2] + (b[2] - b[0]) * pad && c.lat >= b[1] - (b[3] - b[1]) * pad && c.lat <= b[3] + (b[3] - b[1]) * pad;
  const inView = a => { const b = map.getBounds(); return a.v[0] < b.getEast() && a.v[2] > b.getWest() && a.v[1] < b.getNorth() && a.v[3] > b.getSouth(); };
  // the zoom at which a region just fits the map (flat, whatever the tilt)
  const my = lat => { const r = lat * Math.PI / 180; return (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2; };
  const fitZ = a => { const c = map.getContainer(); return Math.log2(Math.min(c.clientWidth / ((a.v[2] - a.v[0]) / 360 * 512), c.clientHeight / ((my(a.v[1]) - my(a.v[3])) * 512))); };
  // The view of all the areas
  const everywhere = () => {
    const fabs = document.getElementById("om-fabs"), top = fabs ? parseFloat(getComputedStyle(fabs).top) || 66 : 66;       // on a phone: below its two round buttons
    return [AREAS.reduce((b, a) => b.extend([[a.b[0], a.b[1]], [a.b[2], a.b[3]]]), new maplibregl.LngLatBounds()),
      {padding: narrow() ? {top: top + 132, bottom: 40, left: 20, right: 20} : 40, pitch: 0, bearing: 0}];
  };
  // Where the areas' names stand in that view: region -> {t: the name in lines, r: which goes first, at: its places for
  // text-variable-anchor-offset}. Far out a name is wider than its area, and two next door take each other's room (on a phone
  // "Central Vermont" was cut off at the edge, the Smokies had no name). So the places are chosen together: as many names
  // as go in whole, each on or beside its area, over no other name; of two choices with as many, the one that names the
  // areas with more creeks. An area whose name doesn't go in (14 areas on a phone) gets it as the map is moved in on it,
  // and a tap on it opens it
  function names() {
    const [box, how] = everywhere(), cam = map.cameraForBounds(box, how), el = map.getContainer(), W = el.clientWidth, H = el.clientHeight, size = 512 * 2 ** cam.zoom, top = how.padding.top;
    const mid = maplibregl.MercatorCoordinate.fromLngLat(cam.center), px = (lng, lat) => [W / 2 + (lng / 360 + .5 - mid.x) * size, H / 2 + (my(lat) - mid.y) * size];
    const ink = document.createElement("canvas").getContext("2d"), wide = t => ink.measureText(t).width * 1.12 + 4;       // (px, in a font a little narrower than the map's; its halo)
    ink.font = '500 13px "Noto Sans", system-ui, sans-serif';
    // a name in as few lines of 117 px as it takes, the longest as short as can be
    const lines = t => {
      const w = t.split(" "), n = Math.min(w.length, Math.ceil(wide(t) / 121));
      let best = null;
      (function cut(i, got) {
        if (got.length === n - 1) { const g = [...got, w.slice(i).join(" ")], m = Math.max(...g.map(wide)); if (!best || m < best.w) best = {w: m, t: g}; return; }
        for (let j = i + 1; j < w.length; j++) cut(j, [...got, w.slice(i, j).join(" ")]);
      })(0, []);
      return best;
    };
    // what lies over the map: the phone's bar and round buttons, a desk's buttons and layer panel
    const taken = narrow() ? [[0, 0, W, top - 136], [W - 62, 0, W, top - 24]] : [[0, 0, 46, 190], [W - 252, 0, W, 48]];
    const over = (p, q) => p[0] < q[2] && p[2] > q[0] && p[1] < q[3] && p[3] > q[1];
    const list = AREAS.map(a => {
      const [x0, y0] = px(a.b[0], a.b[3]), [x1, y1] = px(a.b[2], a.b[1]), x = (x0 + x1) / 2, y = (y0 + y1) / 2, hw = (x1 - x0) / 2, hh = (y1 - y0) / 2, L = lines(a.t), w = L.w, h = 15.6 * L.t.length + 4;
      // [anchor, px from the area's middle, how far from the best]: on it, over and under it, beside it, at its corners
      const at = [["center", 0, 0, 0], ["top", 0, hh + 2, 1], ["bottom", 0, -hh - 2, 1], ["left", hw + 3, 0, 1], ["right", -hw - 3, 0, 1], ["left", 7, 0, .8], ["right", -7, 0, .8], ["top", 0, 8, .8], ["bottom", 0, -8, .8],
        ["top-left", -hw, hh + 2, 1.3], ["top-right", hw, hh + 2, 1.3], ["bottom-left", -hw, -hh - 2, 1.3], ["bottom-right", hw, -hh - 2, 1.3], ["top-left", hw + 3, 0, 1.5], ["bottom-left", hw + 3, 0, 1.5],
        ["top-right", -hw - 3, 0, 1.5], ["bottom-right", -hw - 3, 0, 1.5], ["top-left", 5, hh + 2, 1.5], ["bottom-left", 5, -hh - 2, 1.5], ["top-right", -5, hh + 2, 1.5], ["bottom-right", -5, -hh - 2, 1.5]].map(([k, dx, dy, far]) => {
        const l = x + dx - (/left/.test(k) ? 0 : /right/.test(k) ? w : w / 2), t = y + dy - (/top/.test(k) ? 0 : /bottom/.test(k) ? h : h / 2);
        return {k, em: [dx / 13, dy / 13], far, box: [l, t, l + w, t + h]};
      }).filter(c => c.box[0] >= 3 && c.box[2] <= W - 3 && c.box[1] >= 3 && c.box[3] <= H - 3 && !taken.some(q => over(c.box, q)));
      return {a, at, t: L.t.join("\n"), area: [x0, y0, x1, y1]};
    });
    // (a place over another area, the more of it the more, or nearer to one than to its own costs more: the name would seem to be that one's)
    const gap = (p, q) => Math.hypot(Math.max(p[0] - q[2], q[0] - p[2], 0), Math.max(p[1] - q[3], q[1] - p[3], 0));
    const part = (p, q) => Math.max(0, Math.min(p[2], q[2]) - Math.max(p[0], q[0])) * Math.max(0, Math.min(p[3], q[3]) - Math.max(p[1], q[1])) / ((p[2] - p[0]) * (p[3] - p[1]));
    list.forEach(m => m.at.forEach(c => { const own = gap(c.box, m.area); list.forEach(q => { if (q !== m) c.far += over(c.box, q.area) ? .3 + 3 * part(c.box, q.area) : gap(c.box, q.area) < own ? 2 : 0; }); }));
    list.forEach(m => m.at.sort((p, q) => p.far - q.far));
    // the areas in groups whose names can reach each other, each group's names chosen by itself
    const near = (p, q) => p.at.some(c => q.at.some(d => over(c.box, d.box))), left = new Set(list), got = new Map();
    while (left.size) {
      const G = [left.values().next().value]; left.delete(G[0]);
      for (const m of G) [...left].forEach(q => { if (near(m, q)) { left.delete(q); G.push(q); } });
      const lost = m => 6 + m.a.n / 1e5;
      // to begin with, the one with more creeks first, each at its best place still free; then better ones are looked for,
      // the area with the fewest places left first (one with none left has no name)
      let best = {set: new Map(), far: 0}, tries = 0;
      G.sort((p, q) => q.a.n - p.a.n).forEach(m => { const c = m.at.find(c => ![...best.set.values()].some(g => over(g.box, c.box))); best.far += c ? c.far : lost(m); if (c) best.set.set(m, c); });
      (function next(open, set, far) {
        const [none, some] = [open.filter(o => !o[1].length), open.filter(o => o[1].length)];
        far += none.reduce((t, o) => t + lost(o[0]), 0);
        const most = set.size + some.length;
        if (most < best.set.size || (most === best.set.size && far >= best.far) || ++tries > 12000) return;
        if (!some.length) { best = {set, far}; return; }
        const [m, cs] = some.reduce((p, q) => q[1].length < p[1].length ? q : p), rest = some.filter(o => o[0] !== m);
        cs.forEach(c => next(rest.map(o => [o[0], o[1].filter(d => !over(d.box, c.box))]), new Map([...set, [m, c]]), far + c.far));
        next(rest, set, far + lost(m));
      })(G.map(m => [m, m.at]), new Map(), 0);
      best.set.forEach((c, m) => got.set(m, c));
    }
    return new Map(list.map(m => { const c = got.get(m), at = [...(c ? [c] : []), ...m.at.filter(x => x !== c)];
      return [m.a.k, {t: m.t, r: (c ? -1e7 : 0) - m.a.n, at: at.length ? at.flatMap(x => [x.k, x.em]) : ["center", [0, 0]]}]; }));
  }
  const OPEN = 0.6, SHUT = 1.6;       // a region opens from this much farther out than it fits, and closes from that
  // The front page's list and regions (index.html: #om-css, #om-front, #om-areas): there on the front page itself; a
  // region's page fetches them once its own map is up. Null when it can't be had (no connection, not saved): then the
  // region is alone, as its page was before
  function front() {
    return frontP || (frontP = (async () => {
      let d = document;
      if (!document.getElementById("om-areas")) {
        const r = await fetch(HOME + "index.html");
        if (!r.ok) throw new Error(r.status + " for the front page");
        d = new DOMParser().parseFromString(await r.text(), "text/html");
        if (!d.getElementById("om-areas")) throw new Error("the front page has no list of maps");
        document.head.appendChild(document.importNode(d.getElementById("om-css"), true));
        const f = document.importNode(d.getElementById("om-front"), true);
        f.querySelectorAll("a[href]").forEach(a => { a.href = new URL(a.getAttribute("href"), HOME).href; });
        document.body.appendChild(f);
      }
      const J = JSON.parse(d.getElementById("om-areas").textContent);
      AREAS = J.areas; ZW = J.zw; CREDIT = J.credit ? " · " + J.credit : ""; frontT = d.title;
      frontPanel();
      return true;
    })().catch(e => { console.warn("onemap: " + e); frontP = null; return null; }));
  }

  // ================================================================ the country: overview.pmtiles
  function country() {
    if (map.getSource("overview")) return;
    const up = "om-regions", src = {source: "overview"};
    map.addSource("overview", {type: "vector", url: archive(ROOT + "overview.pmtiles"), attribution: "Streams: USGS 3DEP &amp; NHD" + CREDIT});
    const N = names();
    map.addSource("om-areas", {type: "geojson", data: {type: "FeatureCollection", features: AREAS.flatMap(a => { const [w, s, e, n] = a.b; return [
      {type: "Feature", properties: {a: a.k, box: 1}, geometry: {type: "LineString", coordinates: [[w, s], [e, s], [e, n], [w, n], [w, s]]}},
      {type: "Feature", properties: {a: a.k, t: N.get(a.k).t, r: N.get(a.k).r}, geometry: {type: "Point", coordinates: [(w + e) / 2, (s + n) / 2]}},
      {type: "Feature", properties: {a: a.k, home: a.h[2]}, geometry: {type: "Point", coordinates: [a.h[0], a.h[1]]}}]; })}});
    const lay = l => map.addLayer(l, up);
    lay({id: "om-cover", type: "fill", ...src, "source-layer": "basins", paint: {"fill-opacity": 0}});       // not seen: where each region is (seen)
    lay({id: "om-basin", type: "fill", ...src, "source-layer": "basins", paint: {"fill-color": ["get", "c"], "fill-opacity": 0.13}});
    lay({id: "om-basin-o", type: "line", ...src, "source-layer": "basins", paint: {"line-color": ["get", "c"], "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.4, 7, 1], "line-opacity": 0.7}});
    lay({id: "om-river", type: "line", ...src, "source-layer": "rivers", layout: {"line-cap": "round", "line-join": "round"},
      paint: {"line-color": ["get", "c"], "line-opacity": 0.95, "line-width": ["interpolate", ["linear"], ["zoom"], 3, ["*", 0.25, ["-", ["get", "o"], 3]], 7, ["*", 0.8, ["-", ["get", "o"], 3]]]}});
    lay({id: "om-trail-g", type: "line", ...src, "source-layer": "trail", layout: {"line-cap": "round"}, paint: {"line-color": "#ffd43b", "line-width": ["interpolate", ["linear"], ["zoom"], 3, 2, 7, 6], "line-opacity": 0.5}});
    lay({id: "om-trail", type: "line", ...src, "source-layer": "trail", paint: {"line-color": "#1d1d1f", "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.6, 7, 1.2], "line-dasharray": [5, 4]}});
    lay({id: "om-box", type: "line", source: "om-areas", filter: ["has", "box"], maxzoom: 9, paint: {"line-color": "#0b3d91", "line-width": 1, "line-opacity": 0.8, "line-dasharray": [4, 4]}});
    const top = l => map.addLayer(l);                       // names over everything
    top({id: "om-home", type: "circle", source: "om-areas", filter: ["has", "home"], minzoom: 4, paint: {"circle-radius": 5, "circle-color": "#0b3d91", "circle-stroke-color": "#fff", "circle-stroke-width": 2}});
    top({id: "om-names", type: "symbol", ...src, "source-layer": "names", minzoom: 7,
      layout: {"text-field": ["upcase", ["get", "d"]], "text-font": ["Noto Sans Medium"], "text-size": 11.5, "text-letter-spacing": 0.14, "text-max-width": 40,
               "symbol-sort-key": ["-", 0, ["get", "k"]], "text-padding": 8},
      paint: {"text-color": ["get", "c"], "text-halo-color": "#fff", "text-halo-width": 2}});
    top({id: "om-area", type: "symbol", source: "om-areas", filter: ["has", "t"], maxzoom: 8,
      layout: {"text-field": ["get", "t"], "text-font": ["Noto Sans Medium"], "text-size": 13, "text-max-width": 99, "symbol-sort-key": ["get", "r"],
               "text-variable-anchor-offset": ["match", ["get", "a"], ...AREAS.flatMap(a => [a.k, ["literal", N.get(a.k).at]]), ["literal", ["center", [0, 0]]]], "text-justify": "auto", "text-padding": 1},
      paint: {"text-color": "#0b3d91", "text-halo-color": "#fff", "text-halo-width": 2}});
    countrySync();
    map.once("idle", () => setTimeout(keepWhole, 1500, ROOT + "overview.pmtiles"));
  }
  // the country's drawing gives way, region by region, to the region's own: where its twin is drawn, or it is open
  let hidden = "";
  function countrySync() {
    if (!map.getSource("overview")) return;
    const own_ = [...twins.keys()].filter(k => twins.get(k).shown);
    const open = rec && rec.drawn ? rec.key : "";
    if (open) own_.push(open);
    const key = own_.sort().join() + "|" + open;
    if (key === hidden) return;
    hidden = key;
    const not = ks => ["!", ["in", ["get", "a"], ["literal", ks]]];
    ["om-basin", "om-basin-o", "om-river", "om-trail-g", "om-trail"].forEach(id => map.setFilter(id, own_.length ? not(own_) : null));
    map.setFilter("om-names", not([open]));
    map.setFilter("om-area", ["all", ["has", "t"], not([open])]);
    map.setFilter("om-home", ["all", ["has", "home"], not([open])]);
    map.setFilter("om-box", ["all", ["has", "box"], not([open])]);
  }

  // ================================================================ the twins: a region's creeks before and beside it
  // As map3d.html first draws them (its encodings: W, OP, the widths by zoom ZW, which frontmap.py reads from it); beside an
  // open region, as that region's layers are now (likeOpen).
  const W = [0, 0.8, 1.15, 1.7, 2.4, 3.3, 4.4, 5.4], OP = [0, 0.75, 0.85, 0.95, 1, 1, 1, 1];
  function firstLook() {
    const OC = ["max", 1, ["min", 7, ["to-number", ["get", "o"], 1]]], WO = ["at", OC, ["literal", W]];
    const stop = add => ([z, b, g, fl, af]) => [z, ["+", ["max", fl, ["+", b, ["*", ["max", 0, ["-", WO, 0.8]], g]]], ["*", add, af]]];
    const zw = (add, last = 99) => ["interpolate", ["exponential", 1.5], ["zoom"], ...ZW.filter(s => s[0] <= last).flatMap(stop(add))];
    const round = {"line-cap": "round", "line-join": "round"}, order = {...round, "line-sort-key": ["get", "o"]};
    const pw = b => ["interpolate", ["exponential", 1.4], ["zoom"], 8, b * 0.8, 11, b * 1.1, 14, b * 1.5, 16, b * 1.9];
    return [
      {id: "fork-fill", type: "fill", "source-layer": "forks", paint: {"fill-color": ["get", "c"], "fill-opacity": 0.08}},
      {id: "fork-line", type: "line", "source-layer": "forks", paint: {"line-color": "#6b7785", "line-width": 0.8, "line-opacity": 0.5, "line-dasharray": [2, 3]}},
      {id: "divide", type: "line", "source-layer": "divides", paint: {"line-color": "#3d4651", "line-width": ["interpolate", ["linear"], ["zoom"], 8, 1, 13, 2], "line-opacity": 0.6}},
      {id: "lakes", type: "fill", "source-layer": "lakes", paint: {"fill-color": ["get", "c"], "fill-opacity": 0.55}},
      {id: "lakes-o", type: "line", "source-layer": "lakes", filter: ["!", ["get", "dry"]], paint: {"line-color": ["get", "e"], "line-width": 1.2}},
      {id: "streams-lo", type: "line", "source-layer": "streams-lo", maxzoom: 10, layout: order, paint: {"line-color": ["get", "cd"], "line-width": zw(0, 10), "line-opacity": 0.85}},
      {id: "halo", type: "line", "source-layer": "streams", filter: ["all", [">=", ["get", "o"], 3], ["!", ["has", "lk"]]], layout: order, paint: {"line-color": "#ffffff", "line-width": zw(2.6), "line-opacity": 0.85}},
      {id: "streams", type: "line", "source-layer": "streams", filter: ["!", ["has", "lk"]], layout: order, paint: {"line-color": ["get", "cd"], "line-width": zw(0), "line-opacity": ["at", OC, ["literal", OP]]}},
      {id: "pct-glow", type: "line", "source-layer": "pct", layout: round, paint: {"line-color": "#ffd43b", "line-width": pw(7), "line-opacity": 0.45, "line-blur": 1}},
      {id: "pct-casing", type: "line", "source-layer": "pct", layout: round, paint: {"line-color": "#ffffff", "line-width": pw(3.4), "line-opacity": 0.9}},
      {id: "pct-core", type: "line", "source-layer": "pct", layout: {"line-join": "round"}, paint: {"line-color": "#1d1d1f", "line-width": pw(1.8), "line-dasharray": [3.5, 2.5]}},
    ];
  }
  // the open region's layers that read its tiles and are on, as they are set now (not what the search or "Similar streams"
  // brings out of that region: "iso", "like"), but the look of one drainage in focus stays with the region it is in
  function likeOpen(s) {
    const src = s.p + "vt";
    return s.layers.map(k => map.getLayer(k)).filter(l => l && l.source === src && on(l.id) && !/\/(iso-|like-)/.test(l.id))
      .map(l => { const j = l.serialize(); j.id = j.id.slice(s.p.length); delete j.source; return j; });
  }
  const on = id => !!map.getLayer(id) && map.getLayoutProperty(id, "visibility") !== "none";
  const twins = new Map();               // region -> {shown, ids: Map(layer id -> its spec as last set)}
  const tid = (k, id) => "~" + k + "/" + id;
  function twinSource(k) {
    const id = k + "/vt";
    if (map.getSource(id)) return id;
    const cr = (areaOf(k) || {}).cr;
    map.addSource(id, {type: "vector", url: archive(ROOT + k + "/map.pmtiles"),
      attribution: "USGS NHD · " + (cr || "TNC Natural Flows · PRISM Group, Oregon State University") +
        " · Roads, trails, parking © <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors · USGS National Digital Trails · USFS"});
    return id;
  }
  function twinDraw(k, look) {
    const source = twinSource(k), t = twins.get(k) || {shown: false, ids: new Map()}, want = new Map(look.map(l => [l.id, l]));
    twins.set(k, t);
    [...t.ids.keys()].forEach(id => { if (!want.has(id)) { map.removeLayer(tid(k, id)); t.ids.delete(id); } });
    look.forEach((l, i) => {
      const was = t.ids.get(l.id), id = tid(k, l.id);
      if (!was) {
        const next = look.slice(i + 1).find(x => t.ids.has(x.id));
        map.addLayer(Object.assign({}, l, {id, source}), next ? tid(k, next.id) : "om-regions");
      } else {
        for (const [part, set] of [["paint", "setPaintProperty"], ["layout", "setLayoutProperty"]]) {
          const a = was[part] || {}, b = l[part] || {};
          new Set([...Object.keys(a), ...Object.keys(b)]).forEach(p => { if (JSON.stringify(a[p]) !== JSON.stringify(b[p])) map[set](id, p, b[p]); });
        }
        if (JSON.stringify(was.filter) !== JSON.stringify(l.filter)) map.setFilter(id, l.filter || null);
      }
      t.ids.set(l.id, l);
    });
    // drawn once its tiles for this view are in: the country's drawing goes then
    if (!t.shown && !t.wait) {
      t.wait = true;
      drawn(source).then(ok => { t.wait = false; if (ok && twins.get(k) === t) { t.shown = true; countrySync(); } });
    }
  }
  function twinDrop(k, source) {
    const t = twins.get(k);
    if (t) { t.ids.forEach((l, id) => { if (map.getLayer(tid(k, id))) map.removeLayer(tid(k, id)); }); twins.delete(k); }
    if (source && map.getSource(k + "/vt") && !(rec && rec.key === k)) map.removeSource(k + "/vt");
  }
  // resolved once a source has the tiles of the view and they have been drawn: true; false after a while without them (no
  // connection, a move that goes on)
  function drawn(source, ms = 4000) {
    return new Promise(ok => {
      let n = 0;
      const t = setTimeout(end, ms, false);
      function end(is) { clearTimeout(t); map.off("render", look); ok(is); }
      function look() {
        if (!map.getSource(source)) return end(false);          // gone again
        if (!map.isSourceLoaded(source)) return;
        if (broken.has(source)) return end(false);               // its tiles failed (no connection)
        if (++n >= 2) end(true); else map.triggerRepaint();
      }
      map.on("render", look);
      map.triggerRepaint();
    });
  }
  const NEAR_Z = 7;                      // the creeks of the regions around, from this zoom
  let lookT = 0;
  function restyled(s) { if (s === rec && !own) { clearTimeout(lookT); lookT = setTimeout(twinSync, 120); } }
  function twinSync() {
    if (!AREAS.length || !started) return;
    const z = map.getZoom(), c = map.getCenter(), near = AREAS.filter(a => inView(a) && (z >= NEAR_Z || (within(a.v, c) && z >= fitZ(a) - OPEN - 0.8)) && !(rec && rec.key === a.k));
    const look = near.length ? (rec && rec.up ? likeOpen(rec) : firstLook()) : [];
    if (rec && !rec.up) return;                 // its layers are going in
    quiet(() => {
      near.forEach(a => twinDraw(a.k, look));
      // those out of sight go once there are more than a few (each keeps its tiles in memory)
      const off = [...twins.keys()].filter(k => !near.some(a => a.k === k) && !(rec && rec.key === k) && !rests.has(k));
      off.forEach(k => { const a = areaOf(k); if (!a || !inView(a) || z < NEAR_Z - 1.5) twinDrop(k, true); });
      // and the tiles of regions nothing draws any more
      if (!busy) AREAS.forEach(({k}) => { if (!twins.has(k) && !(rec && rec.key === k) && !rests.has(k) && map.getSource(k + "/vt")) map.removeSource(k + "/vt"); });
    });
    countrySync();
  }

  // Creeks of the open region that couldn't be loaded where the map is: the page then doesn't say it shows them all
  // (map_shell.js, on "creeks-missing"), and with no connection a note says why
  const tilesOf = id => ((map.style || {}).tileManagers || {})[id];
  const headless = id => broken.has(id) && tilesOf(id) && !tilesOf(id)._sourceLoaded;       // not even its file's head came
  const offline = () => { const O = window.StreamsOffline; return !!(O && O.net) && !O.net(); };
  // of a region's creeks in the view: "whole", "part", "none"; null while they are on their way
  function creeksOf(k) {
    const T = tilesOf(k + "/vt"), off = offline();
    if (!T) return null;
    if (headless(k + "/vt") || (off && !T._sourceLoaded)) return "none";
    const tiles = T._inViewTiles ? T._inViewTiles.getAllTiles() : [], here = t => /^(loaded|reloading|expired)$/.test(t.state);
    if (tiles.some(t => t.state === "errored" || (off && !here(t)))) return tiles.some(t => here(t) && Object.keys(t.buckets || {}).length) ? "part" : "none";
    return tiles.every(here) ? "whole" : null;
  }
  // Whether any of a region is seen where no other region's creeks are drawn (whole: those that are). By the country's
  // drainages, a look every 64 px, then every 20; not under the bar or a phone's sheet, nor in the last 12 px at the rim
  function seen_(a, whole) {
    const c = map.getContainer(), m = c.getBoundingClientRect(), edge = (id, side) => { const e = document.getElementById(id); return e && e.offsetHeight && getComputedStyle(e).position === "fixed" ? e.getBoundingClientRect()[side] - m.top : null; };
    let [x0, y0, x1, y1] = [12, Math.max(12, edge("om-top", "bottom") || 0, edge("shell-top", "bottom") || 0), c.clientWidth - 12, Math.min(c.clientHeight - 12, (narrow() && edge("shell-home", "top")) || Infinity)];
    if (map.getPitch() < 1 && !map.getBearing()) {
      const p = map.project([a.v[0], a.v[3]]), q = map.project([a.v[2], a.v[1]]);
      [x0, y0, x1, y1] = [Math.max(x0, p.x), Math.max(y0, p.y), Math.min(x1, q.x), Math.min(y1, q.y)];
    }
    if (x1 <= x0 || y1 <= y0) return false;
    const known = map.getLayer("om-cover") && map.isSourceLoaded("overview") && !broken.has("overview");
    if (known && !map.queryRenderedFeatures([[x0, y0], [x1, y1]], {layers: ["om-cover"], filter: ["==", ["get", "a"], a.k]}).length) return false;
    const at = (x, y) => { if (known) return map.queryRenderedFeatures([x, y], {layers: ["om-cover"]}).map(f => f.properties.a);
      const ll = map.unproject([x, y]); return AREAS.filter(b => within(b.v, ll)).map(b => b.k); };
    for (const d of [64, 20]) for (let y = (y0 + y1) / 2 % d + y0 - d; y <= y1; y += d) for (let x = (x0 + x1) / 2 % d + x0 - d; x <= x1; x += d) {
      if (x < x0 || y < y0) continue;
      const on_ = at(x, y);
      if (on_.includes(a.k) && !on_.some(k => whole.has(k))) return true;
    }
    return false;
  }
  // The regions in view whose creeks aren't all drawn because they couldn't be loaded, each with what there is of it. "shut": the one
  // the map stands over couldn't be opened, its creeks being drawn all the same. "far": beside an open region, farther out than
  // its neighbors' creeks are drawn, with no connection (one that is saved has them closer in: creeksIn)
  function lacking() {
    const z = map.getZoom(), c = map.getCenter(), open = rec && areaOf(rec.key), whole = new Set(), out = [];
    const over = a => within(a.v, c) && z >= fitZ(a) - OPEN && !(open && within(open.v, c, 0.02));
    const near = AREAS.filter(a => inView(a) && (z >= NEAR_Z || a === open || over(a) || (open && offline())))
      .map(a => [a, creeksOf(a.k) || (failed.has(a.k) ? "none" : offline() && open && z < NEAR_Z ? "far" : null)]);
    near.forEach(([a, how]) => { if (how === "whole") whole.add(a.k); });
    near.forEach(([a, how]) => {
      if (how === "part" || how === "none" || how === "far") { if (seen_(a, whole)) out.push({a, how}); }
      else if (how === "whole" && a !== open && failed.has(a.k) && over(a)) out.push({a, how: "shut"});
    });
    // the one under the middle first, then the largest in view
    const b = map.getBounds(), share = a => Math.max(0, Math.min(a.v[2], b.getEast()) - Math.max(a.v[0], b.getWest())) * Math.max(0, Math.min(a.v[3], b.getNorth()) - Math.max(a.v[1], b.getSouth()));
    return out.sort((p, q) => within(q.a.v, c) - within(p.a.v, c) || share(q.a) - share(p.a));
  }
  // A line under the bar says so, for as long as they are in view
  const kept_ = new Map();               // region -> whether some of it is saved on this device (offline.js)
  function shutLine(list) {
    let e = document.getElementById("om-shut");
    if (!list.length) { if (e) e.remove(); return; }
    if (!e) {
      e = document.createElement("div");
      e.id = "om-shut"; e.setAttribute("role", "status");
      e.style.cssText = "position:fixed;z-index:7;box-sizing:border-box;max-width:min(420px,calc(100vw - 76px));padding:7px 12px;border-radius:12px;background:#fff4e6;color:#8a4b08;"
        + "border:1px solid #ffd8a8;box-shadow:0 1px 6px rgba(0,0,0,.18);font:600 13px/1.35 system-ui,-apple-system,sans-serif;display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px";
      e.innerHTML = '<span style="flex:1 1 165px"></span><button type="button" style="flex:none;min-height:36px;padding:0 12px;border:0;border-radius:9px;background:#8a4b08;color:#fff;font:inherit;cursor:pointer">Try again</button>';
      e.lastChild.addEventListener("click", tryAgain);
      document.body.appendChild(e);
      const n = map.getContainer().querySelector(".ofl-net");      // the passing note on the same
      if (n && list.some(({a}) => n.textContent.startsWith(a.t))) n.style.display = "none";
    }
    const off = offline(), one = list.length === 1, how = list[0].how, all = h => list.every(x => x.how === h), names = list.map(x => x.a.t);
    const big = all("none") && map.getLayer("om-river") ? new Set(map.queryRenderedFeatures({layers: ["om-river"]}).map(f => f.properties.a)) : new Set();
    const who = names.length < 3 ? names.join(" and ") : `${names[0]} and ${names.length - 1} more maps here`, part = list.every(x => kept_.get(x.a.k));
    const is = !off ? (list.every(x => failed.has(x.a.k)) ? "didn't open" : "didn't load") : part ? `${one ? "is" : "are"} saved only in part` : `${one ? "isn't" : "aren't"} saved`;
    const what = how === "shut" && one ? "only its creeks are drawn" : !all("none") ? `some of ${one ? "its" : "their"} creeks are missing`
      : list.some(x => big.has(x.a.k)) ? `only ${one ? "its" : "their"} biggest rivers are drawn` : "no creeks here";
    const t = `${who} ${is}: ${what}`;
    if (e.firstChild.textContent !== t) e.firstChild.textContent = t;
    const m = map.getContainer().getBoundingClientRect(), under = ["om-top", "shell-top", "shell-notes"].map(i => document.getElementById(i)).filter(b => b && b.offsetHeight && getComputedStyle(b).position === "fixed").map(b => b.getBoundingClientRect().bottom);
    e.style.top = Math.max(m.top + 10, ...under.map(b => b + 8)) + "px";
    e.style.left = m.left + (narrow() ? 10 : 56) + "px";
  }
  // "Try again": the connection is looked at, then the region is opened (rest_) and its missing tiles asked for. By itself
  // too while the line stands, after 20 s, 40 s, then every 80 s: a connection that comes back under a bar of signal tells nobody
  async function tryAgain() {
    const O = window.StreamsOffline, was = offline();
    if (O && O.check) await O.check();                          // (back: what follows is done by onNet below)
    if (offline() || was) return;
    failed.clear();
    askAgain();
    quiet(rest_);
  }
  // what didn't come is asked for again: a file whose head is missing from the start, else the tiles that failed
  function askAgain() {
    if (!broken.size) return;
    const ids = [...broken], bare = new Set(ids.filter(headless));
    broken.clear();
    quiet(() => ids.forEach(id => {
      const k = id.replace(/\/vt$/, ""), s = map.getSource(id);
      if (twins.has(k)) twinDrop(k, true); else if (s && bare.has(id) && s.setUrl) s.setUrl(s.url); else if (s) map.refreshTiles(id);
    }));
    twinSync();
  }
  let againN = 0, againT = 0, lineN = 0, lineT = 0;
  // our own tiles that failed with the connection there (a dropped request, a busy server), after 1, 4, 15 and then every 45 s
  function askSoon(id) {
    const s = map.getSource(id);
    if (againT || offline() || !s || !/^pmtiles:/.test(s.url || "")) return;
    quiet(() => { againT = setTimeout(() => { againT = 0; if (!offline()) askAgain(); }, [1000, 4000, 15000, 45000][Math.min(againN++, 3)]); });
  }
  let missing = false, inT = 0, asking = false;
  function creeksIn() {
    if (!map.style || !started) return;
    clearTimeout(inT);
    const off = offline(), O = window.StreamsOffline;
    if (!off) kept_.clear();
    let list = lacking();
    // (whether they are saved is asked first: "isn't saved" is said of none that is)
    const ask = off && O.saved ? list.filter(({a}) => !kept_.has(a.k)) : [];
    if (ask.length) {
      if (asking) return;
      asking = true;
      Promise.all(ask.map(({a}) => O.saved(a.k).catch(() => false).then(v => { kept_.set(a.k, v); }))).then(() => { asking = false; quiet(() => setTimeout(creeksIn, 0)); });
      return;
    }
    list = list.filter(x => !(x.how === "far" && kept_.get(x.a.k))).map(x => x.how === "far" ? {a: x.a, how: "none"} : x);
    shutLine(list);
    clearTimeout(lineT);
    if (!list.length) lineN = 0;
    else quiet(() => { lineT = setTimeout(() => { lineN++; if (document.hidden) creeksIn(); else tryAgain(); }, 20000 * 2 ** Math.min(lineN, 2)); });
    // (without the list of regions, a page by itself: its own creeks)
    const any = !!rec && (AREAS.length ? list.some(x => x.how !== "shut") : /part|none/.test(creeksOf(rec.key) || ""));
    if (any !== missing) { missing = any; document.dispatchEvent(new CustomEvent("creeks-missing")); }
  }
  // With a bar of signal and no data a tile stays on its way for long, and the map never comes to "idle": looked at a while after
  // it has come to rest too, and the connection with it where creeks are still on their way
  function creeksSoon() {
    clearTimeout(inT);
    const late = () => [...twins.keys(), rec && rec.key].some(k => k && tilesOf(k + "/vt") && !creeksOf(k)), O = window.StreamsOffline;
    quiet(() => { inT = setTimeout(() => { if (offline()) creeksIn(); else if (O && O.check && late()) O.check(); }, offline() ? 900 : 4000); });
  }

  // ================================================================ opening a region in the map
  const got = new Map();                 // region -> its page, fetched and read: {title, nodes, css, code}
  const scripts = new Map();             // a page's code -> the function it was made into (the same code for most regions)
  const page = k => ROOT + k + "/" + PAGE;
  // asked again twice where the request failed (a dropped one, a busy server), after 0.7 and 2.5 s
  async function tries(f) {
    for (const ms of [700, 2500, 0]) {
      try { return await f(); } catch (e) { if (!ms || (e && e.final) || !navigator.onLine || offline()) throw e; }
      await sleep(ms);
    }
  }
  const ask = (url, how) => tries(async () => {
    const stop = new AbortController(), t = setTimeout(() => stop.abort(), 25000);
    try {
      const r = await fetch(url, {signal: stop.signal, ...how});
      if (!r.ok) throw Object.assign(new Error(`${r.status} for ${url}`), {final: r.status < 500 && r.status !== 429 && r.status !== 408});
      return await r.text();
    } catch (e) { if (stop.signal.aborted) e = Object.assign(new Error(`nothing came for 25 s: ${url}`), {final: true}); throw e; }
    finally { clearTimeout(t); }
  });
  // its page and its data, on their way before it is needed
  function prepare(k) {
    if (got.has(k)) return got.get(k);
    const base = ROOT + k + "/", L = window.StreamsLoad;
    // the data and the tiles' head too: nothing on the screen changes before all it takes is here (without the data a region
    // is a white page). With no connection a saved region's tiles may be some spots' alone, without a head
    const data = L.ready ? L.ready(["map3d_core.js"], base) : L.prefetch(["map3d_core.js"], base);
    const head = tries(() => tileFile(base + "map.pmtiles").getHeader()).catch(e => { if (navigator.onLine && !offline()) throw e; });
    const p = (async () => {
      // (the site's page, not one the browser kept from before a publish: "no-cache" asks whether it is still current)
      let t = await ask(page(k) + "?one-map", {cache: "no-cache"});
      if (!t.includes(` data-one="${ONE}"`)) return null;      // a page made for another onemap.js (or none): opened as a page
      t = t.replace(/<!--site-mark-(\w+)-->[\s\S]*?<!--\/site-mark-\1-->/g, "");      // the test site's bar and storage: here already
      const d = new DOMParser().parseFromString(t, "text/html"), code = [];
      for (const s of d.querySelectorAll("script")) {
        const src = s.getAttribute("src");
        // (what makes a page the 2D one is this file's to say: enter)
        if (!src) { if ((!s.type || /javascript/.test(s.type)) && !/^\s*window\.MAP_FLAT = 1;\s*$/.test(s.textContent)) code.push(s.textContent); continue; }
        if (/(maplibre-gl|pmtiles|offline|load|onemap)\.js/.test(src)) continue;           // here once for all
        const u = new URL(src, base);
        u.searchParams.set("one-map", k);
        code.push(await ask(u.href));
      }
      const own = d.getElementById("streams-files");
      if (L.marks) L.marks(base, own ? JSON.parse(own.textContent) : {});
      await data; await head;
      await settle(base + "map.pmtiles");
      return {title: d.title, css: [...d.querySelectorAll("style")].map(e => e.textContent), code: code.join("\n;\n"),
              nodes: [...d.body.children].filter(e => e.id !== "map" && !/^(SCRIPT|STYLE)$/.test(e.tagName))};
    })();
    [p, head, Promise.resolve(data)].forEach(x => x.catch(() => {}));
    p.catch(() => got.delete(k));
    got.set(k, p);
    return p;
  }
  // "&on=.. &mode=.." of the address you leave: the layers, colours and filters go on into the next region; the drainage in
  // focus, the search and "Similar streams" are of the region they were made in
  let carried = [];                      // ["on=trails", "mode=fish", ...]
  const carry = () => { carried = location.hash.split("&").slice(1).filter(p => !/^(focus|fork|q|sel|like|gauge)=/.test(p)); };
  // ... with the base map, the shading and the names as they are on the screen, said outright: the next region keeps them
  // whatever it was last left with
  function kept() {
    const set = {on: new Set(), off: new Set()}, ps = [];
    carried.forEach(p => { const [, k, v] = /^(\w+)=(.*)$/.exec(p) || []; if (set[k]) v.split(",").filter(Boolean).forEach(x => set[k].add(x)); else if (k !== "base") ps.push(p); });
    [["hillshade", "hillshade"], ["labels", "labels-ref"]].forEach(([k, id]) => { set.on.delete(k); set.off.delete(k); set[on(id) ? "on" : "off"].add(k); });
    ["on", "off"].forEach(k => { if (set[k].size) ps.unshift(k + "=" + [...set[k]].join(",")); });
    return [...ps, "base=" + baseNow()].map(p => "&" + p).join("");
  }
  const viewPart = () => { const c = map.getCenter(); return `${c.lat.toFixed(5)},${c.lng.toFixed(5)},${+(map.getZoom() + 1).toFixed(2)}` +
    (FLAT ? "" : `,${Math.round(map.getPitch())},${Math.round(map.getBearing())}`); };
  const address = (url, push) => { try { history[push ? "pushState" : "replaceState"](null, "", url); } catch (e) { /* too many in a row */ } };

  // With no connection a region that isn't saved stays shut, also where the browser has some of its files left from a visit
  // (GitHub Pages lets it keep them 10 minutes): it opened, with creeks missing
  async function inReach(k) {
    const O = window.StreamsOffline;
    // (a page takes the connection to be there until its first look at it is back: that is waited for)
    return !O || !O.saved || (O.sure ? await O.sure() : O.net()) || await O.saved(k);
  }
  const seen = new Set();
  let busy = null, want = null;          // the region being opened; the newest wish while one is
  const failed = new Map();              // region -> when it couldn't be opened (no connection): tried again after a while
  // how: {hash: what follows "#" (a link's), then: called once it is up, step: true to have Back return to the country as it
  // was before (go() below makes its own step)}
  async function enter(k, how = {}) {
    if (rec && rec.key === k) { if (how.then) how.then(rec); return; }
    if (busy) { want = () => enter(k, how); return; }
    busy = k;
    let s = null;
    try {
      if (!(await inReach(k))) throw new Error(`no connection, and ${k} isn't saved`);
      const P = await prepare(k);
      if (!P) { location.assign(page(k) + "#" + (how.hash || viewPart())); return; }
      if (!how.hash && (map.isMoving() || !wished(k))) return;   // moved on meanwhile (it is asked again at rest)
      const css = [...document.querySelectorAll("style")].map(e => e.textContent);
      P.css.forEach(c => { if (!css.includes(c)) { const e = document.createElement("style"); e.textContent = c; document.head.appendChild(e); } });
      if (rests.has(k)) closeLayers(rests.get(k));                // you turned back before its last layers were out
      const old = rec, veil = old ? ghost() : null;
      if (old) { carry(); close(old); }
      s = rec = new Region(k);
      s.still = true;
      document.body.classList.add("om-wait");
      document.title = P.title.replace(/ · [23]D$/, FLAT ? " · 2D" : " · 3D");
      const h = how.hash || viewPart() + kept();
      address(page(k) + QUERY + "#" + h, !old && how.step);
      if (window.StreamsOffline && StreamsOffline.enter) StreamsOffline.enter(k);
      document.body.append(...P.nodes.map(n => document.importNode(n, true)));
      s.names = namesIn(P.code);
      s.names.add("StreamsTiles");
      ways();
      if (!scripts.has(P.code)) scripts.set(P.code, new Function(P.code));
      scripts.get(P.code).call(window);
      // (its own error sheet, or nothing at all of it after 20 s: not a region)
      const sheet = () => { const e = document.getElementById("err"); return !!e && e.style.display === "block"; };
      for (let up = false, t0 = performance.now(); !up && s === rec && performance.now() - t0 < 20000 && !sheet();) up = await Promise.race([s.ready.then(() => true), sleep(300)]);
      if (s !== rec) return;
      if (sheet() || !s.layers.length) throw new Error(`${k} didn't come up`);
      s.still = false;
      s.up = true;
      if (!FLAT && !map.terrain) { terrain(relief); rise(true, 500); }
      const ids = new Set();                                     // a style of the region's code that is there already
      document.querySelectorAll("style[id]").forEach(e => { if (ids.has(e.id)) e.remove(); else ids.add(e.id); });
      fillGo();
      if (old) rests.set(old.key, old);
      settle(s, old);
      await drawn(k + "/vt", 1500);
      if (s !== rec) return;
      show(s, veil);
      failed.delete(k);
      if (how.then) how.then(s);
    } catch (e) {
      (navigator.onLine ? console.error : console.warn)(e);
      const a = areaOf(k), again = failed.has(k);
      failed.set(k, Date.now());
      creeksIn();
      // said once, and when it was asked for; not where the line over the map says it (shutLine)
      if (window.StreamsOffline && StreamsOffline.say && (how.hash || !again) && !(a && lacking().some(x => x.a === a))) StreamsOffline.say(map.getContainer(),
        `${a ? a.t : "This map"} didn't open: ${!navigator.onLine || !StreamsOffline.net() ? "no connection, and it isn't saved here" : "try again in a moment"}`);
      if (s) { close(s); closeLayers(s); address(HOME + QUERY + "#" + viewPart()); frontShow(); }
    } finally {
      busy = null;
      document.body.classList.remove("om-wait");
      const w = want; want = null;
      if (w) w(); else if (map && !map.isMoving()) rest_();
    }
  }
  // the creeks change hands without a gap: what was drawn before (the country's rivers, the region's twin, the last
  // region's own layers) goes once what takes its place is on the screen
  const rests = new Map();               // regions left whose layers are still in, until their twins are drawn
  async function settle(s, old) {
    while (s === rec && !(await drawn(s.key + "/vt", 8000)));
    if (s === rec) { s.drawn = true; quiet(() => twinDrop(s.key)); }
    twinSync();
    if (!old) return;
    if (twins.has(old.key)) await drawn(old.key + "/vt", 3000);
    closeLayers(old);
  }
  function show(s, veil) {
    document.body.classList.remove("om-wait", "om-front", "om-list");
    if (!veil) { document.body.classList.add("om-new"); setTimeout(() => document.body.classList.remove("om-new"), 400); }
    else { veil.style.opacity = 0; setTimeout(() => veil.remove(), 220); }
  }
  // the panels of the region you leave, as a picture over the next one's while those are built (in a shadow tree, so
  // nothing finds them)
  function ghost() {
    const g = document.createElement("div"), sh = g.attachShadow({mode: "open"}), b = document.createElement("div");
    g.id = "om-ghost";
    b.className = document.body.className;
    b.style.cssText = document.body.style.cssText;
    ["--top", "--sheet"].forEach(v => b.style.setProperty(v, getComputedStyle(document.body).getPropertyValue(v)));
    [...document.querySelectorAll("style, link[rel=stylesheet]")].forEach(e => { const c = e.cloneNode(true); if (e.sheet && e.sheet.href) c.href = e.sheet.href; sh.appendChild(c); });
    const fix = document.createElement("style");
    fix.textContent = ".sh-chips,.sh-fbar{flex-wrap:nowrap}@media (min-width:641px){.sh-chips,.sh-fbar{flex-wrap:wrap}}";
    b.style.font = getComputedStyle(document.body).font; b.style.color = getComputedStyle(document.body).color;
    sh.append(fix, b);
    [...document.body.children].forEach(e => { if (!stays(e) && !e.hidden) b.appendChild(e.cloneNode(true)); });
    document.body.appendChild(g);
    return g;
  }

  // ---- out to the country ----
  async function leave() {
    const s = rec;
    if (busy) { want = leave; return; }
    if (!s) return;
    carry();
    const v = viewPart();
    close(s);
    address(HOME + QUERY + "#" + v);
    frontShow();
    rests.set(s.key, s);
    quiet(() => twinDraw(s.key, firstLook()));
    await drawn(s.key + "/vt", 1500);
    closeLayers(s);
    twinSync();
  }

  // ---- which region the map is in, once it has come to rest ----
  let restT = 0;
  function wished(k) {
    const a = areaOf(k), z = map.getZoom(), c = map.getCenter();
    return a && within(a.v, c, 0.02) && z >= fitZ(a) - OPEN;
  }
  // the regions that open where the map stands, one that couldn't be opened just now too
  const under = () => { const z = map.getZoom(), c = map.getCenter(); return AREAS.filter(a => within(a.v, c) && z >= fitZ(a) - OPEN); };
  function pick() {
    const z = map.getZoom(), c = map.getCenter();
    if (rec) {
      const a = areaOf(rec.key);
      if (!a) return rec.key;                             // a region the list doesn't have: alone, as its page was
      if (z >= fitZ(a) - SHUT && within(a.v, c, 0.02)) return rec.key;
      if (z >= fitZ(a) - SHUT && inView(a) && (rec.held && Date.now() - rec.held < 8000)) return rec.key;
    }
    const in_ = under().filter(a => !(Date.now() - (failed.get(a.k) || 0) < 15000));
    if (in_.length) {                                    // two that overlap: the one whose middle is nearer
      const far = a => Math.hypot((c.lng - (a.v[0] + a.v[2]) / 2) / (a.v[2] - a.v[0]), (c.lat - (a.v[1] + a.v[3]) / 2) / (a.v[3] - a.v[1]));
      return in_.sort((p, q) => far(p) - far(q))[0].k;
    }
    // between regions: the last one stays while it is well in sight
    if (rec) { const a = areaOf(rec.key); if (z >= fitZ(a) - SHUT && inView(a)) return rec.key; }
    return null;
  }
  const holding = () => document.body.classList.contains("pop-open") || document.body.classList.contains("om-list");
  function rest_() {
    if (!AREAS.length) return;
    clearTimeout(restT);
    restT = setTimeout(async () => {
      if (map.isMoving() || flying) return;
      twinSync();
      creeksSoon();
      const k = pick();
      // (the list over a phone's map: its address has no view, so a reload and Back come to the list; a view that opens a
      // region isn't kept, nor one that will once the connection is back: Back comes to the one before it)
      if (!rec && !k && !under().length && !document.body.classList.contains("om-list")) { address(HOME + QUERY + "#" + viewPart()); stood = location.href; }
      if (holding()) { restT = setTimeout(rest_, 700); return; }          // a card is open, or the list is over the map
      if (k === (rec ? rec.key : null) || busy) return;
      if (k) enter(k, {step: canReturn()}); else { leave(); if (!rec && !under().length) stood = location.href; }
    }, 160);
  }
  // while the map moves: the page and data of the region it is heading into come in ahead, and its creeks
  let aheadT = 0;
  function ahead() {
    const now = performance.now();
    if (now - aheadT < 150 || !AREAS.length) return;
    aheadT = now;
    const z = map.getZoom(), c = map.getCenter(), a = AREAS.find(x => !(rec && rec.key === x.k) && within(x.v, c) && z >= fitZ(x) - OPEN - 1.2);
    if (a) prepare(a.k).catch(() => {});
    if (z >= NEAR_Z || a) twinSync();
  }

  // ================================================================ going to a region, to all of them, to a link
  let flying = false;
  // view: {center, zoom} or none (the region whole); fast: no flight (from the list that covers the map)
  // (push: Back returns to where you are now, as when each map was a page of its own; not when Back itself brought you)
  // Whether Back can return to this address as the country: no region opens at its view (a link right into a region would
  // open it again, and Back would never get out)
  let stood = "";
  const canReturn = () => !location.hash || location.href === stood;
  const step = () => address(rec ? location.href : HOME + QUERY + "#" + viewPart(), true);
  function go(k, {hash, fast, push = true, then} = {}) {
    const a = areaOf(k);
    if (!a) { location.assign(page(k) + (hash ? "#" + hash : "")); return; }
    prepare(k).catch(() => {});
    document.body.classList.remove("om-list");
    if (push) step();
    const m = /^(-?[\d.]+),(-?[\d.]+)(?:,([\d.]+))?/.exec(hash || "");
    const v = /^[^&]*/.exec(hash || "")[0].split(","), tilt = FLAT ? {} : {pitch: v[3] ? +v[3] : map.getPitch() > 5 ? map.getPitch() : 50, bearing: v[4] ? +v[4] : map.getBearing()};
    const to = Object.assign(m ? {center: [+m[2], +m[1]], zoom: m[3] ? +m[3] - 1 : 13} : map.cameraForBounds(boxOf(a), {padding: 30}), tilt);
    // (a link's own words after its view win; one with a view alone keeps what is on)
    const at = () => { flying = false; if (rec) carry(); enter(k, {hash: hash && m ? hash + (hash.includes("&") ? "" : kept()) : viewPart() + kept(), then}); };
    if (fast) { map.jumpTo(to); at(); return; }
    flying = true;
    map.once("moveend", at);
    map.flyTo(Object.assign({duration: narrow() ? 1500 : 1800, curve: 1.3, essential: true}, to));
  }
  function all(fast) {
    const [box, how] = everywhere();
    map.fitBounds(box, Object.assign({duration: fast ? 0 : 1600, essential: true}, how));
  }
  // the menu's "Map of all areas" and "Go to another area" (map3d.html areasel): false where the list of regions isn't
  // here (no connection), and the page goes there by its address
  function goTo(k) {
    if (!AREAS.length || !map) return false;
    if (k === "*") { step(); all(); } else if (areaOf(k)) go(k); else return false;
    return true;
  }
  // links between the maps open in place: another region's map, this one's at another spot or in 3D
  document.addEventListener("click", e => {
    if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest && e.target.closest("a[href]");
    if (!a || !a.href.startsWith(ROOT) || (a.target && a.target !== "_self") || a.hasAttribute("download")) return;
    const m = /^([^/?#]+)\/(stream_map(?:_3d)?\.html)(?:\?[^#]*)?(?:#(.*))?$/.exec(a.href.slice(ROOT.length));
    if (m && m[2] !== PAGE && rec && rec.key === m[1] && turn(m[2] === PAGES.flat, {hash: m[3]})) { e.preventDefault(); return; }      // "3D", "2D"
    if (!m || m[2] !== PAGE || !areaOf(m[1])) return;
    e.preventDefault();
    const list = document.body.classList.contains("om-list");
    if (rec && rec.key === m[1] && m[3]) { location.hash = m[3]; return; }       // map3d.html go(), on "hashchange"
    go(m[1], {hash: m[3], fast: list});
  });
  // Back and Forward, and an address typed in: the list, a view of the country, a region
  function follow() {
    const p = location.href.split(/[?#]/)[0].slice(ROOT.length), m = /^([^/]+)\/(stream_map.*)/.exec(p), h = location.hash.slice(1);
    if (m && m[2] !== PAGE && !turn(m[2] === PAGES.flat, {hash: h, push: false, fast: true})) { location.reload(); return; }
    if (m) { if (rec && rec.key === m[1]) return; if (areaOf(m[1])) go(m[1], {hash: h, fast: true, push: false}); else location.reload(); return; }
    if (rec || busy) leave();
    const v = /^(-?[\d.]+),(-?[\d.]+)(?:,([\d.]+))?/.exec(h);
    if (v) { document.body.classList.remove("om-list"); map.jumpTo({center: [+v[2], +v[1]], zoom: v[3] ? +v[3] - 1 : 8}); }
    else { listShow(); if (!narrow()) all(true); }
  }
  window.addEventListener("popstate", () => { if (map && (AREAS.length || (rec && location.pathname.includes(`/${rec.key}/stream_map`)))) follow(); });
  window.addEventListener("hashchange", () => { if (map && !rec && AREAS.length) follow(); });

  // ================================================================ a tap on the country, or on the creeks next door
  let passing = false;
  function tap(e) {
    if (passing || !AREAS.length || flying || busy) return;
    if (window.mapTools && mapTools.measuring && mapTools.measuring()) return;
    const a = AREAS.filter(x => within(x.v, e.lngLat) && !(rec && rec.key === x.k)), R = matchMedia("(pointer: coarse)").matches ? 16 : 6;
    const box = [[e.point.x - R, e.point.y - R], [e.point.x + R, e.point.y + R]];
    const ids = [...twins].flatMap(([k, t]) => [...t.ids.keys()].filter(id => !/^(fork-|divide|halo|pct-glow|pct-casing)/.test(id)).map(id => tid(k, id))).filter(id => map.getLayer(id));
    const f = ids.length ? map.queryRenderedFeatures(box, {layers: ids})[0] : null, k = f && f.layer.id.slice(1, f.layer.id.indexOf("/"));
    if (rec) {
      const mine = rec.layers.filter(id => { const l = map.getLayer(id); return l && l.type !== "fill" && on(id); });
      if (!f || (mine.length && map.queryRenderedFeatures([[e.point.x - 4, e.point.y - 4], [e.point.x + 4, e.point.y + 4]], {layers: mine}).length)) return;
    }
    // a creek of a region that isn't open: the region opens, and the tap goes to it
    if (f) { const ll = e.lngLat; if (rec) carry(); enter(k, {hash: viewPart() + kept(), step: canReturn(), then: s => { s.held = Date.now(); again(ll); }}); return; }
    if (!rec && a.length) go(a.sort((p, q) => (p.v[2] - p.v[0]) - (q.v[2] - q.v[0]))[0].k);
  }
  function again(ll) {
    passing = true;
    try { map.fire("click", {point: map.project(ll), lngLat: ll, originalEvent: new MouseEvent("click"), preventDefault() {}}); }
    finally { passing = false; }
  }

  // ================================================================ the front page's own panels (index.html #om-front)
  const $ = (q, e = document) => e.querySelector(q), $$ = (q, e = document) => [...e.querySelectorAll(q)];
  let saves = null;                      // offline.js's part of the list: which maps are saved
  const styled = f => { if (map.style && map.style._loaded) f(); else map.once("style.load", f); };
  function listShow() {
    document.body.classList.toggle("om-list", narrow());
    address(HOME + QUERY);
  }
  // the front page's panels over the country, in place of a region's
  function frontShow() {
    if (!document.getElementById("om-front")) return;
    document.title = frontT;
    document.body.classList.add("om-front");
    homeControls();
    if (map.terrain) terrain(null);       // so far out it can't be seen; a region puts it back
    layersRead();
    if (saves) saves.again();             // maps saved meanwhile
  }
  // its switches say what the map shows (a base map picked in a region stays)
  function layersRead() {
    const P = $("#om-layers");
    if (!P || !map || !map.getLayer("hillshade")) return;
    $$("input[name=om-base]", P).forEach(r => { r.checked = on("base-" + r.value); });
    $$("input[type=checkbox]", P).forEach(c => { c.checked = on(c.value); });
  }
  const baseNow = () => (BASES.find(([k]) => on("base-" + k)) || ["gray"])[0];
  function setBase(k) { BASES.forEach(([b]) => map.setLayoutProperty("base-" + b, "visibility", b === k ? "visible" : "none")); shade(k === "gray" ? HS : 0.15); }
  function frontPanel() {
    const F = document.getElementById("om-front");
    const cards = () => $$(".om-a", F);
    $("#om-top", F).addEventListener("click", listShow);
    // (a step: Back comes to the list again)
    $(".om-tomap", F).addEventListener("click", () => { document.body.classList.remove("om-list"); address(HOME + QUERY + "#" + viewPart(), true); map.resize(); rest_(); });
    $(".om-near", F).addEventListener("click", () => {
      const msg = $(".om-msg", F), say = t => { msg.hidden = !t; msg.textContent = t; };
      if (!navigator.geolocation) return say("This browser can't tell where you are.");
      navigator.geolocation.getCurrentPosition(pos => {
        const me = new maplibregl.LngLat(pos.coords.longitude, pos.coords.latitude);
        const mi = new Map(AREAS.map(a => [a.k, within(a.v, me) ? 0 : me.distanceTo(new maplibregl.LngLat((a.v[0] + a.v[2]) / 2, (a.v[1] + a.v[3]) / 2)) / 1609.344]));
        cards().sort((p, q) => mi.get(p.dataset.k) - mi.get(q.dataset.k)).forEach(c => { const d = mi.get(c.dataset.k);
          $(".om-far", c).textContent = (d < 1 ? "you're here" : Math.round(d).toLocaleString() + " mi") + " ›"; c.parentElement.appendChild(c); });
        say("");
      }, () => say("Location is blocked or not available: allow it in the browser's settings to sort by distance."),
      {enableHighAccuracy: false, timeout: 15000, maximumAge: 600000});
    });
    const P = $("#om-layers", F), open = on => { P.classList.toggle("open", on); $(".om-lh i", P).textContent = on ? "–" : "+"; };
    $(".om-lh", P).addEventListener("click", () => open(!P.classList.contains("open")));
    $(".om-lay", F).addEventListener("click", () => open(!P.classList.contains("open")));
    P.addEventListener("change", e => {
      const t = e.target;
      if (t.name === "om-base") setBase(t.value);
      else [t.value, ...(t.value === "hillshade" ? ["hs-lo"] : [])].forEach(id => map.setLayoutProperty(id, "visibility", t.checked ? "visible" : "none"));
    });
    // the hover label (a mouse): the creek or drainage and its region
    if (matchMedia("(hover: hover)").matches) hover();
    // with no connection: the saved topo, and the list says which maps are saved (offline.js)
    if (window.StreamsOffline && StreamsOffline.overview) saves = StreamsOffline.overview({cards, areas: AREAS, box: () => map.getContainer(),
      hushed: () => !!rec, base: baseNow,
      setBase: k => styled(() => { setBase(k); layersRead(); }),
      far: on => styled(() => { ["hs-lo", "labels-ref"].forEach(id => map.setLayoutProperty(id, "visibility", on ? "visible" : "none")); layersRead(); })});
  }
  function hover() {
    const tip = quiet(() => new maplibregl.Popup({closeButton: false, closeOnClick: false, className: "om-tip", offset: 10, maxWidth: "280px"}));
    let e = null;
    const look = () => {
      const p = e; e = null;
      if (!p || rec || map.isMoving()) { tip.remove(); return; }
      const ids = ["om-home", ...[...twins.keys()].flatMap(k => [tid(k, "streams"), tid(k, "fork-fill")]), "om-river", "om-trail", "om-basin"].filter(id => map.getLayer(id));
      const fs = map.queryRenderedFeatures([[p.point.x - 3, p.point.y - 3], [p.point.x + 3, p.point.y + 3]], {layers: ids});
      const f = fs.find(x => x.layer.type !== "fill") || fs[0], q = f && f.properties;
      map.getCanvas().style.cursor = f ? "pointer" : "";
      if (!f) { tip.remove(); return; }
      const k = q.a || f.layer.id.slice(1, f.layer.id.indexOf("/")), t = (areaOf(k) || {}).t || "";
      const s = q.home ? `Start: ${esc(q.home)}` : f.sourceLayer === "basins" ? `<b>${esc(q.d)}</b> · ${SQMI(q.k)}<br>${esc(t)}`
        : f.sourceLayer === "forks" ? `<b>${esc(q.drainage)}</b><br>${esc(t)}`
        : f.sourceLayer === "trail" ? `<b>${esc(q.n)}</b>` : `<b>${esc(q.n || (q.va ? `Unnamed creek in ${q.va}` : "Unnamed creek"))}</b><br>${esc(q.d)}` + (q.fs != null ? ` · fish score ${Math.round(q.fs)}` : "");
      tip.setLngLat(p.lngLat).setHTML(s);
      if (!tip.isOpen()) quiet(() => tip.addTo(map));
    };
    map.on("mousemove", p => { if (!e) requestAnimationFrame(look); e = p; });
    map.on("movestart", () => tip.remove());
    const add = map.getCanvas();
    quiet(() => add.addEventListener("mouseleave", () => tip.remove()));
  }
  // the credits start folded behind their "i" (MapLibre shows them open until the map is first dragged)
  const foldCredits = () => $$(".maplibregl-ctrl-attrib.maplibregl-compact-show").forEach(e => { e.classList.remove("maplibregl-compact-show"); e.removeAttribute("open"); });

  // ================================================================ start
  // a region's page: its own code makes the map (map3d.html asks regionMap), and is on record from its first line; the list
  // and the regions around come once it is up
  if (HERE) {
    rec = new Region(HERE[1]);
    const s = rec;
    s.ready.then(async () => {
      s.names = namesIn([...document.scripts].filter(x => !x.src).map(x => x.textContent).join("\n"));
      s.names.add("StreamsTiles");
      s.up = s.drawn = true;
      await new Promise(ok => map.once("idle", ok));
      if (!(await front())) return;
      if (rec === s) fillGo();
      quiet(country);
      twinSync();
    });
  } else {
    const begin = async () => {
      const J = JSON.parse(document.getElementById("om-areas").textContent), v = /^#(-?[\d.]+),(-?[\d.]+)(?:,([\d.]+))?/.exec(location.hash);
      AREAS = J.areas; ZW = J.zw; CREDIT = J.credit ? " · " + J.credit : ""; frontT = document.title;
      makeMap(v ? {center: [+v[2], +v[1]], zoom: v[3] ? +v[3] - 1 : 8} : {bounds: everywhere()[0], fitBoundsOptions: {padding: everywhere()[1].padding}});
      ownControls();
      frontP = Promise.resolve(true);
      frontPanel();
      map.once("load", () => { country(); homeControls(); twinSync(); rest_(); });
      map.once("idle", foldCredits);
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", begin, {once: true}); else begin();
  }

  const own_css = document.createElement("style");
  own_css.id = "om-own";
  own_css.textContent = ".om-flat .maplibregl-ctrl-compass,#map:not(.om-flat) .mt-coords{display:none!important}";
  document.head.appendChild(own_css);
  window.StreamsOne = {missing: () => missing, regionMap, bases: BASES, tileFile, protocol, archive, goTo, enter, go, all, leave, front, turn,
                       // map3d.html: f(flat) is called as the map goes over to 2D (flat) or 3D; the terrain as set
                       turns: f => { if (rec) rec.turned = f; }, relief: () => relief,
                       // map3d.html: a region opened from the map takes the kept layers, colours and filters, not the kept search or focus
                       entering: () => !!(rec && rec.still),
                       first: name => !seen.has(name) && !!seen.add(name),      // once a visit, not once a region
                       state: () => ({open: rec && rec.up ? rec.key : null, busy, twins: [...twins.keys()], areas: AREAS.length, flying}),
                       get map() { return map; }};
})();
