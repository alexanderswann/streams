// Saved places on the area maps (the user, 2026-12-28: "I also want people to be able to sign in and save locations
// etc"; the agreed order: on the phone first, with no account). pages.py puts this file in both map pages, so it works
// with no connection wherever the page does. It draws:
//   - "Save" on every card (map_shell.js says "shell-card" as it builds one): a creek, fall, lake, access point, trail,
//     land or anything else tapped; a gauge has its own, in map_gauges.js. Saved, the card shows the visitor's note and
//     a way to the list;
//   - a card for any spot of the map: press and hold (a right click with a mouse);
//   - one list of everything saved, gauges too, opened by the round ★ button and the menu: open, rename, a note, delete
//     (with Undo), Directions; a gauge's row has its latest reading and the visitor's ideal range, as My Waters had;
//   - a ★ on the map at each saved place (a switch in the list turns them off);
//   - "Save a copy" and "Bring back a copy": everything in one file, for a new phone or another browser.
// What is kept, and where: this browser's localStorage, nowhere else; nothing is sent. One list for every map (one site,
// one storage). The places are under KEY; the gauges stay under map_gauges.js's own key, as they were saved, so that a
// page of an older publish (a map saved for offline use) still finds them. A place: {i: id, k: kind (KINDS), n: the
// visitor's name for it, g: its name on the map, t: note, w: where it is, in words, y, x: lat, lon (5 decimals, about
// 3 ft), r: [lat, lon] of a creek's reach (tiles.py's point of it), l: the map layer it is in, a: area key, at: the
// area's name, d: when saved, u: when last changed (ms)}.
// A browser that keeps nothing (private browsing, cookies blocked) or is full: the change is held while the page is
// open, and the list says so in words; what was kept before is never touched.
//   savedPlaces.mount({map, lbl})   once the map and the layout are ready (map3d.html); lbl: {area, title}
//   savedPlaces.open({edit | at: key, tab}) / toggle() / close() / shown() / count()
//   savedPlaces.addPart(part), addTab(tab)   what other files keep in the list, its copy and its sync (map_triplog.js):
//     a part as PARTS has them; a tab {k, t: its name, n(): how many, html(), act(name, row, button), submit(form, row),
//     input(field), foot(): its own foot in place of the copy's}
// "saved-places" on document says that what is kept has changed. Its styles are its own.
(function () {
  "use strict";
  if (window.savedPlaces) return;
  const KEY = "streams.saved.v1", KEY_P = "streams.saved.prefs.v1";      // the places; {pins: 0 where off, copy: ms}
  const FILE = "stream-maps-saved", MAX = 5000, FT = 3.28084;
  const KINDS = {creek: "Creek", fall: "Waterfall", swim: "Swimming hole", drop: "Drop", lake: "Lake", access: "Access or parking",
                 trail: "Trail or road", spot: "Spot", gauge: "Gauge"};
  const ICON = {
    creek: '<path d="M3 8c3-3 6 3 9 0s6 3 9 0M3 15c3-3 6 3 9 0s6 3 9 0"/>',
    fall: '<path d="M12 3c3 5 6 8 6 11a6 6 0 01-12 0c0-3 3-6 6-11z"/>',
    lake: '<ellipse cx="12" cy="13" rx="9" ry="5.5"/><path d="M8 13h5"/>',
    access: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M10 17V8h3a2.5 2.5 0 010 5h-3"/>',
    trail: '<path d="M6 21c0-6 12-6 12-12 0-3-3-5-6-5"/><circle cx="9" cy="4" r="1.5"/>',
    spot: '<path d="M12 21c5-6 7-9 7-12a7 7 0 10-14 0c0 3 2 6 7 12z"/><circle cx="12" cy="9" r="2.3"/>',
  };
  ICON.swim = ICON.drop = ICON.fall;
  const STAR = '<path d="M12 3.5l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 16.8l-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/>';
  const svg = (d, cls) => `<svg class="shi${cls ? " " + cls : ""}" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const day = ms => new Date(ms).toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"});
  const narrow = () => window.innerWidth <= 640;
  const touch = () => matchMedia("(pointer: coarse)").matches;
  const changed = () => document.dispatchEvent(new CustomEvent("saved-places"));

  // ---- what this browser keeps ----
  // read(key), write(key, value): write is false where the browser won't keep it (trouble says why: "blocked", "full");
  // the value is then held here, and shown, until the page closes
  const held = new Map();
  let trouble = "";
  function read(k) {
    if (held.has(k)) return held.get(k);
    try { return JSON.parse(localStorage.getItem(k) || "null"); } catch (e) { return null; }
  }
  // why it won't: something is kept here, so there is no more room; or nothing is, and nothing can be
  function why() { try { return localStorage.length ? "full" : "blocked"; } catch (e) { return "blocked"; } }
  function write(k, v) {
    const put = () => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } };
    // a full storage: the readings of gauges the visitor doesn't follow go first (map_gauges.js), they are fetched again
    if (put() || (window.gaugeSaved && gaugeSaved.room() && put())) { held.delete(k); if (!held.size) trouble = ""; return true; }
    held.set(k, v);
    trouble = why();
    return false;
  }
  function gone(k) { held.delete(k); if (!held.size) trouble = ""; try { localStorage.removeItem(k); } catch (e) { /* blocked */ } }
  const prefs = () => { const p = read(KEY_P); return p && typeof p === "object" ? p : {}; };
  // asked for once something is saved: a browser that grants it doesn't clear the site's storage to make room
  function persist() { if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {}); }

  // ---- a record from anywhere (this storage, a copy brought back, another device), checked field by field ----
  const text = (v, n) => typeof v === "string" ? v.replace(/[\u0000-\u0008\u000b-\u001f]/g, "").trim().slice(0, n) : "";
  const line = (v, n) => text(v, 4 * n).replace(/\s+/g, " ").slice(0, n);
  const num = (v, lo, hi) => typeof v === "number" && isFinite(v) && v >= lo && v <= hi ? v : null;
  const when = v => num(v, 1, 1e14) || 0;
  const areaKey = v => /^[a-z0-9_]{1,40}$/.test(v) ? v : "";
  const at5 = v => Math.round(v * 1e5) / 1e5;
  const spotOf = o => { const y = num(o.y, -90, 90), x = num(o.x, -180, 180); return y === null || x === null ? null : {y: at5(y), x: at5(x)}; };
  const prune = o => { Object.keys(o).forEach(k => { if (o[k] === "" || o[k] === undefined) delete o[k]; }); return o; };
  function cleanPlace(o) {
    if (!o || typeof o !== "object") return null;
    const at = spotOf(o), i = typeof o.i === "string" && /^[\w-]{4,40}$/.test(o.i) ? o.i : "", k = KINDS[o.k] && o.k !== "gauge" ? o.k : "spot";
    if (!at || !i) return null;
    const r = Array.isArray(o.r) && num(o.r[0], -90, 90) !== null && num(o.r[1], -180, 180) !== null ? [at5(o.r[0]), at5(o.r[1])] : undefined;
    const d = when(o.d) || Date.now();
    return prune({i, k, n: line(o.n, 80) || line(o.g, 80) || KINDS[k], g: line(o.g, 80), t: text(o.t, 2000), w: line(o.w, 100), ...at, r,
                  l: /^[\w-]{1,40}$/.test(o.l) ? o.l : "", a: areaKey(o.a), at: line(o.at, 60), d, u: when(o.u) || d});
  }
  function cleanGauge(o) {
    if (!o || typeof o !== "object" || typeof o.s !== "string" || !/^[\w .:-]{1,60}$/.test(o.s)) return null;
    const lim = v => num(v, 0, 1e7), L = o.L && typeof o.L === "object" && ["cwms", "nws"].includes(o.L.k) ? {} : undefined;
    if (L) ["k", "o", "q", "tq", "th", "tw", "l"].forEach(k => { const v = line(o.L[k], 200); if (v) L[k] = v; });
    const at = spotOf(o) || {}, g = line(o.g, 80), add = when(o.add) || Date.now();
    return prune({s: o.s, n: line(o.n, 80) || g || o.s, g, a: areaKey(o.a), at: line(o.at, 60), ...at, q0: lim(o.q0), q1: lim(o.q1),
                  h0: lim(o.h0), h1: lim(o.h1), t: text(o.t, 2000), add, u: when(o.u), L});
  }

  // ---- the parts kept: the places here, the gauges in map_gauges.js, and those other files add (map_triplog.js) ----
  // a part: {k: its name in the copy, one: "place", all(), set(list) -> kept or not, id(x), clean(x) -> x or null,
  // twin(a, b): the same thing saved twice}
  const G = () => window.gaugeSaved;
  const PARTS = [
    {k: "places", one: "place", all: () => { const L = read(KEY); return Array.isArray(L) ? L.filter(p => p && p.i) : []; },
     set: L => write(KEY, L), id: p => p.i, clean: cleanPlace,
     twin: (a, b) => a.k === b.k && a.a === b.a && a.n === b.n && far(a, b) < 25},
    {k: "gauges", one: "gauge", all: () => G() ? G().all() : [], id: f => f.s, clean: cleanGauge,
     set: L => { const ok = !G() || G().set(L); if (!ok) trouble = why(); return ok; }},
  ];
  const [P, F] = PARTS;
  const stamp = x => x.u || x.add || x.d || 0;
  function put(part, x) {
    const L = part.all(), i = L.findIndex(q => part.id(q) === part.id(x));
    if (i < 0) L.push(x); else L[i] = x;
    const ok = part.set(L);
    changed();
    return ok;
  }
  function drop(part, id) { const ok = part.set(part.all().filter(q => part.id(q) !== id)); changed(); return ok; }
  const newId = () => Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 8);
  // feet between two points
  function far(a, b) {
    const k = Math.PI / 180, dy = (a.y - b.y) * k, dx = (a.x - b.x) * k * Math.cos((a.y + b.y) / 2 * k);
    return Math.hypot(dx, dy) * 6371008.8 * FT;
  }
  // the list's entries, newest first: {key: "p:<id>" or "g:<site>", part, x}
  const entries = () => P.all().map(x => ({key: "p:" + x.i, part: P, x, d: x.d || 0}))
    .concat(F.all().map(x => ({key: "g:" + x.s, part: F, x, d: x.add || 0}))).sort((a, b) => b.d - a.d);
  const entry = key => entries().find(e => e.key === key);

  // ---- a copy in a file ----
  const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  function copyText() {
    const o = {kind: FILE, version: 1, made: new Date().toISOString()};
    PARTS.forEach(p => { o[p.k] = p.all(); });
    return JSON.stringify(o, null, 1);
  }
  async function saveCopy() {
    const name = `${FILE}-${today()}.json`, blob = new File([copyText()], name, {type: "application/json"});
    let done = false;
    // the phone's share sheet ("Save to Files"): a Home Screen app on an iPhone has no download list
    if (touch() && navigator.canShare && navigator.canShare({files: [blob]})) {
      try { await navigator.share({files: [blob]}); done = true; }
      catch (e) { if (e && e.name === "AbortError") return; }              // closed the sheet: no copy was made
    }
    if (!done) {
      const a = document.createElement("a"), u = URL.createObjectURL(blob);
      a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(u), 60e3);
    }
    write(KEY_P, Object.assign(prefs(), {copy: Date.now()}));
    draw();
  }
  // a copy brought back: added to what is here. Nothing here is removed, and of two versions of a thing the one changed
  // last stays
  function merge(part, list) {
    const L = part.all(), n = {add: 0, newer: 0, same: 0, bad: 0};
    (Array.isArray(list) ? list.slice(0, MAX) : []).forEach(raw => {
      const x = part.clean(raw);
      if (!x) { n.bad++; return; }
      let i = L.findIndex(q => part.id(q) === part.id(x));
      if (i < 0 && part.twin) i = L.findIndex(q => part.twin(q, x));
      if (i < 0) { L.push(x); n.add++; }
      else if (stamp(x) > stamp(L[i])) { L[i] = Object.assign(x, part === P ? {i: L[i].i} : {}); n.newer++; }
      else n.same++;
    });
    return {list: L, n};
  }
  function bringBack(str) {
    let o = null;
    try { o = JSON.parse(str); } catch (e) { /* not JSON */ }
    if (!o || o.kind !== FILE) return "That file isn't a copy from these maps. Nothing was changed.";
    let kept = true, same = 0, bad = 0;
    const said = [];
    PARTS.forEach(part => {
      const {list, n} = merge(part, o[part.k]);
      same += n.same; bad += n.bad;
      if (n.add || n.newer) kept = part.set(list) && kept;
      if (n.add) said.push(`${n.add} ${part.one}${n.add > 1 ? "s" : ""} added`);
      if (n.newer) said.push(`${n.newer} ${part.one}${n.newer > 1 ? "s" : ""} updated`);
    });
    changed();
    return (said.length ? said.join(", ") + "." : "Nothing new in that copy.") + (same ? ` ${same} already here.` : "") +
      (bad ? ` ${bad} couldn't be read.` : "") + (kept ? "" : " This browser didn't keep them: see the note above.");
  }

  // ---- the map ----
  let M = null, lbl = {}, shownCard = null;
  const LL = (x, y) => new maplibregl.LngLat(x, y);
  // the nearest named creek drawn within px of a point of the screen
  function creekNear(lngLat, px = 90) {
    if (!M || !M.getLayer("streams")) return "";
    const p = M.project(lngLat);
    let best = "", d = Infinity;
    M.queryRenderedFeatures([[p.x - px, p.y - px], [p.x + px, p.y + px]], {layers: ["streams"]}).forEach(f => {
      if (!f.properties.n) return;
      const cs = f.geometry.type === "LineString" ? [f.geometry.coordinates] : f.geometry.type === "MultiLineString" ? f.geometry.coordinates : [];
      cs.flat().forEach(c => { const q = M.project(c), e = Math.hypot(q.x - p.x, q.y - p.y); if (e < d) { d = e; best = f.properties.n; } });
    });
    return d <= 1.5 * px ? best : "";
  }
  const kindOf = (id, p) => id === "streams" ? "creek" : id === "falls" || id === "unmapped" ? (/^(swim|likely|possible)$/.test(p.ic || "") ? "swim" : "fall")
    : /^drop\d+$/.test(id) ? "drop" : id === "lakes" ? "lake" : /^poi-/.test(id) ? "access" : /^(trail|road|pct)/.test(id) ? "trail" : "spot";
  // the place a card stands for, not saved yet: {k, n, g, w, y, x, r, l, a, at}
  function placeOf(el, info) {
    const p = info.p || {}, id = info.id, k = kindOf(id, p), ll = info.lngLat;
    const c = el.querySelector(".maplibregl-popup-content"), b = c && (c.querySelector(".sh-name") || c.querySelector(".pp > b, .pp > strong, .gpop > b") || c.querySelector("b, strong"));
    const head = line(b ? b.textContent : "", 80), g = /^(land|parcels)/.test(id) ? "" : line(p.n, 80) || line(p.name, 80);     // (a parcel's own fields name its owner: never kept)
    let n = head || g || KINDS[k], w = "";
    if (k === "creek") { w = p.k && p.k !== p.d ? `${p.k}, ${p.d}` : p.d || ""; if (!g) n = (window.streamSpecs ? streamSpecs.title(p) : "Unnamed creek") + (p.k || p.d ? ` (${p.k || p.d})` : ""); }
    else if (p.cr) w = "on " + p.cr;
    else if (k === "spot" || (k === "lake" && !g)) { const cr = p.near !== undefined ? p.near : creekNear(ll); w = cr ? "by " + cr : ""; }
    return prune({k, n: line(n, 80), g, w: line(w, 100), y: at5(ll.lat), x: at5(ll.lng), r: k === "creek" && p.y != null && p.x != null ? [at5(+p.y), at5(+p.x)] : undefined,
                  l: id === "spot" ? "" : id, a: lbl.area || "", at: lbl.title || ""});
  }
  // "Creek · Maury River", "Waterfall on Nicholas Creek"
  const kindLine = x => KINDS[x.k] + (x.w ? (/^(on|by) /.test(x.w) ? " " : " · ") + x.w : "");
  // the saved place a card is about: a creek's reach by its own point (or its name close by, on a map built again), else
  // the same kind and name within a distance that fits it
  const NEAR = {creek: 400, lake: 10000, access: 500, trail: 500, fall: 200, swim: 200, drop: 130, spot: 60};
  const savedAs = q => P.all().find(s => q.i ? s.i === q.i : (s.a || "") === (q.a || "") && s.k === q.k && ((s.r && q.r && far({y: s.r[0], x: s.r[1]}, {y: q.r[0], x: q.r[1]}) < 130) ||
    ((s.g || "") === (q.g || "") && far(s, q) < NEAR[q.k])));

  // ---- Save on a card ----
  function onCard(e) {
    const {el, info} = e.detail || {};
    shownCard = null;
    if (!el || !info || !info.lngLat || info.id === "gauges") return;
    const c = el.querySelector(".maplibregl-popup-content"), acts = c && c.querySelector(".sh-acts");
    if (!c) return;
    const b = document.createElement("button"), strip = document.createElement("div");
    b.type = "button"; strip.className = "sv-strip";
    if (acts) { b.className = "sh-act sv-save"; acts.prepend(b); acts.after(strip); }
    else {                                       // a short card with no buttons of its own (a lake, an access point, land)
      const row = document.createElement("div");
      row.className = "sv-row"; b.className = "sv-pill sv-save"; row.appendChild(b);
      const tell = c.querySelector(".sh-tell");
      if (tell) tell.before(row, strip); else c.append(row, strip);
    }
    shownCard = {el, b, strip, pill: !acts, q: placeOf(el, info)};
    b.addEventListener("click", () => {
      const s = savedAs(shownCard.q);
      if (s) { open({edit: "p:" + s.i}); return; }
      const now = Date.now(), x = cleanPlace(Object.assign({i: newId(), d: now, u: now}, shownCard.q));
      persist();
      toast(put(P, x) ? "Saved on this " + device() : TROUBLE[trouble].short);
    });
    strip.addEventListener("click", ev => { const a = ev.target.closest("[data-k]"); if (a) open({edit: a.dataset.k}); });
    paintCard();
  }
  function paintCard() {
    if (!shownCard || !shownCard.el.isConnected) return;
    const {el, b, strip, pill, q} = shownCard, s = savedAs(q), was = strip.offsetHeight;
    b.classList.toggle("on", !!s);
    b.innerHTML = pill ? (s ? "★ Saved ›" : "☆ Save") : svg(STAR) + (s ? "Saved" : "Save");
    b.title = s ? "Open it in your saved places" : "Save this place on this " + device();
    b.setAttribute("aria-pressed", s ? "true" : "false");
    strip.innerHTML = !s ? "" : (s.n !== q.n ? `<b>${esc(s.n)}</b>` : "") + (s.t ? `<div class="sv-note">${esc(s.t)}</div>` : "") +
      `<button type="button" data-k="p:${esc(s.i)}">${s.t ? "Change the note or name" : "Add a note or your own name"} ›</button>`;
    // a phone's sheet as tall as a short card was (map_shell.js dragSheet) grows by what came in
    const h = parseFloat(el.style.getPropertyValue("--pop-h")), more = strip.offsetHeight - was;
    if (h && more > 0 && h < window.innerHeight * 0.56) el.style.setProperty("--pop-h", Math.round(Math.min(h + more + 6, window.innerHeight * 0.56)) + "px");
  }

  // ---- a card for any spot: press and hold, a right click, or a saved place whose own card can't be had ----
  function spotCard(ll, s) {
    const near = creekNear(ll), pt = `${ll.lat.toFixed(5)}, ${ll.lng.toFixed(5)}`, name = s ? s.n : near ? `Spot by ${near}` : "Spot on the map";
    const html = `<div class="pp sh-card sv-spot"><b class="sh-name">${esc(name)}</b><div class="dw">${s && kindLine(s) !== s.n ? esc(kindLine(s)) + "<br>" : ""}` +
      `${pt}</div><a class="sh-go" href="#" data-ll="${ll.lat.toFixed(5)},${ll.lng.toFixed(5)}">Directions to this spot</a>` +
      `<div class="sh-acts"><button type="button" class="sh-act sv-share">${svg('<path d="M12 3v12M7.5 7.5L12 3l4.5 4.5"/><path d="M5 12v7h14v-7"/>')}Share</button></div></div>`;
    const pop = new maplibregl.Popup({className: "sh-pop", maxWidth: "none", focusAfterOpen: false}).setLngLat(ll).setHTML(html).addTo(M);
    const x = pop.getElement().querySelector(".maplibregl-popup-close-button");
    if (x) x.parentNode.prepend(x);
    const mk = new maplibregl.Marker({color: "#e0a800"}).setLngLat(ll).addTo(M);
    pop.on("close", () => mk.remove());
    const p = s ? {n: s.g, k: s.k} : {near};
    mapShell.popup(pop, {id: "spot", p, lngLat: ll, point: M.project(ll)});
    if (s && shownCard) { shownCard.q = Object.assign({}, s); paintCard(); }
    pop.getElement().querySelector(".sv-share").addEventListener("click", () => {
      const url = `${location.origin}${location.pathname}#${ll.lat.toFixed(5)},${ll.lng.toFixed(5)},${Math.max(14, Math.round(M.getZoom()) + 1)},pin,${encodeURIComponent(name)}`;
      if (navigator.share && touch()) navigator.share({title: name, url}).catch(() => {});
      else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => toast("Link copied"), () => toast(url));
      else toast(url);
    });
    return pop;
  }
  const HOLD = 550, SLIP = 10;        // ms a finger rests, and the px it may slip
  function pressAndHold() {
    const cc = M.getCanvasContainer();
    let t = 0, x0 = 0, y0 = 0, down = 0, opened = null, up = 0;      // opened: the card this finger opened; lifted at up
    const off = () => { clearTimeout(t); t = 0; };
    const at = (x, y) => {
      if (window.mapTools && mapTools.measuring()) return;
      const r = M.getContainer().getBoundingClientRect();
      return spotCard(M.unproject([x - r.left, y - r.top]));
    };
    cc.addEventListener("touchstart", e => {
      off(); opened = null; down = e.timeStamp;
      if (e.touches.length !== 1 || (e.target.closest && e.target.closest(".maplibregl-marker, .maplibregl-popup"))) return;
      x0 = e.touches[0].clientX; y0 = e.touches[0].clientY;
      t = setTimeout(() => { t = setTimeout(() => { t = 0; up = Infinity; opened = at(x0, y0) || null; }, 30); }, HOLD);
    }, {passive: true});
    cc.addEventListener("touchmove", e => { const q = e.touches[0]; if (t && (e.touches.length > 1 || Math.hypot(q.clientX - x0, q.clientY - y0) > SLIP)) off(); }, {passive: true});
    ["touchend", "touchcancel"].forEach(k => cc.addEventListener(k, e => {
      off();
      if (!opened) return;
      up = performance.now();
      // a quick tap the busy page heard of too late (the browser's own times say so) is a tap: its click goes through
      if (e.timeStamp - down < HOLD - 50) { opened.remove(); opened = null; }
    }, {passive: true}));
    // the click (and an Android phone's own long press) that comes with that finger would close the card or open another
    const same = () => opened && performance.now() - up < 700;
    M.getContainer().addEventListener("click", e => { if (same() && cc.contains(e.target)) { e.stopPropagation(); e.preventDefault(); } }, true);
    M.on("contextmenu", e => { if (!same() && !t) at(e.originalEvent.clientX, e.originalEvent.clientY); });
  }

  // ---- going to a saved place ----
  const OVER = {falls: "falls", unmapped: "falls", "poi-access": "poi-ac", "poi-boat": "poi-bt", "poi-boat-far": "poi-bt", "poi-trailhead": "poi-th", "poi-parking": "poi-pk"};
  const settled = fn => { let done = false; const go = () => { if (!done) { done = true; fn(); } }; M.once("idle", go); setTimeout(go, 3000); };
  let going = 0, wait = null;          // wait: map3d.html openWhen, one way of waiting for every card
  function show(s, stay) {
    if (narrow()) close();
    if (s.a && lbl.area && s.a !== lbl.area) {
      location.href = `../${encodeURIComponent(s.a)}/${window.MAP_FLAT ? "stream_map.html" : "stream_map_3d.html"}#${s.y.toFixed(5)},${s.x.toFixed(5)},15&saved=${encodeURIComponent(s.i)}`;
      return;
    }
    const me = ++going, ll = LL(s.x, s.y), cb = s.l && document.querySelector(`#layers input[data-o="${OVER[s.l] || s.l}"]`);
    const was = cb && !cb.checked;
    if (was) cb.click();                         // its layer is off: on, as a tap on it would need
    if (!stay) M.easeTo({center: ll, zoom: Math.max(M.getZoom(), 14), offset: [0, narrow() ? -Math.round(window.innerHeight * 0.22) : 0], duration: 700});
    if (!s.l || !wait) { if (stay) spotCard(ll, s); else settled(() => { if (me === going) spotCard(ll, s); }); return; }      // a spot of the visitor's own
    wait(ll, (here, ms) => {
      if (me !== going) return () => {};
      const f = (here || ms > 3000) && M.getLayer(s.l) ? drawnAt(s, ll) : null;
      return f ? () => mapShell.show(ll, s.l, f.properties, f.id) : null;
    }, {what: s.g || s.n || "", late: () => { if (me === going) spotCard(ll, s); }});      // a thing this map no longer draws there, or that doesn't load
  }
  // the thing itself among what is drawn round its point: a creek's reach by its own point, else the same name, nearest
  function drawnAt(s, ll) {
    const p = M.project(ll), R = 40, fs = M.queryRenderedFeatures([[p.x - R, p.y - R], [p.x + R, p.y + R]], {layers: [s.l]});
    const q = f => f.properties, name = f => line(String(q(f).n || q(f).name || ""), 80);
    if (s.r) {
      const near = fs.filter(f => q(f).y != null).map(f => [far({y: s.r[0], x: s.r[1]}, {y: +q(f).y, x: +q(f).x}), f]).sort((a, b) => a[0] - b[0])[0];
      if (near && near[0] < 130) return near[1];
    }
    return fs.find(f => name(f) === (s.g || "")) || null;
  }

  // ---- the ★ on the map ----
  const pins = new Map();
  function drawPins() {
    if (!M) return;
    const want = new Map();
    if (prefs().pins !== 0) entries().filter(e => e.x.y != null && (e.x.a || "") === (lbl.area || "")).slice(0, 400).forEach(e => want.set(e.key, e));
    pins.forEach((m, k) => { const e = want.get(k); if (!e || e.x.y !== m.y || e.x.x !== m.x) { m.mk.remove(); pins.delete(k); } });
    want.forEach((e, k) => {
      let m = pins.get(k);
      if (!m) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "sv-pin"; b.innerHTML = `<i>${svg(STAR)}</i>`;
        b.addEventListener("click", ev => { ev.stopPropagation(); if (window.mapTools && mapTools.measuring()) return; const n = entry(k); if (n) goTo(n, true); });
        m = {mk: new maplibregl.Marker({element: b}).setLngLat([e.x.x, e.x.y]).addTo(M), y: e.x.y, x: e.x.x, b};
        pins.set(k, m);
      }
      m.b.title = e.x.n; m.b.setAttribute("aria-label", `${e.x.n} (saved)`);
    });
  }
  function goTo(e, stay) { if (e.part === F) G().show(e.x); else show(e.x, stay); }

  // ---- the list ----
  const device = () => /iPad|Tablet/i.test(navigator.userAgent) ? "tablet" : /iPhone|iPod|Android|Mobile/i.test(navigator.userAgent) ? "phone" : "computer";
  // Safari (and every browser on an iPhone) clears a site's storage after seven days of use without a visit to it; an app
  // on the Home Screen is let off, and keeps a storage of its own (webkit.org/tracking-prevention, read 2026-12-28)
  const clears = () => (/iPhone|iPad|iPod/.test(navigator.userAgent) || (/Safari\//.test(navigator.userAgent) && !/Chrom|Android|Edg/.test(navigator.userAgent))) &&
    !(navigator.standalone || matchMedia("(display-mode: standalone)").matches);
  const TROUBLE = {
    blocked: {short: "Not kept: this browser is blocking it", long: "This browser isn't letting the maps keep anything (private browsing, or cookies are blocked). What you save now is gone when you close this page. Save a copy first."},
    full: {short: "Not kept: the storage is full", long: "The storage for this site is full, so your last change isn't kept: it is gone when you close this page. Delete places you don't need, or save a copy now."},
  };
  let box = null, tab = "places", editing = null, undo = null, said = "", files = null;
  const TABS = [{k: "places", t: "Places", n: () => entries().length, html: placesHtml, act: placesAct, submit: placesSubmit}];
  function row(e) {
    const x = e.x, on = editing === e.key, g = e.part === F ? G().row(x) : null, here = (x.a || "") === (lbl.area || "") || (g && G().here(x.s));
    const sub = [g ? KINDS.gauge : x.n === kindLine(x) ? KINDS[x.k] : kindLine(x), here ? "" : x.at || x.a, "saved " + day(e.d || Date.now())].filter(Boolean);
    return `<div class="sv-i${on ? " ed" : ""}" data-k="${esc(e.key)}"><div class="sv-t"><button type="button" class="sv-o" data-act="go">` +
      (g ? `<i class="sv-dot" style="background:${g.col}"></i>` : svg(ICON[x.k] || ICON.spot)) + `<span><b>${esc(x.n)}</b><small>${esc(sub.join(" · "))}</small></span></button>` +
      `<button type="button" class="sv-b" data-act="edit" aria-expanded="${on}">${on ? "Close" : "Edit"}</button></div>` +
      (g ? `<div class="sv-g"><div class="sv-gv">${g.html}</div><div class="sv-gj" style="color:${g.col === "#adb5bd" ? "#6b7280" : g.col}">${esc(g.words)}</div></div>` : "") +
      (x.t ? `<div class="sv-note">${esc(x.t)}</div>` : "") + (on ? editor(e) : "") + `</div>`;
  }
  const lim = (k, v, ph) => `<input name="${k}" inputmode="decimal" autocomplete="off" placeholder="${ph}" aria-label="${ph}" value="${v == null ? "" : esc(v)}">`;
  function editor(e) {
    const x = e.x, g = e.part === F;
    return `<form class="sv-ed" novalidate><label>Name<input name="n" autocomplete="off" maxlength="80" value="${esc(x.n)}"></label>` +
      `<label>Note<textarea name="t" rows="2" maxlength="2000" placeholder="Where you parked, what you saw">${esc(x.t)}</textarea></label>` +
      (g ? `<div class="sv-lim"><span>Ideal flow</span>${lim("q0", x.q0, "least")}<span>to</span>${lim("q1", x.q1, "most")}<span>cfs</span></div>` +
           `<div class="sv-lim"><span>Ideal level</span>${lim("h0", x.h0, "least")}<span>to</span>${lim("h1", x.h1, "most")}<span>ft</span></div>` +
           `<small>Leave a box empty for no limit.</small>` : "") +
      `<div class="sv-msg"></div><div class="sv-bs"><button type="submit" class="pri">Save</button>` +
      (x.y != null ? `<a class="sh-go" href="#" data-ll="${x.y},${x.x}">Directions</a>` : "") +
      `<button type="button" class="del" data-act="del">Delete</button></div></form>`;
  }
  function placesHtml() {
    const E = entries();
    const hold = touch() ? "press and hold the map there" : "right-click the map there";
    return (E.length ? `<label class="sv-sw"><input type="checkbox" data-act="pins"${prefs().pins !== 0 ? " checked" : ""}>Show them on the map with a ★</label>` : "") +
      (E.length ? E.map(row).join("") : `<div class="sv-none"><b>Nothing saved yet.</b> Tap a creek, waterfall, lake, access point or gauge, then <b>Save</b>. ` +
        `For any other spot, ${hold}.</div>`) + (E.length ? `<div class="sv-none">To save any other spot, ${hold}.</div>` : "");
  }
  function placesAct(act, el, target) {
    const key = el && el.dataset.k, e = key && entry(key);
    if (act === "pins") { write(KEY_P, Object.assign(prefs(), {pins: target.checked ? 1 : 0})); drawPins(); }
    else if (act === "go" && e) { close(); goTo(e); }
    else if (act === "edit") { editing = editing === key ? null : key; draw(); toEditor(); }
    else if (act === "del" && e) { editing = null; remove(e.part, e.x, e.x.n); }
  }
  // taken out, with a way back until something else is done
  function remove(part, x, name) {
    undo = {part, x, name};
    drop(part, part.id(x));
    draw();
  }
  function placesSubmit(fm, el) {
    const e = entry(el.dataset.k), v = k => String(fm.elements[k].value || "").trim(), x = e && Object.assign({}, e.x);
    if (!e) return;
    if (e.part === F) {
      const n = k => { const t = v(k).replace(/,/g, ""); if (!t) return null; const q = Number(t); return isFinite(q) && q >= 0 ? q : NaN; };
      let [q0, q1, h0, h1] = ["q0", "q1", "h0", "h1"].map(n);
      if ([q0, q1, h0, h1].some(Number.isNaN)) { fm.querySelector(".sv-msg").textContent = "Numbers only, 0 or more (or leave the box empty)."; return; }
      if (q0 != null && q1 != null && q0 > q1) [q0, q1] = [q1, q0];
      if (h0 != null && h1 != null && h0 > h1) [h0, h1] = [h1, h0];
      Object.assign(x, {q0, q1, h0, h1});
    }
    Object.assign(x, {n: line(v("n"), 80) || x.g || (e.part === F ? x.s : KINDS[x.k]), t: text(v("t"), 2000), u: Date.now()});
    editing = null;
    if (!put(e.part, prune(x))) toast(TROUBLE[trouble].short);
    draw();
  }
  function draw() {
    if (!box || box.hidden) return;
    const T = TABS.find(t => t.k === tab) || TABS[0], list = box.querySelector(".sv-l"), top = list.scrollTop, copy = prefs().copy;
    box.querySelector(".sv-tabs").innerHTML = TABS.length < 2 ? "" : TABS.map(t => `<button type="button" role="tab" data-tab="${t.k}" aria-selected="${t === T}">${t.t}${t.n() ? ` (${t.n()})` : ""}</button>`).join("");
    box.querySelector(".sv-say").innerHTML = (trouble ? `<div class="warn">${esc(TROUBLE[trouble].long)}</div>` : "") + (said ? `<div>${esc(said)}</div>` : "") +
      (undo ? `<div class="sv-undo">Deleted ${esc(undo.name)}<button type="button" data-act="undo">Undo</button></div>` : "");
    list.innerHTML = T.html();
    list.scrollTop = top;
    box.querySelector(".sv-f").innerHTML = T.foot ? T.foot() : `<div class="sv-bs"><button type="button" data-act="copy">Save a copy</button><button type="button" data-act="back">Bring back a copy</button></div>` +
      `<div>${FOOT.map(f => f.where()).filter(Boolean)[0] || `Kept only in this browser, on this ${device()}. Nobody else can see it.` + (clears() ? " Safari can clear it if you don't open the maps for a week: save a copy, or add the maps to your Home Screen and bring the copy back there." : "")}` +
      ` ${copy ? "Last copy: " + day(copy) + "." : "No copy saved yet."}</div>` + FOOT.map(f => f.html()).join("");
  }
  const FOOT = [];             // what other files add at the list's foot: {where(): where it is kept, in place of the words above, or "", html()}
  // the readings alone (what the visitor is typing stays)
  function readings() {
    if (!box || box.hidden || tab !== "places" || !G()) return;
    box.querySelectorAll(".sv-i").forEach(el => {
      const e = el.dataset.k.startsWith("g:") && entry(el.dataset.k);
      if (!e) return;
      const g = G().row(e.x), j = el.querySelector(".sv-gj");
      el.querySelector(".sv-dot").style.background = g.col;
      el.querySelector(".sv-gv").innerHTML = g.html;
      j.textContent = g.words; j.style.color = g.col === "#adb5bd" ? "#6b7280" : g.col;
    });
  }
  function toEditor() {
    const f = box.querySelector(".sv-ed");
    if (!f) return;
    f.closest(".sv-i").scrollIntoView({block: "nearest"});
    if (!touch()) f.elements[0].focus();           // (on a phone the keyboard would cover the list at once)
  }
  function build() {
    style();
    box = document.createElement("section");
    box.id = "sv"; box.hidden = true;
    box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Saved places");
    box.innerHTML = `<div class="sv-h"><b tabindex="-1">Saved places</b><button type="button" data-act="close" aria-label="Close">×</button></div><div class="sv-tabs" role="tablist"></div>` +
      `<div class="sv-say" role="status"></div><div class="sv-l"></div><div class="sv-f"></div>`;
    document.body.appendChild(box);
    box.addEventListener("click", ev => {
      const t = ev.target.closest("[data-tab]"), a = ev.target.closest("[data-act]"), T = TABS.find(q => q.k === tab);
      if (t) { tab = t.dataset.tab; editing = undo = null; said = ""; draw(); box.querySelector(".sv-l").scrollTop = 0; return; }
      if (!a) return;
      const act = a.dataset.act;
      if (act === "undo" && undo) { const u = undo; undo = null; put(u.part, u.x); draw(); return; }
      if (act !== "pins") { undo = null; said = ""; }
      if (act === "close") close();
      else if (act === "copy") saveCopy();
      else if (act === "back") pickFile();
      else T.act(act, a.closest("[data-k]"), a);
    });
    box.addEventListener("input", ev => { const T = TABS.find(q => q.k === tab); if (T.input) T.input(ev.target); });
    box.addEventListener("submit", ev => { ev.preventDefault(); undo = null; TABS.find(q => q.k === tab).submit(ev.target, ev.target.closest("[data-k]")); });
    // Escape closes the list, and not what is under it (map_shell.js's own Escape)
    document.addEventListener("keydown", ev => { if (ev.key === "Escape" && shown()) { ev.preventDefault(); close(); } }, true);
  }
  function pickFile() {
    if (!files) {
      files = document.createElement("input");
      files.type = "file"; files.accept = ".json,application/json"; files.hidden = true;
      document.body.appendChild(files);
      files.addEventListener("change", async () => {
        const f = files.files[0];
        if (!f) return;
        try { said = f.size > 2e7 ? "That file is too big to be a copy from these maps. Nothing was changed." : bringBack(await f.text()); }
        catch (e) { said = "That file couldn't be read. Nothing was changed."; }
        files.value = "";
        draw(); drawPins();
      });
    }
    files.click();
  }
  // o: {edit: a key whose editor opens, at: a key to show, tab}
  function open(o = {}) {
    if (!box) build();
    tab = o.tab || "places"; editing = o.edit || null; undo = null; said = "";
    box.hidden = false;
    document.body.classList.add("sv-on");
    draw();
    box.querySelector(".sv-l").scrollTop = 0;
    if (editing) toEditor();
    else box.querySelector(".sv-h b").focus({preventScroll: true});
    const it = o.at && [...box.querySelectorAll(".sv-i")].find(el => el.dataset.k === o.at);
    if (it) { it.scrollIntoView({block: "nearest"}); it.classList.add("hl"); setTimeout(() => it.classList.remove("hl"), 1600); }
    if (G()) G().refresh().catch(() => {});
  }
  function close() { if (box) { box.hidden = true; editing = undo = null; said = ""; document.body.classList.remove("sv-on"); } }
  const shown = () => !!box && !box.hidden;
  let toastT = 0;
  function toast(t) {
    let e = document.getElementById("sv-toast");
    if (!e) { e = document.createElement("div"); e.id = "sv-toast"; e.setAttribute("role", "status"); document.body.appendChild(e); }
    e.textContent = t; e.hidden = false;
    clearTimeout(toastT); toastT = setTimeout(() => { e.hidden = true; }, 2600);
  }

  function mount(o) {
    if (M) return;
    M = o.map; lbl = o.lbl || {}; wait = o.wait || null;
    style();
    pressAndHold();
    drawPins();
    const small = () => M.getContainer().classList.toggle("sv-far", M.getZoom() < 10);
    M.on("zoomend", small); small();
    // the link another map's list came here with
    if (want) { const s = P.all().find(p => p.i === want); want = null; if (s) settled(() => show(s, true)); }
  }
  // (read before the page writes its own address: map3d.html saveState)
  let want = (/[#&]saved=([\w-]+)/.exec(location.hash) || [])[1] || null;
  document.addEventListener("shell-card", onCard);
  document.addEventListener("saved-places", () => { paintCard(); drawPins(); });
  // Directions to a saved place or a spot: the chooser is the trailhead's (map_shell.js dirPick), its heading this
  document.addEventListener("click", e => {
    const a = e.target.closest && e.target.closest("#sv a.sh-go[data-ll], .sv-spot a.sh-go[data-ll]"), h = a && document.querySelector("#sh-dir .dhd");
    if (h) h.textContent = "Directions to this place";
  }, true);
  if (G()) G().watch(sites => { if (sites) readings(); else { changed(); if (!editing) draw(); } });
  // changed in another tab
  addEventListener("storage", e => { if (String(e.key || "").endsWith(KEY) || String(e.key || "").endsWith(KEY_P)) { changed(); if (!editing) draw(); } });

  function style() {
    if (document.getElementById("sv-css")) return;
    const st = document.createElement("style");
    st.id = "sv-css";
    st.textContent = `
#sv{position:fixed;z-index:13;left:0;right:0;bottom:0;height:86vh;height:86dvh;display:flex;flex-direction:column;background:#fff;color:#1d2329;border-radius:16px 16px 0 0;
  box-shadow:0 -3px 16px rgba(0,0,0,.25);font:14px/1.4 system-ui,-apple-system,sans-serif}
#sv[hidden]{display:none}
@media (min-width:641px){#sv{right:auto;top:0;width:380px;height:auto;border-radius:0;box-shadow:2px 0 12px rgba(0,0,0,.14)}}
#sv button,#sv .sh-go{font:600 14px system-ui,sans-serif;min-height:44px;border:1px solid #c9ced6;border-radius:10px;background:#fff;color:#1864ab;padding:0 14px;cursor:pointer;
  text-decoration:none;display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
.sv-h{display:flex;align-items:center;justify-content:space-between;padding:8px 8px 4px 16px;flex:none}.sv-h b{font-size:19px;outline:0}
#sv .sv-h button{width:44px;padding:0;border:0;border-radius:22px;background:#f1f3f5;color:#495057;font-size:24px;font-weight:400}
.sv-tabs{display:flex;gap:2px;margin:2px 16px 6px;background:#f1f3f5;border-radius:10px;padding:2px;flex:none}.sv-tabs:empty{display:none}
#sv .sv-tabs button{flex:1;border:0;background:none;color:#495057;min-height:40px;border-radius:8px}#sv .sv-tabs button[aria-selected=true]{background:#fff;color:#111;box-shadow:0 1px 3px rgba(0,0,0,.15)}
.sv-say{flex:none;padding:0 16px}.sv-say>div{margin:2px 0 6px;padding:8px 10px;border-radius:8px;background:#f1f3f5}.sv-say .warn{background:#fff0f3;color:#a61e4d}
.sv-say .sv-undo{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:0 0 0 10px;overflow-wrap:anywhere}#sv .sv-undo button{border:0;background:none}
.sv-l{flex:1;min-height:0;overflow-y:auto;padding:0 16px;-webkit-overflow-scrolling:touch;overscroll-behavior:contain}
.sv-sw{display:flex;align-items:center;gap:8px;min-height:44px;color:#343a40}.sv-sw input{width:20px;height:20px;margin:0}
.sv-i{border-bottom:1px solid #edf0f2;padding:4px 0;transition:background .4s}.sv-i.hl{background:#fff9db}
.sv-t{display:flex;align-items:center;gap:8px}
#sv .sv-o{flex:1;min-width:0;border:0;border-radius:0;padding:6px 0;justify-content:flex-start;gap:12px;text-align:left;color:#1d2329;font-weight:400}
.sv-o .shi{width:22px;height:22px;flex:none;color:#1864ab;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.sv-dot{flex:none;width:14px;height:14px;margin:0 4px;border-radius:50%;box-shadow:0 0 0 1px rgba(0,0,0,.25) inset}
.sv-o span{min-width:0}.sv-o b{display:block;font-size:15px;overflow-wrap:anywhere}.sv-o small{display:block;color:#5c6670;font-size:13px;font-weight:400}
#sv .sv-b{flex:none;padding:0 12px;border-color:transparent;background:#f1f3f5}
.sv-g,.sv-i>.sv-note{margin:0 0 6px 34px}.sv-g{font-size:13px}.sv-g .gdm{font-size:12px;color:#5c6670}
.sv-note{white-space:pre-wrap;overflow-wrap:anywhere;color:#343a40}
.sv-ed{margin:4px 0 10px;padding:10px;background:#f4f6f8;border-radius:10px}.sv-ed label{display:block;margin-bottom:8px;font-weight:600;font-size:13px}
.sv-ed small{color:#5c6670;font-weight:400}
.sv-ed input:not([type=checkbox]),.sv-ed textarea,.sv-ed select{display:block;width:100%;box-sizing:border-box;margin-top:3px;min-height:44px;font:400 16px/1.35 system-ui,-apple-system,sans-serif;border:1px solid #adb5bd;
  border-radius:8px;padding:8px 10px;background:#fff;color:#1d1d1f}
.sv-lim{display:flex;align-items:center;gap:8px;margin-bottom:6px;font-size:13px}.sv-lim span:first-child{width:70px;font-weight:600}.sv-ed .sv-lim input{width:80px;margin:0;flex:0 1 84px;min-width:0}
.sv-msg{color:#c92a2a;font-size:13px}.sv-bs{display:flex;gap:8px;margin-top:8px}.sv-bs>*{flex:1}
#sv .sv-bs .pri{background:#1864ab;border-color:#1864ab;color:#fff}#sv .sv-bs .del{color:#c92a2a}
.sv-none{padding:14px 0;color:#495057}
.sv-f{flex:none;padding:6px 16px calc(10px + env(safe-area-inset-bottom));border-top:1px solid #e9ecef;color:#5c6670;font-size:12.5px;line-height:1.4}.sv-f .sv-bs{margin:4px 0 6px}
/* on the cards */
.sh-card .sv-save.on .shi{background:#fff3bf;color:#b08500}.sh-card .sv-save.on .shi path{fill:currentColor}
.sh-card .sh-acts:has(.sv-save) .sh-act{min-width:56px}
.sv-row{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.sv-pill{font:600 14px system-ui,sans-serif;min-height:40px;border:1px solid #c9ced6;border-radius:20px;background:#fff;color:#1d1d1f;padding:0 16px;cursor:pointer;-webkit-tap-highlight-color:transparent}
.sv-pill.on{border-color:#e0a800;background:#fff9db}
.sv-strip{margin:6px 0 10px;border-radius:10px;background:#fff9db;padding:6px 12px 0}.sv-strip:empty{display:none}.sv-strip b{display:block;margin-top:2px}
.sv-strip button{border:0;background:none;padding:0;min-height:40px;color:#1864ab;font:600 14px system-ui,sans-serif;cursor:pointer}
.sv-spot .sh-acts{justify-content:flex-start;gap:12px}
/* on the map */
.sv-pin{width:36px;height:36px;padding:0;border:0;background:none;cursor:pointer;-webkit-tap-highlight-color:transparent}
.sv-pin i{display:flex;align-items:center;justify-content:center;width:24px;height:24px;margin:6px;border-radius:50%;background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.45)}
.sv-pin .shi{width:17px;height:17px;fill:#f0b400;stroke:#7a5b00;stroke-width:1.2;stroke-linejoin:round}
.sv-far .sv-pin{width:24px;height:24px}.sv-far .sv-pin i{width:14px;height:14px;margin:5px}.sv-far .sv-pin .shi{width:11px;height:11px}
.maplibregl-canvas-container{-webkit-touch-callout:none;-webkit-user-select:none;user-select:none}
#sv-toast{position:fixed;z-index:20;left:50%;transform:translateX(-50%);top:calc(env(safe-area-inset-top) + 72px);max-width:calc(100% - 40px);box-sizing:border-box;background:#1d2329;color:#fff;border-radius:18px;padding:8px 14px;font:14px system-ui,sans-serif}
#sv-toast[hidden]{display:none}`;
    document.head.appendChild(st);
  }

  window.savedPlaces = {
    mount, open, close, shown, show, toggle: () => shown() ? close() : open(), count: () => PARTS.reduce((n, p) => n + (p === F ? 0 : p.all().length), 0),
    addPart(p) { PARTS.push(p); }, addTab(t) { TABS.push(t); }, addFoot(f) { FOOT.push(f); },
    parts: () => PARTS, stamp, put, remove, saved: savedAs, redraw: draw, placeOf, creekNear, toast, read, write, gone, line, text, num, when, newId, today, esc, svg, area: () => lbl,
    trouble: () => TROUBLE[trouble] && TROUBLE[trouble].short, copyText, bringBack,
  };
})();
