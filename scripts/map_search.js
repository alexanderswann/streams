// Map search (the user, 2026-11-26: search over streams, lakes, zip codes, cities and places, once the maps were on
// MapLibre). 06_map.py inlines this file into stream_map_3d.html, and so into stream_map.html, the same page flat.
// It runs in the browser with no outside service: the names come from the map's own names.js (mapsearch.py, written
// beside the map by tiles.py), fetched the first time the search is opened and saved with the area for offline use.
// What it finds: the map's streams (each named creek once, or once per place where two creeks share a name), lakes,
// waterfalls, swimming holes, fishing access sites, trailheads, stream gauges and drainages, and the Census's cities,
// towns and ZIP codes in and near the map; "lat, lon" goes to that point. A stream, lake, fall, access point or gauge
// is shown whole on the map (its layer turned on if it was off) and its popup opens as a tap would open it (the
// page's openAt); a drainage, a place or a ZIP code is only zoomed to, a place with a marker (× takes it off).
// map3d.html calls:
//   streamSearch.init({map, open(lngLat, point, layerId, properties, featureId), layerOn(overlayKey)})
//                       before its other controls: the search button heads the controls at the top left
//   streamSearch.start()  once the layers are made: what the link carried (below) is shown again
//   streamSearch.part()   the search for the link to the other map: "&q=deep+creek&sel=57" (the text, and the result
//                       chosen: its place in names.js, the same file for both maps); "" with no search. The page
//                       hears "streamsearch" on document when it changes.
// With the page shell (map_shell.js: a bar with #shell-search, and #shell-results under it) the box sits in that bar,
// always shown, its list in #shell-results, and no button of its own; its input taking focus says
// "shell-search-focus" on document; a result's popup opens through mapShell.show(lngLat, layerId, properties,
// featureId) where there is one (the map is already moved to it), else through openAt.
window.streamSearch = (function () {
  "use strict";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  // per kind: the label, its sign and colour (as the layer panel draws them), the overlay that shows it, the style
  // layer whose popup it opens and the tile layer it is in (map_tiles.js); a gauge is in MAP3D itself
  const K = {
    s: ["Stream", "━", "#1864ab", "streams", "streams", "streams"],
    l: ["Lake", "■", "#1c7ed6", "lakes", "lakes", "lakes"],
    f: ["Waterfall", "◆", "#0b3d91", "falls", "falls", "falls"],
    w: ["Swimming hole", "◆", "#0c8599", "falls", "falls", "falls"],
    a: ["Access", "A", "#0c8599", "poi-ac", "poi-access", "parking"],
    h: ["Trailhead", "T", "#2b8a3e", "poi-th", "poi-trailhead", "parking"],
    g: ["Gauge", "▲", "#1c7ed6", "gauges", "gauges", null],
    d: ["Drainage", "▭", "#3d4651"],
    c: ["Place", "⌂", "#495057"],
    z: ["ZIP code", "#", "#495057"],
    x: ["Point", "⌖", "#495057"],
  };
  const ISO = {s: 1, l: 1};               // the kinds a pick isolates (map3d.html iso)
  const BONUS = {s: 6, l: 5, f: 5, w: 5, g: 4, a: 3, h: 3, d: 4, c: 4, z: 4, x: 9};
  // the same word written short and long, either side ("Mt LeConte", "Pigeon R Nr Hepco", "Mill Cr")
  const CANON = {mt: "mount", mtn: "mountain", ft: "fort", st: "saint", ste: "sainte", cr: "creek", ck: "creek",
                 crk: "creek", br: "branch", fk: "fork", frk: "fork", r: "river", riv: "river", lk: "lake",
                 pd: "pond", res: "reservoir", nr: "near", bl: "below", ab: "above", trib: "tributary",
                 n: "north", s: "south", e: "east", w: "west", hwy: "highway", rd: "road"};
  const norm = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/['’.]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  const words = s => norm(s).split(" ").filter(Boolean);
  const canon = w => CANON[w] || w;
  const MAX = 40;
  // ---- a stream's older names (mapsearch.py older_names): names.js holds them as numbers, never as words (some were
  // changed for being offensive), so one is found when it is typed whole, or whole but for its last word or a part of it
  // where that says what the water is ("creek"); the result shows today's name alone
  const KINDS = "creek river brook branch run fork stream canyon wash gulch kill hollow lick prong draw slough ditch canal";
  const key = ws => {
    let h = 0x811c9dc5;
    for (const c of ws.join(" ")) h = Math.imul(h ^ c.charCodeAt(0), 0x01000193) >>> 0;
    return h.toString(36);
  };
  function byOldName(ws) {                  // {place in the list: 1 typed whole, 0 without its last word}
    const out = {}, n = ws.length, add = (w, v) => { for (const i of OLD[key(w)] || []) out[i] = v; };
    if (n > 1 && KINDS.split(" ").some(k => k.startsWith(ws[n - 1]))) add(ws.slice(0, -1), 1);
    if (n) add(ws, n > 1 ? 1 : 0);
    return out;
  }

  let o = null, E = null, W = null, OLD = {}, older = {}, loading = null, st = {q: "", sel: -1}, box = null, btn = null, inp = null, list = null;
  let shell = null, opened = false;   // shell: the page shell's bar (#shell-search) when there is one
  let marker = null, hits = [], cur = -1, gen = 0;

  // ---- the names (names.js), loaded once ----
  function load() {
    // (and the names the states' agencies give their river sections and creeks, after the map's own: map_facts.js)
    const more = window.streamFacts ? streamFacts.entries().catch(() => []) : [];
    if (!loading) loading = Promise.all([StreamsLoad.script("names.js"), more]).then(([, facts]) => {
      use(window.STREAMS_NAMES || {}, facts);
    }).catch(err => { loading = null; throw err; });
    return loading;
  }
  function use(names, more) {
    E = (names.e || []).concat(more || []);
    OLD = names.o || {};                    // (a copy saved for offline before this has none)
    W = E.map(e => { const n = words(e[1]); return {n, c: n.map(canon), d: words(e[2]).map(canon), full: n.join(" ")}; });
  }

  // ---- matching ----
  // a query word matches a name's word that starts with it (as typed, or both written long), or the same word written
  // short; the last word may be half typed
  const wordHit = (q, qc, n, c) => n.startsWith(q) || c.startsWith(q) || c === qc;
  function matchAll(qs, ns, cs) {
    const used = new Set();
    let inOrder = true, last = -1;
    for (const q of qs) {
      const qc = canon(q);
      let k = -1;
      for (let i = 0; i < ns.length; i++) if (!used.has(i) && wordHit(q, qc, ns[i], cs[i])) { k = i; break; }
      if (k < 0) return null;
      used.add(k);
      if (k < last) inOrder = false;
      last = k;
    }
    return {inOrder, all: used.size === ns.length};
  }
  function dist2(e, c) { const dx = (e[3] - c.lng) * Math.cos(c.lat * Math.PI / 180), dy = e[4] - c.lat; return dx * dx + dy * dy; }
  function search(text) {
    const qs = words(text);
    if (!qs.length || !E) return [];
    const qfull = qs.join(" "), c = o.map.getCenter(), b = o.map.getBounds();
    const r2 = Math.max(1e-6, ((b.getEast() - b.getWest()) * Math.cos(c.lat * Math.PI / 180)) ** 2 + (b.getNorth() - b.getSouth()) ** 2) / 4;
    const out = [], was = byOldName(qs.map(canon));
    older = {};
    for (let i = 0; i < E.length; i++) {
      const w = W[i];
      let s;
      if (w.full === qfull) s = 100;
      else if (w.full.startsWith(qfull)) s = 80;
      else {
        const m = matchAll(qs, w.n, w.c);
        if (m) s = m.inOrder ? (m.all ? 70 : 60) : 50;
        else if (i in was) { s = was[i] ? 40 : 15; older[i] = 1; }
        else {
          // some words name it and the rest its drainage or kind ("long branch snowbird", "fontana lake"); or a
          // number in its detail alone (a gauge's site number)
          const m2 = matchAll(qs, w.n.concat(w.d), w.c.concat(w.d));
          if (!m2) continue;
          if (qs.some(q => w.n.some((n, j) => wordHit(q, canon(q), n, w.c[j])))) s = 30;
          else if (/^\d{4,}$/.test(qfull)) s = 20;
          else continue;
        }
      }
      if (/^Unnamed creek in /.test(E[i][1])) s -= 15;            // (a creek of that name comes first)
      const d = dist2(E[i], c);
      s += BONUS[E[i][0]] + (d <= r2 ? 3 : d <= 16 * r2 ? 1.5 : 0);
      out.push([s, i]);
    }
    out.sort((a, b) => b[0] - a[0] || a[1] - b[1]);
    return out.slice(0, MAX).map(x => x[1]);
  }
  // "35.61, -83.52" (or with a space): that point
  function coords(text) {
    const m = /^\s*(-?\d{1,2}(?:\.\d+)?)\s*[,\s]\s*(-?\d{1,3}(?:\.\d+)?)\s*$/.exec(text);
    if (!m) return null;
    const lat = +m[1], lon = +m[2];
    return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? ["x", `${lat}, ${lon}`, "Latitude, longitude", lon, lat, 14, -1, 0] : null;
  }

  // ---- the list ----
  function render() {
    const t = inp.value;
    if (!t.trim()) { list.innerHTML = ""; list.hidden = true; return; }
    if (shell && !opened) return;
    list.hidden = false;
    if (!E) { list.innerHTML = `<div class="ssm">Loading names…</div>`; return; }
    const pt = coords(t);
    hits = (pt ? [-1] : []).concat(search(t));
    cur = hits.length ? 0 : -1;
    list.innerHTML = hits.length ? hits.map((i, j) => {
      const e = i < 0 ? pt : E[i], k = K[e[0]];
      return `<div class="ssr${j === cur ? " on" : ""}" role="option" data-j="${j}"><i style="color:${k[2]}">${k[1]}</i>` +
        `<div><b>${esc(e[1])}</b><span>${older[i] ? "found by another name · " : ""}${esc(e[2])}</span></div><em>${k[0]}</em></div>`;
    }).join("") : `<div class="ssm">Nothing on this map by that name.</div>`;
    list.scrollTop = 0;
  }
  function fit() {          // the list stays above a phone's keyboard
    const vv = window.visualViewport, h = vv ? vv.height : window.innerHeight;
    list.style.maxHeight = Math.max(120, Math.min(440, h - (shell ? list.getBoundingClientRect().top - 8 : box.getBoundingClientRect().top + 56) - 8)) + "px";
  }
  function openBox() {
    opened = true;
    box.hidden = false;
    btn.classList.add("on");
    if (document.activeElement !== inp) inp.focus();
    fit();
    load().then(render, () => { list.hidden = false; list.innerHTML = `<div class="ssm">The names didn't load. Check the connection and try again.</div>`; });
    render();
  }
  function closeBox() {
    opened = false;
    if (shell) list.hidden = true; else box.hidden = true;
    inp.blur();
    btn.classList.toggle("on", !!st.q);
  }
  const changed = () => document.dispatchEvent(new Event("streamsearch"));

  // ---- a chosen result ----
  function removeMarker() { if (marker) { marker.remove(); marker = null; } }
  function showMarker(e) {
    removeMarker();
    const el = document.createElement("div");
    el.className = "mt-pin";
    el.innerHTML = `<i></i><div class="mt-pin-tip"><span></span><button type="button" title="Remove this marker" ` +
      `aria-label="Remove this marker">×</button></div>`;
    el.querySelector("span").textContent = e[1] + (e[0] === "c" || e[0] === "z" ? " · " + e[2].replace(/^ZIP code · /, "") : "");
    el.querySelector("button").addEventListener("click", ev => { ev.stopPropagation(); removeMarker(); st.sel = -1; changed(); });
    marker = new maplibregl.Marker({element: el, anchor: "center"}).setLngLat([e[3], e[4]]).addTo(o.map);
  }
  // once the map has come to rest with its tiles in, f(); give up after a few seconds
  function settled(f) {
    const g = gen, map = o.map, t0 = Date.now();
    const go = () => { if (g === gen) f(); };
    const wait = () => {
      if (g !== gen) return;
      if (map.loaded() && !map.isMoving() || Date.now() - t0 > 6000) go();
      else map.once("idle", wait);
    };
    setTimeout(wait, 0);
  }
  // the feature's properties as a tap would give them: from its tile (map_tiles.js), or MAP3D for a gauge
  function featureProps(e, k) {
    if (e[0] === "g") { const f = ((o.D.gauges || {}).features || [])[e[6]]; return f ? f.properties : null; }
    const fs = o.map.querySourceFeatures("vt", {sourceLayer: k[5], filter: ["==", ["id"], e[6]]});
    return fs.length ? StreamsTiles.props(Object.assign({}, fs[0].properties), k[5]) : null;
  }
  // (moved: the map went to the result; a pick from the link keeps the view it opens with, and if that view doesn't
  // draw the feature, from the 2D map's view on the tilted 3D one, say, it goes to the result then)
  // ---- a stream or lake isolated (map3d.html iso; the user 2026-12-02: "when i search for a stream or lake i want it
  // to get isolated like this, not just zoom to its general area", the drainage focus) ----
  // a stream's reaches: its name (and its side channels') with their points within its extent, so another creek of the
  // same name elsewhere stays out (xi, yi: a reach's point x 1e5, tiles.py); a lake: its feature id
  let isolated = false;
  function isoSpec(e) {
    if (e[0] === "l") return {lake: e[6], d: null};
    if (e[8]) return {d: null, m: ["in", ["id"], ["literal", e[8]]]};      // a river section: its own reaches
    const [w, s, ea, n] = e[5], P = 0.002, va = e[1].replace(/^Unnamed creek in /, "");      // (mapsearch.py IN)
    return {d: null, m: ["all", va !== e[1] ? ["all", ["==", ["get", "va"], va], ["!", ["to-boolean", ["get", "n"]]]] : ["in", ["get", "n"], ["literal", [e[1], e[1] + " (side channel)"]]],
      [">=", ["get", "xi"], Math.floor((w - P) * 1e5)], ["<=", ["get", "xi"], Math.ceil((ea + P) * 1e5)],
      [">=", ["get", "yi"], Math.floor((s - P) * 1e5)], ["<=", ["get", "yi"], Math.ceil((n + P) * 1e5)]]};
  }
  function isolate(s) {
    if (!o.isolate || (!s && !isolated)) return;
    isolated = !!s;
    o.isolate(s);
  }
  // the drainage it lies in, tinted with it: a stream's own (its record's d); a lake's, the one most of the reaches
  // with their points in it lie in (a lake's record names none)
  function isoDrainage(e, p) {
    if (e[0] !== "l") return p.d || null;
    const [w, s, ea, n] = Array.isArray(e[5]) ? e[5] : [e[3], e[4], e[3], e[4]], c = {};
    o.map.querySourceFeatures("vt", {sourceLayer: "streams"}).forEach(f => {
      const q = f.properties, x = q.xi / 1e5, y = q.yi / 1e5;
      if (q.d && x >= w && x <= ea && y >= s && y <= n) c[q.d] = (c[q.d] || 0) + (q.lk ? 3 : 1);
    });
    const best = Object.entries(c).sort((a, b) => b[1] - a[1])[0];
    return best ? best[0] : null;
  }
  // (o.wait: map3d.html openWhen; its words where the result doesn't come)
  function popup(e, moved) {
    const k = K[e[0]], g = gen;
    o.wait(new maplibregl.LngLat(e[3], e[4]), (here, ms) => {
      if (g !== gen) return () => {};            // a newer pick (or the search cleared) since: not this one's card
      const p = here || ms > 3000 ? featureProps(e, k) : null;
      return p ? () => show(e, k, p) : null;
    }, {what: e[1], none: "It isn't drawn on this map here.", late: moved ? null : () => { if (g === gen) { o.map.easeTo(Object.assign({duration: 600}, camera(e))); popup(e, true); } }});
  }
  function show(e, k, p) {
    if (ISO[e[0]] && isolated) isolate(Object.assign(isoSpec(e), {d: isoDrainage(e, p)}));
    const ll = new maplibregl.LngLat(e[3], e[4]);
    if (window.mapShell && typeof mapShell.show === "function") mapShell.show(ll, k[4], p, e[6]);
    else o.open(ll, o.map.project(ll), k[4], p, e[6]);
  }
  // the camera for a result: its whole extent, or its point at its zoom; never under the zoom its feature first shows
  function camera(e) {
    const map = o.map, el = map.getContainer(), small = el.clientWidth <= 640, H = el.clientHeight;
    // room for the popup that opens: the result in the upper part of the screen, clear of the legend when it is open
    // (on a phone it spans the screen's width: above it; on a computer it sits at the left: beside it)
    // (in the map's own box: beside the shell's sidebar on a computer the map does not start at the window's left)
    const lg = document.getElementById("legend"), r0 = el.getBoundingClientRect(), r1 = lg && !lg.classList.contains("min") ? lg.getBoundingClientRect() : null;
    const open = r1 && r1.width && r1.right > r0.left + 1 ? {right: r1.right - r0.left, top: r1.top - r0.top} : null;
    // (on a phone the shell's bar lies across the map's top: below it)
    const bar = shell && small ? shell.getBoundingClientRect() : null;
    const top = bar && bar.height ? Math.max(0, Math.round(bar.bottom - r0.top)) + 20 : 0;
    const pad = {top: Math.max(top, small ? 70 : 60), right: small ? 30 : 60,
                 left: !small && open ? Math.round(open.right) + 30 : small ? 30 : 60,
                 bottom: Math.round(Math.min(0.6 * H, Math.max(0.4 * H, small && open ? H - open.top + 20 : 0)))};
    // the shell on a phone: a feature's sheet covers about the lower 56 %; with no popup, its home sheet (--sheet px)
    if (shell && small) {
      const sheet = parseFloat(getComputedStyle(document.body).getPropertyValue("--sheet")) || 0;
      pad.bottom = Math.round(Math.min(H - pad.top - 120, K[e[0]][3] ? 0.56 * H + 10 : Math.max(60, sheet + 20)));
    }
    let cam;
    if (Array.isArray(e[5])) {
      const [w, s, ea, n] = e[5];
      cam = map.cameraForBounds([[w, s], [ea, n]], {padding: pad, maxZoom: 15, bearing: map.getBearing()}) || {};
      cam.zoom = Math.min(15, cam.zoom || 13);
    } else cam = {center: [e[3], e[4]], zoom: e[5]};
    // on a tilted map (3D) the upper screen is farther off and drawn from coarser tiles: by the ground's distance there
    // over the centre's (MapLibre's camera 1.5 screen heights from the centre), log2 more zoom; up to the padding's top
    const tilt = map.getPitch() * Math.PI / 180;
    const far = dy => tilt > 0.05 ? Math.max(0, Math.log2(Math.cos(tilt) / Math.max(0.05, Math.cos(tilt + Math.atan(dy / (1.5 * H)))))) : 0;
    const dyPoint = Math.max(0, (pad.bottom - pad.top) / 2);           // the offset below lifts a point this far
    if (e[7] && cam.zoom - far(H / 2 - pad.top) < e[7] + 0.05)
      cam = {center: [e[3], e[4]], zoom: e[7] + 0.05 + (far(dyPoint) ? far(dyPoint) + 0.25 : 0), lifted: true};
    // a point (or a stream shown from its best reach) where the padding leaves room
    if (!Array.isArray(e[5]) || cam.lifted) cam.offset = [(pad.left - pad.right) / 2, (pad.top - pad.bottom) / 2];
    delete cam.lifted;
    return cam;
  }
  function choose(j, move = true) {
    const e = hits[j] < 0 ? coords(inp.value) : E[hits[j]];
    if (!e) return;
    gen++;
    st.q = inp.value.trim();
    st.sel = hits[j] < 0 ? -1 : hits[j];
    closeBox();
    removeMarker();
    // the popups open now close first, as a tap elsewhere on the map would close them
    document.querySelectorAll(".maplibregl-popup:not(.tip) .maplibregl-popup-close-button").forEach(b => b.click());
    const k = K[e[0]];
    if (k[3]) o.layerOn(k[3]);
    // a stream or lake isolated at once (its drainage once its record is read: popup); anything else ends it
    if (ISO[e[0]] && (e[0] === "l" || Array.isArray(e[5]))) { isolated = false; isolate(isoSpec(e)); } else isolate(null);
    if (move) {
      const cam = camera(e);
      o.map.easeTo(Object.assign({duration: 900}, cam));
    }
    if (k[3]) popup(e, move); else settled(() => showMarker(e));
    changed();
  }

  // ---- the link (#view&...&q=..&sel=..) ----
  function parse(hash) {
    const r = {q: "", sel: -1};
    String(hash || "").replace(/^#/, "").split("&").slice(1).forEach(p => {
      const i = p.indexOf("="), k = p.slice(0, i), v = p.slice(i + 1);
      let w = v;
      try { w = decodeURIComponent(v.replace(/\+/g, " ")); } catch (_) {}
      if (k === "q") r.q = w.slice(0, 200);
      else if (k === "sel" && /^\d+$/.test(v)) r.sel = +v;
    });
    return r;
  }
  function part() {
    if (!st.q) return "";
    return "&q=" + encodeURIComponent(st.q).replace(/%20/g, "+") + (st.sel >= 0 ? "&sel=" + st.sel : "");
  }

  // ---- the box ----
  const ICON = `<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5" ` +
    `fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M12.6 12.6 17.5 17.5" stroke="currentColor" ` +
    `stroke-width="2.4" stroke-linecap="round"/></svg>`;
  function init(opts) {
    o = opts;
    const map = o.map;
    shell = document.getElementById("shell-search");
    if (shell) btn = document.createElement("button");     // no button of its own: the bar is the search
    else {
      const ctl = document.createElement("div");
      ctl.className = "maplibregl-ctrl maplibregl-ctrl-group";
      ctl.innerHTML = `<button type="button" class="ss-btn" title="Search this map" aria-label="Search this map">${ICON}</button>`;
      btn = ctl.firstChild;
      map.addControl({onAdd: () => ctl, onRemove: () => ctl.remove()}, "top-left");
    }
    box = document.createElement("div");
    box.className = shell ? "ss ss-shell" : "ss";
    box.hidden = !shell;
    box.innerHTML = `<div class="ssb">${ICON}<input type="search" placeholder="Streams, lakes, falls, towns, ZIP" ` +
      `aria-label="Search this map" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" ` +
      `enterkeyhint="search"><button type="button" class="ssx" title="Clear" aria-label="Clear the search">×</button>` +
      `<button type="button" class="ssc" title="Close" aria-label="Close the search">Close</button></div>` +
      `<div class="ssl" role="listbox" hidden></div>`;
    inp = box.querySelector("input"); list = box.querySelector(".ssl");
    if (shell) {
      shell.textContent = "";
      shell.appendChild(box);
      inp.placeholder = "Streams, lakes, towns, ZIP";   // what fits beside ☰ on a phone
      const res = document.getElementById("shell-results");
      if (res) { res.appendChild(list); list.classList.add("ssl-shell"); }
      inp.addEventListener("focus", () => {
        document.dispatchEvent(new CustomEvent("shell-search-focus"));
        if (!opened) openBox();
      });
    } else map.getContainer().appendChild(box);
    btn.addEventListener("click", () => box.hidden ? openBox() : closeBox());
    inp.addEventListener("input", () => { if (!opened) openBox(); if (!inp.value.trim() && st.q) { st.q = ""; st.sel = -1; removeMarker(); changed(); } render(); });
    inp.addEventListener("keydown", ev => {
      if (ev.key === "Escape") { closeBox(); return; }
      if (!hits.length || list.hidden) { if (ev.key === "Enter") ev.preventDefault(); return; }
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        cur = (cur + (ev.key === "ArrowDown" ? 1 : hits.length - 1)) % hits.length;
        list.querySelectorAll(".ssr").forEach((r, j) => r.classList.toggle("on", j === cur));
        const r = list.querySelector(".ssr.on");
        if (r) r.scrollIntoView({block: "nearest"});
      } else if (ev.key === "Enter") { ev.preventDefault(); if (cur >= 0) choose(cur); }
    });
    list.addEventListener("click", ev => { const r = ev.target.closest(".ssr"); if (r) choose(+r.dataset.j); });
    box.querySelector(".ssx").addEventListener("click", () => {
      gen++; inp.value = ""; st.q = ""; st.sel = -1; removeMarker(); isolate(null); render(); inp.focus(); changed();
    });
    box.querySelector(".ssc").addEventListener("click", closeBox);
    // a touch on the map, or a popup opened there, puts the search away
    map.getCanvas().addEventListener("pointerdown", () => { if (opened) closeBox(); });
    // a tap on the map outside the result's drainage ends the isolation (a drag doesn't: "click" is a tap); inside it,
    // its creeks open as any tap's do (map3d.html inside)
    map.on("click", e => { if (!o.inside || !o.inside(e.point)) isolate(null); });
    if (window.visualViewport) window.visualViewport.addEventListener("resize", () => { if (opened) fit(); });
    // a map wider than a phone: "/" opens the search, as on many sites
    document.addEventListener("keydown", ev => {
      if (ev.key === "/" && !opened && !/^(input|textarea|select)$/i.test((ev.target || {}).tagName || "")) {
        ev.preventDefault(); openBox();
      }
    });
    return {start};
  }
  // what the link carried: the text in the box (folded), and the result chosen shown again where the view already is
  function start() {
    const c = parse(location.hash);
    if (!c.q) return;
    st.q = c.q;
    inp.value = c.q;
    btn.classList.add("on");
    load().then(() => {
    const pt = coords(c.q);
      hits = (pt ? [-1] : []).concat(search(c.q));
      const j = c.sel >= 0 ? hits.indexOf(c.sel) : pt ? 0 : -1;
      if (j >= 0) choose(j, false);
      else { st.sel = -1; changed(); }
    }, () => {});
  }

  if (typeof document !== "undefined" && !document.getElementById("ss-style")) {
    const s = document.createElement("style");
    s.id = "ss-style";
    s.textContent = `
.maplibregl-ctrl-group button.ss-btn{display:flex;align-items:center;justify-content:center;color:#343a40}
.maplibregl-ctrl-group button.ss-btn.on{color:#1c7ed6}
.ss{position:absolute;z-index:6;top:10px;left:50px;width:340px;max-width:calc(100% - 60px);font:13px/1.35 system-ui,-apple-system,sans-serif}
.ss[hidden]{display:none}
.ss.ss-shell{position:static;width:auto;max-width:none;flex:1;min-width:0}
.ss-shell .ssc,.ss-shell input:placeholder-shown+.ssx{display:none}   /* the bar: no Close; × only once there is text */
#shell-search .ssb{background:transparent;box-shadow:none}
.ssl.ssl-shell{margin-top:0}
.ssb{display:flex;align-items:center;gap:6px;background:#fff;border-radius:10px;box-shadow:0 2px 10px rgba(0,0,0,.25);height:42px;padding:0 4px 0 10px;color:#7a828c}
.ssb svg{flex:none}
.ssb input{flex:1;min-width:0;border:0;outline:0;background:transparent;font:16px system-ui,-apple-system,sans-serif;color:#212529;-webkit-appearance:none;appearance:none;padding:0}
.ssb input::-webkit-search-cancel-button{display:none}
.ssx,.ssc{flex:none;border:0;background:none;cursor:pointer;color:#7a828c;height:38px}
.ssx{width:34px;font-size:22px;line-height:1}
.ssc{font:13px system-ui,-apple-system,sans-serif;color:#1864ab;padding:0 8px;border-left:1px solid #e9ecef}
.ssl{margin-top:6px;background:#fff;border-radius:10px;box-shadow:0 2px 10px rgba(0,0,0,.25);overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain}
.ssl[hidden]{display:none}
.ssr{display:flex;align-items:center;gap:10px;min-height:46px;box-sizing:border-box;padding:6px 12px;cursor:pointer;border-top:1px solid #f1f3f5}
.ssr:first-child{border-top:0}
.ssr.on{background:#e7f0fb}
@media (hover:hover){.ssr:hover{background:#f1f3f5}.ssr.on:hover{background:#e7f0fb}}
.ssr i{flex:none;width:16px;text-align:center;font-style:normal;font-weight:700}
.ssr div{min-width:0;flex:1}
.ssr b{display:block;font-weight:600;font-size:14px;color:#212529;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ssr span{display:block;color:#7a828c;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ssr em{flex:none;color:#868e96;font-size:11px;font-style:normal}
.ssm{padding:12px;color:#7a828c}
@media (max-width:640px){.ss{right:10px;width:auto;max-width:none}.ssr em{display:none}}`;
    document.head.appendChild(s);
  }
  return {init, part, parse, spec: isoSpec,        // spec: a names.js stream as map3d.html isolates it (map_list.js)
          find: (names, map, text) => { use(names); o = {map}; return search(text).map(i => [E[i], !!older[i]]); }};   // find: the tests' way in
})();
