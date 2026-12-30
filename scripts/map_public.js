// Where the public can fish, on the map pages (the user, 2026-12-28: "on the dwr website it shows what part is public access
// and that should be outlined, on other streams there are public access pulloffs not listed on the map, we should
// highlight the public land that borders the stream"). 11h_public.py makes the tiles (public.pmtiles: pb the banks, ps
// the state's stretches, pp the points the map lacks) and the card's words (public_core.js, window.PUBLIC). pages.py puts this
// file in the pages of a map that has them. Three layers, off at first, and one shortcut for all three (map_shell.js):
//   pub-ps   the state's stretches: an outline round the creek, which keeps its own colour between its two lines
//   pub-pb   the public banks: a green line on each side of the water that is public land, dashes where it isn't sure
//            (from zoom 10: farther out they are a blur)
//   pub-pp   parking, pull-offs and walk-in points the map's other lists lack
// publicMaplibre(map, D, T) adds them (T: the page's stream widths, so the lines keep clear of the creek in every colour
// mode); its paint(k, opacity) follows the colour mode, filter(f) the creek filters, and points() adds the points. publicCard(id, n0) is a creek
// card's "Who can fish here".
(function () {
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  // what the state says of a stretch: [outline, its dashes, the words in the key]
  const DARK = "#3b2f00";
  const KIND = {o: ["#ffc400", null, "Listed as public"], p: ["#ffc400", [0.8, 0.6], "Permit, fee or kids only"],
                q: ["#ffffff", [0.4, 0.45], "Not sure: ask first"], c: ["#ff3b30", null, "Closed"]};
  const BANK = "#12a150";
  let P = null, wait = null;
  const agency = () => P && P.ag && P.ag[0] ? P.ag[0].a : "state";
  function load() {
    if (!P && window.PUBLIC) P = window.PUBLIC;
    if (P) return Promise.resolve(P);
    // (a plain <script>: the file isn't one of weblib.py's packed ones, so there is no .gz to look for)
    return wait || (wait = new Promise((ok, no) => {
      const el = document.createElement("script");
      el.src = "public_core.js";
      el.onload = () => ok(P = window.PUBLIC || null);
      el.onerror = () => { el.remove(); wait = null; no(new Error("public_core.js did not load")); };
      document.head.appendChild(el);
    }));
  }
  const line = (c, dash, w = 3) => `<svg width="26" height="13" viewBox="0 0 26 13" aria-hidden="true" style="vertical-align:-2px;margin-right:7px;flex:none">` +
    `<path d="M0 6.5H26" stroke="#2a6fc0" stroke-width="3"/>` + (dash === "bank" || dash === "bankq"
      ? `<path d="M0 11.2H26" stroke="${c}" stroke-width="${w}"${dash === "bankq" ? ' stroke-dasharray="4 3"' : ""}/>`
      : `<path d="M0 2H26M0 11H26" stroke="${DARK}" stroke-width="3.6"/><path d="M0 2H26M0 11H26" stroke="${c}" stroke-width="2.2"${dash ? ` stroke-dasharray="${dash}"` : ""}/>`) + `</svg>`;
  const cell = (svg, t) => `<span style="display:flex;align-items:center;min-width:0">${svg}<span>${t}</span></span>`;
  function keyHtml(on) {
    if (!P) return "";
    const kinds = new Set(P.w.map(w => w.c)), a = P.ag[0];
    const cells = (on.ps ? ["o", "p", "q", "c"].filter(k => kinds.has(k)).map(k => cell(line(KIND[k][0], {p: "5 4", q: "3 3"}[k]), KIND[k][2])) : [])
      .concat(on.pb ? [cell(line(BANK, "bank", 3), "Public land on that bank" + (on.far ? " (zoom in)" : "")), cell(line(BANK, "bankq", 2), "Bank not sure")] : []);
    return `<div style="display:grid;grid-template-columns:auto auto;justify-content:start;gap:2px 14px">${cells.join("")}</div>` +
      `<div class="dm" style="margin-top:3px;font-size:11px">Tap a creek for its rules. Posted signs win.` +
      (a && on.ps ? ` From <a href="${esc(a.u)}" target="_blank" rel="noopener">${esc(a.a)}'s map ↗</a>` : "") + `</div>`;
  }

  window.publicTiles = "public.pmtiles";                 // for a view saved for offline use (lib/streams/map_tiles.js)
  window.publicMaplibre = function (map, D, T) {
    if (!(window.StreamsTiles && StreamsTiles.archive)) return null;
    map.addSource("pub", {type: "vector", url: StreamsTiles.archive(publicTiles),
      attribution: "Where you can fish: state fish agencies, USFS, © OpenStreetMap contributors"});
    const on = {ps: false, pb: false, far: map.getZoom() < 11};
    // Everything here lies under the creeks (map3d.html calls this before it adds them) as whole bands, each narrower one
    // on top of the wider: white, the bank's green, white, dark, the outline's colour, white, then the creek itself. Lines
    // drawn with a gap or beside the creek instead fold over themselves at every kink of a small creek.
    const add = (id, layer, filter, color, dash, more) => map.addLayer({id, type: "line", source: "pub", "source-layer": layer, ...(more || {}), ...(filter ? {filter} : {}),
      layout: {"line-join": "round", "line-cap": dash ? "butt" : "round", visibility: "none"}, paint: {"line-color": color, ...(dash ? {"line-dasharray": dash} : {})}});
    const is = v => ["==", ["get", "v"], v], Z10 = {minzoom: 10};
    // the banks. pb: both alike; p1: one bank, or two that differ, a line beside the creek (it runs downstream, so sd 1, its
    // right, is the right bank). v: 2 public land, 1 not sure
    add("pub-pb-0", "pb", null, "#ffffff", null, Z10);
    add("pub-pb-2", "pb", is(2), BANK, null, Z10);
    add("pub-pb-1", "pb", is(1), BANK, [0.55, 0.45], Z10);
    add("pub-pb-i", "pb", null, "#ffffff", null, Z10);
    add("pub-p1-0", "p1", is(2), "#ffffff", null, Z10);
    add("pub-p1-2", "p1", is(2), BANK, null, Z10);
    add("pub-p1-1", "p1", is(1), BANK, [2.4, 1.8], Z10);
    // the state's stretches: the outline, the closed ones last
    add("pub-ps-e", "ps", null, DARK);
    ["o", "p", "q", "c"].forEach(u => add("pub-ps-" + u, "ps", ["==", ["get", "u"], u], KIND[u][0], KIND[u][1]));
    add("pub-ps-i", "ps", null, "#ffffff");
    const PS = ["e", "o", "p", "q", "c", "i"].map(k => "pub-ps-" + k), PB = ["pb-0", "pb-2", "pb-1", "pb-i", "p1-0", "p1-2", "p1-1"].map(k => "pub-" + k);
    // widths by zoom, px: the outline's band each side and a bank's; the creek's own is that of the colour mode k
    const OW = [[7, 1.2], [9, 1.6], [11, 2], [13, 2.5], [16, 4]], BW = [[10, 0.7], [11, 1.1], [12, 1.7], [13, 2.4], [16, 4.5]], GAP = 1, EDGE = 0.7;
    const at = (st, z) => { for (let i = 1; i < st.length; i++) if (z <= st[i][0]) return st[i - 1][1] + (st[i][1] - st[i - 1][1]) * Math.max(0, z - st[i - 1][0]) / (st[i][0] - st[i - 1][0]); return st[st.length - 1][1]; };
    let mode = "wd";
    let dim = 1;                                        // the page's focus, similar streams and isolated creek
    function paint(k, op) {
      mode = k ? (k === "wm" ? "wf" : k) : mode;         // ("When": at most the score's own width)
      if (op !== undefined) {                          // (bands lie on bands: a faint pile of them would still show, so none)
        dim = Array.isArray(op) ? ["case", ["<", op, 0.3], 0, op] : op;
        PS.concat(PB).forEach(id => map.setPaintProperty(id, "line-opacity", dim));
      }
      const byZ = f => ["interpolate", ["exponential", 1.5], ["zoom"], ...T.ZW.flatMap(s => { const [z, w] = T.stop(mode, 0)(s); return [z, f(z, w)]; })];
      const set = (id, what, f) => map.setPaintProperty("pub-" + id, what, byZ(f));
      const wide = (id, extra) => set(id, "line-width", (z, w) => ["+", w, typeof extra === "function" ? extra(z) : extra]);
      wide("ps-i", 2 * GAP);
      wide("ps-e", z => 2 * (GAP + at(OW, z) + EDGE));
      ["o", "p", "q", "c"].forEach(u => wide("ps-" + u, z => 2 * (GAP + at(OW, z))));
      // from the creek's edge to the bank's band: past the outline where that is shown and the reach has one
      const from = z => ["case", ["has", "q"], on.ps ? GAP + at(OW, z) + EDGE : GAP, GAP];
      wide("pb-i", 2 * GAP);
      ["pb-1", "pb-2"].forEach(id => wide(id, z => ["*", 2, ["+", from(z), at(BW, z)]]));
      wide("pb-0", z => ["*", 2, ["+", from(z), at(BW, z) + (z < 12 ? 0.4 : 0.8)]]);
      ["0", "1", "2"].forEach(v => {
        map.setPaintProperty("pub-p1-" + v, "line-width", ["interpolate", ["linear"], ["zoom"], ...BW.flatMap(([z, w]) => [z, w + (v === "0" ? 1.6 : 0)])]);
        set("p1-" + v, "line-offset", (z, w) => ["*", ["get", "sd"], ["+", ["/", w, 2], from(z), at(BW, z) / 2]]);
      });
    }
    paint("wd");
    const legend = () => document.getElementById("shell-keys") || document.querySelector("#legend .pb");
    function key() {
      const box = legend();
      if (!box) return;
      let el = box.querySelector(".pubkey");
      if (!on.ps && !on.pb) { if (el) el.remove(); return; }
      if (!el) { box.insertAdjacentHTML("beforeend", `<div class="pubkey" style="margin-top:6px;border-top:1px solid #eee;padding-top:6px;font-size:12px;line-height:1.4"></div>`); el = box.querySelector(".pubkey"); }
      el.innerHTML = keyHtml(on);
    }
    map.on("zoomend", () => { const far = map.getZoom() < 11; if (far !== on.far) { on.far = far; key(); } });
    const shown = k => v => { on[k] = v; paint(); load().then(key, key); };
    const sym = c => `<span style='color:${c}'>━</span>`;
    function points() {
      // the points: the look of the map's own parking and access marks with a dark ring, so new ones are told apart
      map.addLayer({id: "poi-more", type: "circle", source: "pub", "source-layer": "pp", minzoom: 10, layout: {visibility: "none"},
        paint: {"circle-radius": ["interpolate", ["linear"], ["zoom"], 10, 5, 12, 8.5], "circle-color": ["match", ["get", "t"], "Parking", "#1c7ed6", "#0c8599"],
                "circle-stroke-color": "#ffc400", "circle-stroke-width": 2.5}});
      map.addLayer({id: "poi-more-text", type: "symbol", source: "pub", "source-layer": "pp", minzoom: 11,
        layout: {"text-field": ["match", ["get", "t"], "Parking", "P", "A"], "text-font": ["Noto Sans Medium"], "text-size": 11, "text-allow-overlap": true, "text-ignore-placement": true, visibility: "none"},
        paint: {"text-color": "#ffffff"}});
    }
    // the page's stream filters: a creek they hide takes its lines along (each layer's own filter kept)
    const own = new Map(PS.concat(PB).map(id => [id, map.getFilter(id)]));
    const filter = f => own.forEach((o, id) => map.setFilter(id, o ? ["all", o, f] : f));
    return {paint, points, filter, entries: [
      ["pub-ps", "Trout stretches the state lists as public", `<span style="display:inline-block;width:14px;height:4px;border:solid #e0a800;border-width:2px 0;background:#2a6fc0"></span>`, PS, false, shown("ps")],
      ["pub-pb", "Public land on the bank", sym(BANK), PB, false, shown("pb")],
      ["pub-pp", "More parking &amp; pull-offs", "<span class='poi pk mini' style='outline:2px solid #ffc400'>P</span>", ["poi-more", "poi-more-text"], false]]};
  };

  // ---- the card ----
  const mi = x => x >= 0.095 ? x.toFixed(1) + " mi" : Math.max(100, Math.round(x * 5280 / 50) * 50) + " ft";
  const part = (x, L) => x >= 0.93 * L ? "" : ` (${mi(x)} of ${mi(L)})`;
  // which banks are public land along the reach (r: miles; both, left only, right only, unsure), in plain words
  function banks(r) {
    const [L, both, left, right, uns, own] = r, at = own && own.length ? own.map(i => P.n[i]).join(" and ") : "", any = both + left + right;
    if (any < 0.01) return uns >= 0.01 ? ["Public land: not sure", `The records show land here with limited or unclear access${part(uns, L)}. Check before you go down to the water.`] : null;
    if (both >= 0.93 * L) return ["Public land on both banks", at];
    if (any >= 0.93 * L && left >= 0.93 * L) return ["Public land on the left bank only", `${at}. Left is your left hand facing downstream.`];
    if (any >= 0.93 * L && right >= 0.93 * L) return ["Public land on the right bank only", `${at}. Right is your right hand facing downstream.`];
    const bits = [both >= 0.01 ? `both banks for ${mi(both)}` : "", left >= 0.01 ? `the left bank for ${mi(left)}` : "", right >= 0.01 ? `the right bank for ${mi(right)}` : ""].filter(Boolean);
    return ["Public land on part of this stretch", `${bits.join(", ")}, of ${mi(L)} (${at}). Left and right are as you face downstream. The green line shows where.`];
  }
  // what the state says of a stretch, its parts that differ only in the bank to fish from as one: ws [[words, miles], ...];
  // skipY: both banks are public land, so the owners' season says nothing here
  function stretch(ws, L, skipY) {
    const w = ws[0][0], len = ws.reduce((t, x) => t + x[1], 0), red = w.c === "c";
    const lines = [w.x, w.y && !skipY ? w.y : "", w.r].filter(Boolean).map(esc)
      .concat(ws.filter(([x]) => x.b).map(([x, m]) => (m >= 0.93 * len ? "" : `For ${mi(m)} of it: `) + esc(x.b) +
        ` <a href="${esc(x.m)}" target="_blank" rel="noopener">Map ↗</a>`));
    return `<div class="pubw" style="margin:0 0 8px"><b${red ? ' class="warn"' : ""}>${red ? "⛔ " : ""}${esc(w.t)}</b>` +
      `<div class="dm">${esc(w.a)}'s list: ${esc(w.n)}${part(len, L)}</div>` +
      lines.map(t => `<div style="margin-top:3px">${t}</div>`).join("") +
      (w.u ? `<div style="margin-top:3px"><a href="${esc(w.u)}" target="_blank" rel="noopener">${esc(w.l || w.a)} ↗</a></div>` : "") + `</div>`;
  }
  // a reach's section: {v: the few words beside its title, html} (null: the records say nothing of it)
  window.publicCard = function (id, n0) {
    if (!P || P.n0 !== n0) return null;                 // (words made for another build of the map's reaches are not this one's)
    const r = P.r[id];
    if (!r) return {v: "no public right on record", html: `<div>No public land on its banks and no ${esc(agency())} listing. That doesn't mean it is closed: it is likely private, so ask the owner.</div>`};
    const b = banks(r), both = r[1] >= 0.93 * r[0], groups = new Map();
    (r[6] || []).forEach(([i, m]) => { const w = P.w[i], k = w.t + "|" + w.n; groups.set(k, (groups.get(k) || []).concat([[w, m]])); });
    const ws = [...groups.values()], first = ws.length ? ws[0][0][0] : null, shut = ws.some(g => g[0][0].c === "c");
    const note = ws.map(g => g[0][0]).find(w => w.o);
    const v = shut ? (ws.length > 1 ? "part is closed" : "closed") : first ? {o: "listed as public", p: "open with limits", q: "not sure"}[first.c]
      : b && b[0].startsWith("Public land on") ? b[0].replace("Public land on ", "public: ").replace(" of this stretch", "") : "not sure";
    return {v, html: (note ? `<div class="warn" style="margin:0 0 6px">${esc(note.o)} <a href="${esc(note.v)}" target="_blank" rel="noopener">Notice ↗</a></div>` : "") +
      ws.map(g => stretch(g, r[0], both)).join("") +
      (b ? `<div style="margin:0 0 6px"><b>${esc(b[0])}</b><div>${esc(b[1])}</div></div>` : ws.length ? `<div style="margin:0 0 6px">No public land on its banks in the records.</div>` : "") +
      `<div class="dm">From the state's list and land records (${esc(P.built)}). Posted signs win.</div>`};
  };
  window.publicLoad = load;
  // the state's word for a reach in a few words, for the creek list (map_list.js): null where it lists nothing there
  window.publicListed = function (id, n0) {
    const r = P && P.n0 === n0 ? P.r[id] : null, k = r && r[6] ? [...new Set(r[6].map(([i]) => P.w[i].c))] : [];
    if (!k.length) return null;
    if (k.includes("c")) return k.length > 1 ? "part is closed" : "closed";
    return k.includes("o") ? "listed as public" : k.includes("p") ? "open with limits" : "not sure: ask first";
  };
  // the reaches the state lists as open, for the public access filter (map_filter.js): all of it, or with a permit, a fee or for some
  // people; none it lists a closed part on
  window.publicOpen = n0 => !P || P.n0 !== n0 ? [] : Object.keys(P.r).filter(id => {
    const k = (P.r[id][6] || []).map(([i]) => P.w[i].c);
    return !k.includes("c") && (k.includes("o") || k.includes("p"));
  }).map(Number);
  // the points' tip and card words, as the map's other parking and access points have them
  window.publicPoint = p => `<b>${esc(p.n)}</b><div class="dw">${esc(p.t)}${p.w ? " · " + esc(p.w) : ""}${p.f ? ` · ${p.f} ft from the water` : ""}</div>` +
    [p.p && p.t !== "Parking" ? "Parking" : "", p.no ? esc(p.no.replace(/^./, c => c.toUpperCase())) : "", p.l ? "On public land: " + esc(p.l) : "",
     `<span class="dm">${p.s === "OpenStreetMap" ? "From OpenStreetMap, on public land" : "Official access: " + esc(p.s)}. Park only where signs allow.</span>`].filter(Boolean).join("<br>");
})();
