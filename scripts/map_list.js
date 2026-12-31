// The creek list with numbered pins (the user, 2026-12-28, of Andrew's: "i like these a lot"). "List creeks" in the sheet
// (map_shell.js) opens it: the named creeks in view, best first, a row each (its number, name, one line of facts, score) and
// the same numbers as pins on the map. The map opens without it, as it always did.
//   - A creek counts at its best stretch in view that the filters let through (map_filter.js: pass, the chosen score). Creeks
//     under 15 (the map's gray) and unnamed ones aren't listed, and the list says so at its foot.
//   - Sort: best match (the score, the shorter drive first where two are equal), closest (the drive) or, where the sizes of
//     the trout asked for are known on any creek listed, fish size (map_kinds.js; the user, 2026-12-29: "sort the streams by
//     size of fish and likely species"); creeks without a known size come after them. The choice above the rows is the
//     legend's own (All trout, Native, Bigger, Stocked, Best): it changes the map with the list, and which kinds a row names.
//   - A row or its pin opens the creek's card at that stretch, the creek brought out as the search does it. Closing the card
//     gives back the list where it was, and the map as it was unless you moved it since; "Back to the list" always does.
//   - The numbers never change under your finger: after the map is moved the list offers "Search this area".
//   - No survey is never said as a bad sign: "no survey yet".
// It reads names.js (its "r": creekfacts.py creeks()) and index.js, both of which the page loads anyway, the first time it
// is opened. In the link: "&list=best", "&list=close" or "&list=size" (kept between the 2D and 3D maps and over a reload, not longer).
window.creekList = (function () {
  "use strict";
  const PAGE = 25, LEAST = 15;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  let o = null, M = null, box = null, rowsEl = null, on = false, sort = "best";
  let E = null, F = null, C = null, loading = null;                 // names.js's entries, index.js's reaches, the creeks
  let live = false, blank = new Set();                              // the rows' scores are today's; the creeks left out: nothing is known of today there
  let all = [], shown = PAGE, view = null, pins = [], sel = -1;     // the ranked list; the view it was made for; the row opened
  let card = null, ours = 0, tapAt = -1e9, seq = 0;                 // the card a row opened; a move of our own; the last tap on the map

  // ---- the data ----
  function undelta(a) { let v = 0; return a.map(d => (v += d)); }
  function load() {
    // (the state's public stretches where the map has them, map_public.js: without them the land records speak alone)
    const pub = window.publicLoad ? publicLoad().catch(() => null) : 0;
    return loading || (loading = Promise.all([StreamsTiles.index(), window.STREAMS_NAMES ? 0 : StreamsLoad.script("names.js"), pub]).then(([f]) => {
      const N = window.STREAMS_NAMES || {}, r = N.r;
      if (!r) throw new Error("names.js has no creeks");
      F = f; E = N.e;
      const c = undelta(r.c), ids = undelta(r.i), x = undelta(r.x), y = undelta(r.y), many = new Map();
      E.forEach(e => { if (e[0] === "s") many.set(e[1], (many.get(e[1]) || 0) + 1); });
      let at = 0;
      C = c.map((j, k) => {
        const e = E[j], w = {e, twin: many.get(e[1]) > 1, r: []};
        for (let n = r.k[k]; n > 0; n--, at++) w.r.push({id: ids[at], x: x[at] / 1e4, y: y[at] / 1e4, la: r.l[0][r.l[1][at]], pf: r.p[0][r.p[1][at]], t: r.t ? r.t[0][r.t[1][at]] : ""});
        return w;
      });
    }).catch(e => { loading = null; throw e; }));
  }

  // ---- the ground in view: the map between the top bar and the sheet, as four corners (the 3D map's is no rectangle) ----
  function ground() {
    const b = M.getContainer().getBoundingClientRect(), [top, foot] = o.room(), t = M.getPitch() * Math.PI / 180;
    // (a steep 3D view: not past nine tenths of the way to the horizon)
    const sky = t > 0.9 ? b.height / 2 - 0.9 * 1.5 * b.height / Math.tan(t) : -1e9;
    const y0 = Math.max(top, sky), y1 = Math.max(y0 + 1, b.height - foot);
    return [[0, y0], [b.width, y0], [b.width, y1], [0, y1]].map(p => { const l = M.unproject(p); return [l.lng, l.lat]; });
  }
  const inside = (q, x, y) => { let s = 0; for (let i = 0; i < 4; i++) { const a = q[i], b = q[(i + 1) % 4], d = (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]);
    if (d && s && Math.sign(d) !== s) return false; if (d) s = Math.sign(d); } return true; };
  const where = () => { const c = M.getCenter(); return [c.lng, c.lat, M.getZoom(), M.getBearing(), M.getPitch()]; };
  const same = (a, b) => { const px = 512 * 2 ** a[2] / 360; return Math.abs(a[2] - b[2]) < 0.05 && Math.hypot(a[0] - b[0], a[1] - b[1]) * px < 24 && Math.abs(a[3] - b[3]) < 3 && Math.abs(a[4] - b[4]) < 3; };

  // ---- the ranking ----
  const drive = r => F[r.id].properties.dm ?? 1e6;
  function rank() {
    const f = window.streamFilter, q = ground(), out = [], k = f ? f.score() : "", TK = window.troutKinds;
    const best = (a, b) => b.s - a.s || a.d - b.d, by = sort === "close" ? (a, b) => a.d - b.d || b.s - a.s : sort === "size" ? (a, b) => (b.z || 0) - (a.z || 0) || best(a, b) : best;
    const before = (a, b) => a.no - b.no || by(a, b);        // (no: too high to fish today, never above a creek that can be fished)
    const T = window.troutToday && troutToday.on() ? troutToday : null;        // "Today" (map_today.js): today's score ranks and shows
    live = false; blank = new Set();
    C.forEach(c => {
      let top = null;
      c.r.forEach(r => {
        if (!inside(q, r.x, r.y)) return;
        const p = F[r.id].properties, s = f ? f.scoreOf(p) : p.fs;
        if (p.shut != null) return;            // land closed to the public (closedwaters.py): nowhere to send anyone
        if (s == null || s < LEAST || (f && !f.pass(p))) return;      // (the score itself decides: in a flood every creek is under it today)
        if (TK && r.t && !TK.fits(r.t, k)) return;                   // (Native, Bigger: one of those kinds is possible there at least)
        const td = T ? T.scored(s, r.id) : null;
        if (td === -1) { blank.add(c); return; }       // (nothing is known of today there: no place in the list)
        if (td !== null) live = true;
        const x = {c, r, s: Math.round(td === null ? s : td), d: drive(r), z: TK && r.t ? TK.inches(r.t, k) : null, no: td !== null && T.high(r.id) ? 1 : 0};
        if (!top || before(x, top) < 0) top = x;
      });
      if (top) { out.push(top); blank.delete(c); }
    });
    return out.sort((a, b) => before(a, b) || a.r.id - b.r.id);
  }

  // the creeks a filter lets some stretch of through, as a MapLibre expression true on every reach of them (null: none). map3d.html
  // draws what the filter leaves out of these as a thin blue-gray line, so that a river is not cut into pieces (of Andrew's wishes, 2026-12-30).
  // By name; where a map has several creeks of one name, by the box of each as well. names.js has no creek whose every stretch scores under 15
  function whole(pass) {
    return load().then(() => {
      const plain = new Set(), twins = new Map(), P = 0.002;
      C.forEach(c => {
        if (!c.r.some(r => F[r.id] && pass(F[r.id].properties))) return;
        const n = c.e[1], b = c.e[5];
        if (!c.twin || !Array.isArray(b)) return plain.add(n);
        const at = (k, i, op) => [op, ["get", k], (op === ">=" ? Math.floor : Math.ceil)((b[i] + (op === ">=" ? -P : P)) * 1e5)];
        twins.set(n, (twins.get(n) || []).concat([["all", at("xi", 0, ">="), at("xi", 2, "<="), at("yi", 1, ">="), at("yi", 3, "<=")]]));
      });
      if (!plain.size && !twins.size) return null;
      const arms = n => [n, n + " (side channel)"], used = new Set(), fresh = a => a.filter(n => !used.has(n) && used.add(n));      // (a label counts once in a "match")
      const p = fresh([...plain].flatMap(arms)), t = [...twins].map(([n, bs]) => [fresh(arms(n)), ["any", ...bs]]).filter(x => x[0].length);
      return ["match", ["get", "n"], ...(p.length ? [p, true] : []), ...t.flat(), false];
    });
  }

  // ---- the words ----
  const LAND = {o: "public land", h: "part public", p: "private land", r: "limited access"};
  function trout(pf) {
    const k = pf ? pf[0] : "", y = (/\d{4}/.exec((pf || "").split(",")[0]) || [""])[0];
    return {f: `trout found ${y}`, x: `none found ${y}`, d: `trout DNA ${y}`, w: "wild trout water", m: "trout water", i: `trout seen ${y}`, k: `stocked ${y}`}[k]?.trim() || "no survey yet";
  }
  // (each fact stays whole: a line too long for a phone breaks between two of them, it is never cut)
  // (the state's list says open, the land records private: both)
  const listed = r => { const t = window.publicListed && publicListed(r.id, F.length); return t === "listed as public" && (r.la || "")[0] === "p" ? "listed as public, private banks" : t; };
  const facts = x => [x.d < 1e6 ? `<span class="cl-d" aria-label="${o.mins(x.d)} drive">${o.ic("car")}${o.mins(x.d)}</span>` : "",
    `<span>${esc(trout(x.r.pf))}</span>`, `<span>${listed(x.r) || LAND[(x.r.la || "")[0]] || "access not known"}${/w$/.test(x.r.la || "") && !/closed/.test(listed(x.r)) ? ", check the walk in" : ""}</span>`].join("");
  const drainage = e => { const d = e[2].split(" · ").pop(); return /^(\d|under|fish score|(partly )?closed to)/.test(d) ? "" : d; };

  // ---- the box ----
  // the kinds of trout: the choice of the score, the sizes known here, and a row's own line
  const kinds = () => !!(window.troutKinds && C && C.some(c => c.r.some(r => r.t))), score = () => window.streamFilter ? streamFilter.score() : "";
  const size = z => `${troutKinds.inch(z)} in`, kind = () => window.troutKinds && troutKinds.nameOne ? troutKinds.nameOne(score()) : "";      // (one kind of trout chosen: its name)
  function choices() {
    const el = box.querySelector(".cl-k"), known = all.filter(x => x.z).length, pick = box.querySelector("select");
    el.hidden = !kinds();
    if (el.hidden) return;
    const row = (say, list) => list.length ? `<div role="group" aria-label="${say}">${list.map(([k, w]) => `<button type="button" data-k="${k}" aria-pressed="${k === score()}"${k === score() ? ' class="on"' : ""}>${w}</button>`).join("")}</div>` : "";
    el.innerHTML = row("Which trout", troutKinds.choices()) + row("One kind of trout", troutKinds.ones()) +
      (!all.length ? "" : !known ? "<p>Sizes aren't known here.</p>" : sort === "size" && known < all.length ? `<p>Average size, known on ${known.toLocaleString("en-US")} of ${all.length.toLocaleString("en-US")} creeks; the others follow by score.</p>` : "");
    pick.querySelector('[value="size"]').hidden = pick.querySelector('[value="size"]').disabled = !known;
    pick.value = sort;
  }
  function render(keep) {
    if (!box) return;
    box.hidden = !on;
    o.changed(on);
    if (!on) { place(); return; }                       // (its pins go with it)
    const n = all.length, top = keep ? rowsEl.scrollTop : 0, T = window.troutToday && troutToday.on() ? troutToday : null, say = T && T.note ? T.note() : "";
    rowsEl.innerHTML = (say ? `<div class="cl-now" role="status">${esc(say)}</div>` : "") + all.slice(0, shown).map((x, i) => `<button type="button" class="cl-r${x.r.id === sel ? " on" : ""}" data-i="${i}">` +
        `<span class="cl-pin">${i + 1}</span><span class="cl-t"><b>${esc(x.c.e[1])}${x.c.twin && drainage(x.c.e) ? `<i>${esc(drainage(x.c.e))}</i>` : ""}</b>` +
        `${x.r.t && kinds() ? `<small class="cl-w">${esc(troutKinds.line(x.r.t, score()))}${x.z ? ` · <b class="cl-z">${size(x.z)}</b>` : ""}</small>` : ""}${x.no ? `<small class="cl-no">Too high to fish ${T.day() ? "that day" : "today"}</small>` : ""}<small>${facts(x)}</small></span><span class="cl-s" style="background:${x.no ? T.HIGHCOL : o.col(x.s)}" aria-label="score ${x.s}">${x.s}</span></button>`).join("") +
      (n > shown ? `<button type="button" class="cl-more">Show ${Math.min(PAGE, n - shown)} more</button>` : "") +
      (C ? `<div class="cl-foot">${n ? "" : kind() ? `No named creek in view scores ${LEAST} or more for ${kind()}; on some it isn't known. Zoom out to look farther.<br>` : `No named creek in view${window.streamFilter && streamFilter.on() ? " passes the filters" : ""}. Zoom out${window.streamFilter && streamFilter.on() ? ", or take a filter off" : ""}.<br>`}` +
        `${blank.size && T ? `${blank.size.toLocaleString("en-US")} creek${blank.size > 1 ? "s" : ""} not listed, not known today. ${esc(T.DAM)}<br>` : ""}${live && !T.usual() ? `<b>Scores are for ${troutToday.day() ? "that day" : "today"}</b>, from the live gauges and weather${window.streamFilter && streamFilter.score() ? ". The stocking season isn't counted here" : ""}.<br>` : ""}Unnamed creeks and creeks scoring under ${LEAST} aren't listed. Drive times are from ${esc(o.from)}.</div>` : "");
    rowsEl.scrollTop = top;
    box.classList.toggle("cl-size", sort === "size");
    choices();
    moved();
    place();
  }
  // the count, and once the map is elsewhere the offer to search there
  function moved() {
    const n = all.length, off = !!view && !same(view, where());
    box.querySelector(".cl-n").textContent = !C ? "Finding creeks…" : `${n.toLocaleString("en-US")} creek${n === 1 ? "" : "s"}${off ? "" : live && !troutToday.usual() ? ", today" : " in view"}`;
    box.querySelector(".cl-again").hidden = !(on && off && !card);
  }
  function search() {
    if (!on || !C) return;
    view = where(); all = rank(); shown = PAGE; sel = -1;
    if (sort === "size" && !all.some(x => x.z)) { sort = "best"; all = rank(); }      // (no size known here: not offered)
    render();
  }

  // ---- the pins: the rows' numbers at their stretches. Where two would overlap the better one keeps its number and the
  // other shows as a dot until there is room ----
  function place() {
    const want = on ? all.slice(0, shown) : [];
    pins.forEach(p => p.m.remove());
    pins = want.map((x, i) => {
      const el = document.createElement("button");
      el.type = "button"; el.className = "cl-m"; el.tabIndex = -1; el.innerHTML = `<span><em>${i + 1}</em></span>`;
      el.setAttribute("aria-label", `${i + 1}: ${x.c.e[1]}`);
      el.addEventListener("click", ev => { ev.stopPropagation(); open(i); });
      el.addEventListener("mouseenter", () => light(i, true)); el.addEventListener("mouseleave", () => light(i, false));
      return {x, el, m: new maplibregl.Marker({element: el, anchor: "bottom"}).setLngLat([x.r.x, x.r.y]).addTo(M)};
    });
    crowd();
  }
  function crowd() {
    const at = [], put = p => { const q = M.project(p.m.getLngLat()), big = p.x.r.id === sel, hit = !big && at.some(a => Math.abs(a.x - q.x) < 25 && Math.abs(a.y - q.y) < 30);
      p.el.classList.toggle("dot", hit); p.el.classList.toggle("on", big); if (!hit) at.push(q); };
    pins.filter(p => p.x.r.id === sel).forEach(put);
    pins.filter(p => p.x.r.id !== sel).forEach(put);
  }
  const light = (i, v) => { const r = rowsEl.querySelector(`.cl-r[data-i="${i}"]`), p = pins[i]; if (r) r.classList.toggle("hv", v); if (p) p.el.classList.toggle("hv", v); };

  // ---- a row opened: the map goes to the stretch, its card opens as a tap's would ----
  function open(i) {
    const x = all[i];
    if (!x) return;
    const s = ++seq, was = card ? card.back : {v: where(), top: rowsEl.scrollTop, sheet: box.parentNode.scrollTop}, ll = [x.r.x, x.r.y];
    sel = x.r.id;
    rowsEl.querySelectorAll(".cl-r").forEach(r => r.classList.toggle("on", +r.dataset.i === i));
    crowd();
    card = {back: was, pop: null, x};
    const H = M.getContainer().clientHeight;
    go({center: ll, zoom: Math.max(M.getZoom(), 12), offset: [0, o.narrow() ? -Math.round(H * 0.24) : 0], duration: 650});
    // its tile's record, as soon as the tile is in
    const t0 = Date.now(), look = () => {
      if (s !== seq || !card) return;
      const f = M.getSource("vt") ? M.querySourceFeatures("vt", {sourceLayer: "streams", filter: ["==", ["id"], x.r.id]})[0] : null;
      if (f) {
        const p = StreamsTiles.props(Object.assign({}, f.properties), "streams");
        if (o.isolate && window.streamSearch && streamSearch.spec) o.isolate(Object.assign(streamSearch.spec(x.c.e), {d: p.d || null}));
        o.open(new maplibregl.LngLat(p.x, p.y), p, x.r.id);
      } else if (Date.now() - t0 < 12000) setTimeout(look, 120);
      else { back(true); o.toast("This creek didn't load. Check the connection and try again."); }
    };
    setTimeout(look, 60);
  }
  // our own moves of the map (they don't make the list ask to search again)
  function go(cam) { ours++; M.once("moveend", () => { ours--; moved(); }); M.easeTo(cam); }
  // the card is open (map_shell.js popup): the way back at its head; closed by anything, the list again
  function opened(pop, el, id, fid) {
    if (!card || id !== "streams" || fid !== card.x.r.id) return;
    const s = seq;
    card.pop = pop;
    const b = document.createElement("button");
    b.type = "button"; b.className = "cl-back"; b.innerHTML = `${o.ic("back")}Back to the list`;
    b.addEventListener("click", () => { card && (card.sure = true); pop.remove(); });
    // "Route" closes the card to show the whole way in: the map stays with it
    el.addEventListener("click", e => { if (card && e.target.closest(".sh-a-route,.rts")) card.route = card.hand = true; }, true);
    const h = el.querySelector(".pp");
    if (h) h.prepend(b);
    pop.on("close", () => { if (s === seq && card && card.pop === pop) back(performance.now() - tapAt > 250); });
  }
  // view: put the map back too (not after a tap on the map itself, and not once you have moved it since, unless you asked)
  function back(toView) {
    const c = card;
    card = null; seq++;
    if (o.isolate) o.isolate(null);
    // the route the card drew goes with it (map_routes.js keeps one until the next tap on the map)
    if (!c.route) setTimeout(() => document.dispatchEvent(new Event("creeklist-back")), 40);
    crowd();
    if (!on) return;
    requestAnimationFrame(() => { rowsEl.scrollTop = c.back.top; box.parentNode.scrollTop = c.back.sheet;
      const r = rowsEl.querySelector(".cl-r.on"); if (r && !o.narrow()) r.focus({preventScroll: true}); });
    if (toView && (c.sure || !c.hand)) { const v = c.back.v; go({center: [v[0], v[1]], zoom: v[2], bearing: v[3], pitch: v[4], duration: 500}); }
    else moved();
  }

  function toggle(v) {
    on = v === undefined ? !on : v;
    if (!on) { seq++; card = null; sel = -1; }
    else shown = PAGE;
    render();
    changed();
    if (!on) return;
    document.dispatchEvent(new CustomEvent("creeklist-open"));
    load().then(() => { if (M.isMoving()) M.once("moveend", search); else search(); },
      e => { console.error(e); box.querySelector(".cl-n").textContent = "The list didn't load"; rowsEl.innerHTML = `<div class="cl-foot">Check the connection, then close the list and open it again.</div>`; });
  }
  document.addEventListener("today-scores", () => { if (on && C && !card) search(); });      // Today switched on or off, or newer numbers
  const changed = () => document.dispatchEvent(new Event("creeklist"));       // map3d.html: the link

  // opts: {map, host (the element the list goes after), from, col, mins, ic, narrow, toast, room() -> [px the bar covers, px the
  // sheet covers], isolate, open(lngLat, properties, id), changed(on)}
  function mount(opts) {
    o = opts; M = o.map;
    box = document.createElement("section");
    box.className = "cl-box"; box.hidden = true;
    box.innerHTML = `<div class="cl-hd"><b class="cl-n"></b><label>Sort <select aria-label="Sort the creeks"><option value="best">Best match</option><option value="close">Closest</option><option value="size" hidden disabled>Fish size</option></select></label>` +
      `<button type="button" class="cl-x" aria-label="Close the list">${o.ic("x")}</button></div>` +
      `<div class="cl-k" hidden></div><button type="button" class="cl-again" hidden>Map moved: search this area</button><div class="cl-rows"></div>`;
    o.host.after(box);
    rowsEl = box.querySelector(".cl-rows");
    const pick = box.querySelector("select");
    pick.addEventListener("change", () => { sort = pick.value; search(); changed(); });
    box.querySelector(".cl-k").addEventListener("click", e => { const b = e.target.closest("[data-k]"); if (b) troutKinds.choose(b.dataset.k); });
    box.querySelector(".cl-x").addEventListener("click", () => toggle(false));
    box.querySelector(".cl-again").addEventListener("click", search);
    rowsEl.addEventListener("click", e => {
      const r = e.target.closest(".cl-r");
      if (r) open(+r.dataset.i);
      else if (e.target.closest(".cl-more")) { shown += PAGE; render(true); }
    });
    const hover = v => e => { const r = e.target.closest && e.target.closest(".cl-r"); if (r) light(+r.dataset.i, v); };
    rowsEl.addEventListener("mouseover", hover(true)); rowsEl.addEventListener("mouseout", hover(false));
    document.addEventListener("streamfilter", () => { if (on && C && !card) search(); });
    M.on("click", () => { tapAt = performance.now(); });
    // the search closes the card too: the map stays for what is searched
    document.addEventListener("shell-search-focus", () => { if (card) card.hand = true; }, true);
    M.on("moveend", e => { if (!on) return; if (card && e.originalEvent) card.hand = true; crowd();
      if (!ours && !card) moved(); });
    const m = /[&#]list=(best|close|size)\b/.exec(location.hash);
    if (m) { sort = pick.value = m[1]; toggle(true); }
  }
  const has = D => !!(((D || {}).tiles || {}).classes || {}).drive;         // a map built since creekfacts.py

  const st = document.createElement("style");
  st.id = "cl-style";
  st.textContent = `
.cl-box{display:flex;flex-direction:column;min-height:0;flex:1;margin:4px -14px 0;border-top:1px solid #edf0f2}.cl-box[hidden]{display:none}
.cl-hd{display:flex;align-items:center;gap:8px;padding:6px 4px 6px 14px;flex:none}.cl-n{font-size:15px;white-space:nowrap}
.cl-hd label{margin-left:auto;color:#6c757d;font-size:13px;white-space:nowrap;display:flex;align-items:center;gap:6px}
.cl-hd select{height:34px;border:1px solid #d0d5db;border-radius:17px;background:#fff;color:#212529;font:500 14px system-ui,sans-serif;padding:0 8px}
.cl-x{border:0;background:none;width:44px;height:40px;display:flex;align-items:center;justify-content:center;color:#6c757d;cursor:pointer}
.cl-again{flex:none;margin:0 14px 8px;min-height:40px;border:0;border-radius:20px;background:#1864ab;color:#fff;font:600 14px system-ui,sans-serif;cursor:pointer}.cl-again[hidden]{display:none}
.cl-rows{flex:1;min-height:0;overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;border-top:1px solid #edf0f2}
.cl-r{display:flex;align-items:center;gap:8px;width:100%;min-height:56px;padding:7px 14px;border:0;border-bottom:1px solid #f1f3f5;background:#fff;text-align:left;font:inherit;color:#1d2329;cursor:pointer}
.cl-r.on{background:#e7f0fb}@media (hover:hover){.cl-r:hover,.cl-r.hv{background:#f1f3f5}.cl-r.on:hover{background:#dbe9fa}}
.cl-pin,.cl-m span{display:flex;align-items:center;justify-content:center;box-sizing:border-box;border-radius:50% 50% 50% 0;transform:rotate(-45deg);background:#1d2329;color:#fff}
.cl-pin{flex:none;width:28px;height:28px;border-radius:14px;transform:none;font:700 13px system-ui,sans-serif}
.cl-t{min-width:0;flex:1}.cl-t b,.cl-t small{display:block}.cl-t small{display:flex;flex-wrap:wrap;align-items:center}.cl-t small span{white-space:nowrap;display:flex;align-items:center}
.cl-t small span+span::before{content:"·";margin:0 3px}.cl-t .cl-d .shi{width:14px;height:14px;margin-right:3px;color:#6c757d}
.cl-t b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:15px;line-height:1.3}.cl-t b i{font-weight:400;font-style:normal;color:#6c757d;font-size:13px;margin-left:6px}
.cl-t small{color:#495057;font-size:12.5px;line-height:1.4}
.cl-s{flex:none;min-width:38px;height:32px;border-radius:9px;color:#fff;font:700 16px/32px system-ui,sans-serif;text-align:center}
.cl-k{flex:none;padding:0 14px 8px}.cl-k[hidden]{display:none}.cl-k div{display:flex;gap:5px}.cl-k div+div{margin-top:5px}.cl-k p{margin:7px 0 0;font-size:13px;color:#495057}
.cl-k button{flex:1 1 auto;min-width:0;min-height:40px;padding:0 4px;border:1px solid #b6c1ca;border-radius:9px;background:#fff;color:#1d2329;font:14px system-ui,sans-serif;cursor:pointer;white-space:nowrap}
.cl-k button.on{background:#1864ab;border-color:#1864ab;color:#fff;font-weight:600}
.cl-t small.cl-w{display:block;color:#1d2329}.cl-t small.cl-no{display:block;color:#8f1d1d;font-weight:600}.cl-t b.cl-z{display:inline;font-size:inherit;font-weight:400}.cl-size .cl-t b.cl-z{font-weight:700}
.cl-more{display:block;width:calc(100% - 28px);margin:10px 14px 4px;min-height:44px;border:1px solid #d0d5db;border-radius:22px;background:#fff;color:#1864ab;font:600 14px system-ui,sans-serif;cursor:pointer}
.cl-now{position:sticky;top:0;z-index:1;margin:0 10px 6px;padding:6px 10px;border-radius:8px;background:#fff3bf;color:#5c3c00;font-weight:600;font-size:12.5px;line-height:1.35}
.cl-foot{padding:10px 14px 14px;color:#6c757d;font-size:12.5px}
.cl-m{border:0;background:none;padding:6px 6px 2px;margin:0;cursor:pointer;-webkit-tap-highlight-color:transparent}
.cl-m span{width:25px;height:25px;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.45);font:700 12px system-ui,sans-serif;margin-bottom:5px}
.cl-m em{font-style:normal;transform:rotate(45deg)}
.cl-m.hv{z-index:3}.cl-m.hv span{background:#1864ab}
.cl-m.on{z-index:4}.cl-m.on span{background:#1864ab;width:34px;height:34px;font-size:15px;margin-bottom:7px}
.cl-m.dot{padding:12px 12px 0;z-index:-1}.cl-m.dot span{width:11px;height:11px;font-size:0;border-radius:50%;margin:0 0 -5px}
.cl-back{display:flex;align-items:center;gap:4px;border:0;background:none;color:#1864ab;font:600 14px system-ui,sans-serif;min-height:40px;margin:-6px 0 0 -6px;padding:0 10px 0 0;cursor:pointer}
.cl-back svg{width:20px;height:20px}`;
  document.head.appendChild(st);
  return {has, mount, toggle, opened, whole, on: () => on, part: () => on ? "&list=" + sort : ""};
})();
