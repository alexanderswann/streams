// "Export for Gaia GPS / onX" (offline-plan.md P5; the user, 2026-11-30: "GPX/KML for Gaia/onX (Recommended)"). offline.js
// loads this file on the first tap on its row under "Backups for other apps" and calls StreamsExport.open(ctx) (ctx: the
// map, the area, its label, the site's root, the view's bounds, whether there is a connection, a line under the panel).
// It makes the files in the browser from the map's own published data: <area>/export_data.json.gz (scripts/exportdata.py,
// made at publish: the reaches scoring 45 or more, the named trailheads and parking, the waterfalls and swimming holes,
// with what this file reads of them). Where a map has none (output/ opened from this Mac, a map published before
// 2026-12-25) it reads the whole data files that one is made from, map3d_data.js and map3d_layers.js: fetched and
// unpacked here, never run (they would replace the page's MAP3D), only the features wanted parsed, one at a time.
//  - Creeks: the reaches with a fish score at or above the floor chosen (55 by default, the maps' "best remote trout
//    water"), one track (GPX) or placemark (KML, coloured as the map colours fish scores) per creek: its name and basin
//    as the popups give them ("Unnamed creek (<basin's creek>)" for unnamed reaches), its scores and length, and the
//    notes of its best-scoring reach (best time, flow, the way in, trout, heat, wilderness).
//  - Points: waterfalls, cascades and swimming holes, and named trailheads, parking and water access.
//  - Each file stays under Gaia GPS's 1,000 items and onX's 4 MB (their help centres, 2026-11-30): more go to numbered
//    files ("1 of 2").
//  - Credits in each file, an ODbL notice where OpenStreetMap's points are in, each point's own source in its note.
//  - The share sheet where the browser shares files (iPhone: Save to Files, or open in Gaia), else a download per file.
//  - Needs a connection: a saved copy keeps the map's tiles, not these data files.
(function () {
  "use strict";
  if (window.StreamsExport) return;
  const ITEMS = 1000, BYTES = 3.9e6;                 // per file: Gaia GPS 1,000 features; onX 4 MB (a margin kept)
  const LOW = 15, LOWCOL = "#8d9aa8";                // map3d.html's fish-score colours (rampX)
  const RAMP = ["#3fb0a8", "#2a93c4", "#2a6fc0", "#3a4fb0", "#4b2f9c", "#3a1670"];
  const colour = v => { let c = LOWCOL; RAMP.forEach((r, i) => { if (v >= LOW + (100 - LOW) * i / RAMP.length) c = r; }); return c; };
  const SITE = "alexanderswann.github.io/streams";
  const val = v => v == null || v === "None" || v === "none" || v === "nan" || v === "null" ? "" : String(v).trim();
  const xml = s => String(s == null ? "" : s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "")
    .replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;"}[c]));
  const text = h => { const d = document.createElement("div"); d.innerHTML = String(h || ""); return d.textContent.replace(/\s+/g, " ").trim(); };
  const cut = (s, n) => s.length > n ? s.slice(0, n - 1).replace(/\s+\S*$/, "") + "…" : s;
  const sqmi = km2 => km2 == null ? "" : (km2 * 0.386102 < 10 ? (km2 * 0.386102).toFixed(1) : Math.round(km2 * 0.386102).toLocaleString("en-US")) + " sq mi";
  const feet = m => m == null ? "" : Math.round(m * 3.28084).toLocaleString("en-US") + " ft";
  const mb = b => b >= 1e6 ? (b / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1e3)) + " KB";
  const today = () => new Date().toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"});
  const utf8 = s => new TextEncoder().encode(s).length;

  // ---- the data files: <name>.gz unpacked (the site keeps them packed: weblib.pack), else the plain file ----
  async function gunzip(buf) {
    if (typeof DecompressionStream === "function")
      return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
    if (!window.StreamsInflate) await new Promise((ok, no) => {       // older browsers: inflate.js, beside this file
      const s = document.createElement("script");
      s.src = (document.querySelector('script[src*="lib/streams/export.js"]') || {}).src.replace(/export\.js.*$/, "inflate.js");
      s.onload = ok; s.onerror = () => no(new Error("inflate.js did not load")); document.head.appendChild(s);
    });
    return new TextDecoder().decode(window.StreamsInflate.gunzip(buf));
  }
  async function fetchText(url, maybe) {       // maybe: null where the site has no such file (404), not an error
    let r = null;
    try { r = await fetch(url + ".gz"); } catch (e) { r = null; }
    if (r && r.ok) {
      const buf = new Uint8Array(await r.arrayBuffer());
      return buf[0] === 0x1f && buf[1] === 0x8b ? gunzip(buf) : new TextDecoder().decode(buf);
    }
    const p = await fetch(url);
    if (maybe && p.status === 404) return null;
    if (!p.ok) throw new Error(p.status + " for " + url.replace(/^.*\//, ""));
    return p.text();
  }

  // ---- reading JSON in place: the top object's keys, and a FeatureCollection's features one at a time ----
  function strEnd(s, i) {                       // s[i] is a quote: the index after its string
    for (i++; i < s.length; i++) { const c = s.charCodeAt(i); if (c === 92) i++; else if (c === 34) return i + 1; }
    throw new Error("the data file is cut short");
  }
  function valEnd(s, i) {                       // the index after the JSON value starting at i
    const c0 = s.charCodeAt(i);
    if (c0 === 34) return strEnd(s, i);
    if (c0 === 123 || c0 === 91) {
      for (let d = 0; i < s.length; i++) {
        const c = s.charCodeAt(i);
        if (c === 34) i = strEnd(s, i) - 1;
        else if (c === 123 || c === 91) d++;
        else if ((c === 125 || c === 93) && --d === 0) return i + 1;
      }
      throw new Error("the data file is cut short");
    }
    let j = i;
    while (j < s.length && !/[,}\]\s]/.test(s[j])) j++;
    return j;
  }
  const skip = (s, i) => { while (i < s.length && /[\s,]/.test(s[i])) i++; return i; };
  function sections(s, want) {                  // window.MAP3D={...} or Object.assign(window.MAP3D, {...}): {key: [a, b]}
    const out = {};
    let i = s.indexOf("{", s.indexOf("MAP3D")) + 1;
    while (i > 0 && i < s.length) {
      i = skip(s, i);
      if (s[i] !== '"') break;
      const ke = strEnd(s, i), key = JSON.parse(s.slice(i, ke));
      i = s.indexOf(":", ke) + 1;
      while (/\s/.test(s[i])) i++;
      const ve = valEnd(s, i);
      if (want.includes(key)) out[key] = [i, ve];
      i = ve;
    }
    return out;
  }
  function features(s, range, pre) {            // the features of the FeatureCollection at range that pass pre(), parsed
    const out = [];
    if (!range) return out;
    let i = s.indexOf('"features":', range[0]);
    if (i < 0 || i > range[1]) return out;
    i = s.indexOf("[", i) + 1;
    while (i < range[1]) {
      i = skip(s, i);
      if (s[i] !== "{") break;
      const e = valEnd(s, i);
      if (!pre || pre(s, i, e)) out.push(JSON.parse(s.slice(i, e)));
      i = e;
    }
    return out;
  }
  function fsOf(s, a, b) {                      // a reach's fish score, from its text (its properties come first)
    const k = s.indexOf('"fs":', a);
    if (k < 0 || k > Math.min(b, a + 3000)) return null;
    const m = /^"fs":(-?[\d.]+)/.exec(s.slice(k, k + 24));
    return m ? +m[1] : null;
  }

  // ---- export_data.json (scripts/exportdata.py has the format, and read(), this function in Python) ----
  const DIGIT = {};
  "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_".split("").forEach((c, i) => { DIGIT[c] = i; });
  function unpack(d) {                          // {streams, parking, falls}: features as the data files have them
    const props = Array.from({length: d.n}, () => ({})), lines = d.n ? d.lines.split(",") : [];
    for (const k of Object.keys(d.cols)) {
      const c = d.cols[k], at = Array.isArray(c) ? i => c[i] : i => c.u[c.i[i]];
      for (let i = 0; i < d.n; i++) { const v = at(i); if (v != null) props[i][k] = v; }
    }
    let px = 0, py = 0;                         // the first point of the line before
    const line = t => {
      const out = [];
      let x = px, y = py, v = 0, sh = 0, dy = null;
      for (let i = 0; i < t.length; i++) {
        const c = DIGIT[t[i]];
        v |= (c & 31) << sh; sh += 5;
        if (c >= 32) continue;
        const n = v & 1 ? ~(v >> 1) : v >> 1;
        v = sh = 0;
        if (dy === null) { dy = n; continue; }
        y += dy; x += n; dy = null;
        if (!out.length) { px = x; py = y; }
        out.push([x / 1e5, y / 1e5]);
      }
      return out;
    };
    const streams = lines.map((t, i) => ({type: "Feature", properties: props[i], geometry:
      {type: "MultiLineString", coordinates: d.raw[i] || (t ? t.split(".").map(line) : [])}}));
    return {streams, parking: d.parking, falls: d.falls};
  }

  // ---- what goes in ----
  const lineOf = g => g && g.type === "LineString" ? [g.coordinates] : g && g.type === "MultiLineString" ? g.coordinates : [];
  const inside = (b, x, y) => !b || (y >= b[0][0] && y <= b[1][0] && x >= b[0][1] && x <= b[1][1]);
  const touches = (b, lines) => !b || lines.some(l => l.some(c => inside(b, c[0], c[1])));
  function metres(l) {
    let m = 0;
    for (let i = 1; i < l.length; i++) {
      const [x0, y0] = l[i - 1], [x1, y1] = l[i], k = Math.cos((y0 + y1) / 2 * Math.PI / 180);
      m += Math.hypot((x1 - x0) * 111320 * k, (y1 - y0) * 110540);
    }
    return m;
  }
  function bestTime(p) {                        // the calendar's "Best time" line, as the popup says it (map_calendar.js)
    try {
      if (!window.calRow || !window.troutCal || !window.troutCal.ready()) return "";
      const t = document.createElement("table");
      t.innerHTML = window.calRow(p);
      const h = t.querySelector(".calh");
      return h ? h.textContent.replace(/^\s*Best time\s*/, "").trim() : "";
    } catch (e) { return ""; }
  }

  async function collect(ctx, o, step) {
    const base = ctx.root + ctx.area + "/", b = o.view, min = o.min;
    step("Loading the map's data…");
    let reaches, parking = [], falls = [];
    const own = await fetchText(base + "export_data.json", true), d = own && JSON.parse(own);
    if (d && d.min <= min) {
      step("Picking the creeks…");
      const u = unpack(d);
      reaches = u.streams.filter(f => (f.properties.fs || 0) >= min && touches(b, lineOf(f.geometry)));
      if (o.park) parking = u.parking.filter(f => val(f.properties.n) && inside(b, ...f.geometry.coordinates));
      if (o.falls) falls = u.falls.filter(f => inside(b, ...f.geometry.coordinates));
    } else {                                    // the whole data files
      const s = await fetchText(base + "map3d_data.js");
      step("Picking the creeks…");
      const sec = sections(s, ["streams", "parking"]);
      reaches = features(s, sec.streams, (s, a, e) => (fsOf(s, a, e) || 0) >= min).filter(f => touches(b, lineOf(f.geometry)));
      if (o.park) parking = features(s, sec.parking).filter(f => val(f.properties.n) && f.geometry && inside(b, ...f.geometry.coordinates));
    }
    if (o.falls && !(d && d.min <= min)) {
      step("Loading the waterfalls…");
      const s = await fetchText(base + "map3d_layers.js");
      falls = features(s, sections(s, ["falls"]).falls).filter(f => f.geometry && inside(b, ...f.geometry.coordinates));
    }
    step("Making the files…");
    // one creek: the reaches of one name flowing into the same creek in the same river (as the popups name them)
    const groups = new Map();
    for (const f of reaches) {
      const p = f.properties, n = val(p.n), k = val(p.k), d = val(p.d);
      const va = val(p.va), key = n ? `n\u0001${n}\u0001${k}\u0001${d}` : `u\u0001${va}\u0001${k || d}\u0001${d}`;
      let g = groups.get(key);
      // the basin as the popup's second line gives it (map3d.html where(): the reach's creek system, then its river)
      const where = n && k === n ? (d !== n ? d : "") : d === k ? d : [k, d].filter(Boolean).join(" · ");
      if (!g) groups.set(key, g = {name: n || (va ? `Unnamed creek in ${va} (${k || d})` : `Unnamed creek (${k || d})`), where,
                                   lines: [], len: 0, hi: -1, lo: 1e9, best: null, tr: new Set()});
      for (const l of lineOf(f.geometry)) { g.lines.push(l); g.len += metres(l); }
      if (p.fs > g.hi) { g.hi = p.fs; g.best = p; }
      g.lo = Math.min(g.lo, p.fs);
      // (without the card's first words, "measured on this creek: ..." or "estimated from ...", measuredwords.py: the line has
      // room for the records themselves, and none was written for a creek with none)
      const tr = val(p.tr).replace(/^(?:measured|estimated) [^·]*(?:· |$)/, "");
      if (tr) g.tr.add(tr);
    }
    const creeks = [...groups.values()].sort((x, y) => y.hi - x.hi || y.len - x.len);
    const osm = [...falls, ...parking].some(f => /OpenStreetMap|\bOSM\b/.test(val(f.properties.src)));
    const sources = new Set();
    falls.concat(parking).forEach(f => val(f.properties.src).split(/\s*[·,]\s*/).filter(Boolean).forEach(x => sources.add(x.replace(/^OSM$/, "OpenStreetMap"))));
    return {creeks, falls, parking, osm, sources: [...sources].sort()};
  }

  // ---- the notes ----
  function creekNote(g, ctx, min) {
    const p = g.best, mi = g.len / 1609.344, lines = [];
    lines.push(`Fish score ${g.lo === g.hi ? g.hi : `${g.lo}–${g.hi}`} along ${mi < 10 ? mi.toFixed(1) : Math.round(mi)} mi (reaches scoring ${min} or more).`);
    if (g.where) lines.push(`Basin: ${g.where}.`);
    if (val(p.nw)) lines.push(`Flows into ${val(p.nw)}.`);
    const bt = bestTime(p);
    if (bt) lines.push(`Best time: ${bt}.`);
    const size = [p.o ? `order ${p.o}` : "", p.a != null ? sqmi(p.a) + " drainage" : "", p.el != null ? feet(p.el) : "",
                  p.gr != null ? `gradient ${p.gr}%` : ""].filter(Boolean).join(", ");
    if (size) lines.push(`Best reach: ${size}.`);
    const flow = val(p.dq) || val(p.fl);
    if (flow) lines.push(`Flow: ${cut(flow, 180)}`);
    if (val(p.acc)) lines.push(p.shut != null ? cut(text(p.acc), 240) : `Way in: ${cut(text(p.acc), 240)}`);     // (land closed to entry says so itself)
    if (g.tr.size) lines.push(`Trout: ${cut([...g.tr].join("; "), 200)}`);
    for (const [k, w] of [["ht", "Heat"], ["burn", "Burn"], ["wq", "Water quality"], ["flags", "Notes"]]) if (val(p[k])) lines.push(`${w}: ${cut(text(p[k]), 160)}`);
    lines.push(`Stream maps (${SITE}), ${today()}. The fish score ranks creeks within this map only.`);
    return lines.join("\n");
  }
  const sentences = parts => parts.filter(Boolean).map(x => x.replace(/[\s.]+$/, "")).join(". ") + ".";   // no ". ." where a part ends in one
  const fallNote = p => sentences([cap(val(p.kind) || "waterfall"), val(p.note), val(p.src) ? `Source: ${val(p.src)}` : ""]);
  const KIND = {trailhead: "Trailhead", parking: "Parking", access: "Water access"};
  function parkNote(p) {
    const what = [KIND[val(p.k)] || cap(val(p.k)) || "Parking", val(p.t) ? val(p.t) : "", val(p.st) && val(p.st) !== "open" ? val(p.st) : ""].filter(Boolean).join(", ");
    return sentences([what, val(p.fee) ? `Fee: ${val(p.fee)}` : "", val(p.no) ? cut(text(p.no), 240) : "", val(p.src) ? `Source: ${val(p.src)}` : ""]);
  }
  const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
  const at = (ctx, y, x, z) => `https://${SITE}/${ctx.area}/stream_map.html#${(+y).toFixed(5)},${(+x).toFixed(5)},${z}`;
  const c5 = v => (+v).toFixed(5).replace(/\.?0+$/, "");

  // ---- the files ----
  function credit(d, title) {
    return `${title}. Made ${today()} from Stream maps (${SITE}): the fish score ranks creeks within this map only. ` +
      `Creek lines: USGS 3DEP and NHD (public domain). ` + (d.sources.length ? `Points: ${d.sources.join(", ")}. ` : "") +
      (d.osm ? "Points from OpenStreetMap © OpenStreetMap contributors, under the Open Database License (ODbL) 1.0. " : "") +
      `Every source and its terms: https://${SITE}/credits.html`;
  }
  function gpxItems(d, ctx, min) {
    const out = [];
    for (const g of d.creeks) {
      const p = g.best;
      out.push(`<trk><name>${xml(`${g.name} · fish ${g.hi}`)}</name><desc>${xml(creekNote(g, ctx, min))}</desc>` +
        `<link href="${xml(at(ctx, p.y, p.x, 14))}"><text>Open on the map</text></link><type>creek</type>` +
        g.lines.map(l => `<trkseg>${l.map(c => `<trkpt lat="${c5(c[1])}" lon="${c5(c[0])}"/>`).join("")}</trkseg>`).join("") + `</trk>\n`);
    }
    for (const f of d.falls) {
      const p = f.properties, [x, y] = f.geometry.coordinates;
      out.push(`<wpt lat="${c5(y)}" lon="${c5(x)}"><name>${xml(val(p.name) || cap(val(p.kind)) || "Waterfall")}</name>` +
        `<desc>${xml(fallNote(p))}</desc><src>${xml(val(p.src))}</src><link href="${xml(at(ctx, y, x, 16))}"><text>Open on the map</text></link>` +
        `<type>${xml(val(p.kind) || "waterfall")}</type></wpt>\n`);
    }
    for (const f of d.parking) {
      const p = f.properties, [x, y] = f.geometry.coordinates;
      out.push(`<wpt lat="${c5(y)}" lon="${c5(x)}"><name>${xml(val(p.n))}</name><desc>${xml(parkNote(p))}</desc>` +
        `<src>${xml(val(p.src))}</src>` + (val(p.u) ? `<link href="${xml(val(p.u))}"><text>More</text></link>` : "") +
        `<type>${xml(val(p.k) || "parking")}</type></wpt>\n`);
    }
    // GPX keeps its waypoints before its tracks: the points go first in each file
    return out.sort((a, b) => (a.startsWith("<wpt") ? 0 : 1) - (b.startsWith("<wpt") ? 0 : 1));
  }
  function gpxFile(d, ctx, title, items) {
    const head = `<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="Stream maps (${SITE})" ` +
      `xmlns="http://www.topografix.com/GPX/1/1" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" ` +
      `xsi:schemaLocation="http://www.topografix.com/GPX/1/1 http://www.topografix.com/GPX/1/1/gpx.xsd">\n<metadata>` +
      `<name>${xml(title)}</name><desc>${xml(credit(d, title))}</desc><author><name>Stream maps</name></author>` +
      (d.osm ? `<copyright author="OpenStreetMap contributors (the points from OpenStreetMap)"><year>${new Date().getFullYear()}</year>` +
               `<license>https://opendatacommons.org/licenses/odbl/1-0/</license></copyright>` : "") +
      `<link href="https://${SITE}/credits.html"><text>Where the data comes from</text></link>` +
      `<time>${new Date().toISOString().replace(/\.\d+Z$/, "Z")}</time></metadata>\n`;
    return head + items.join("") + `</gpx>\n`;
  }
  const kcol = h => "ff" + h.slice(5, 7) + h.slice(3, 5) + h.slice(1, 3);        // #rrggbb -> KML's aabbggrr
  function kmlItems(d, ctx, min) {
    const out = [];
    for (const g of d.creeks) {
      const p = g.best, c = colour(g.hi).slice(1);
      out.push(["Creeks", `<Placemark><name>${xml(`${g.name} · fish ${g.hi}`)}</name><description>${xml(creekNote(g, ctx, min) + "\n" + at(ctx, p.y, p.x, 14))}</description>` +
        `<styleUrl>#c${c}</styleUrl><MultiGeometry>` + g.lines.map(l => `<LineString><tessellate>1</tessellate><coordinates>` +
        l.map(q => `${c5(q[0])},${c5(q[1])}`).join(" ") + `</coordinates></LineString>`).join("") + `</MultiGeometry></Placemark>\n`]);
    }
    for (const f of d.falls) {
      const p = f.properties, [x, y] = f.geometry.coordinates;
      out.push(["Waterfalls and swimming holes", `<Placemark><name>${xml(val(p.name) || cap(val(p.kind)) || "Waterfall")}</name>` +
        `<description>${xml(fallNote(p))}</description><styleUrl>#${/swim|pothole/.test(val(p.kind)) ? "swim" : "fall"}</styleUrl>` +
        `<Point><coordinates>${c5(x)},${c5(y)}</coordinates></Point></Placemark>\n`]);
    }
    for (const f of d.parking) {
      const p = f.properties, [x, y] = f.geometry.coordinates;
      out.push(["Trailheads, parking and water access", `<Placemark><name>${xml(val(p.n))}</name><description>${xml(parkNote(p) +
        (val(p.u) ? "\n" + val(p.u) : ""))}</description><styleUrl>#park</styleUrl><Point><coordinates>${c5(x)},${c5(y)}</coordinates></Point></Placemark>\n`]);
    }
    return out;
  }
  function kmlFile(d, ctx, title, items, min) {
    const styles = RAMP.map(c => `<Style id="c${c.slice(1)}"><LineStyle><color>${kcol(c)}</color><width>3</width></LineStyle></Style>`).join("") +
      `<Style id="c${LOWCOL.slice(1)}"><LineStyle><color>${kcol(LOWCOL)}</color><width>3</width></LineStyle></Style>` +
      `<Style id="fall"><IconStyle><color>ff2f9ae6</color></IconStyle></Style><Style id="swim"><IconStyle><color>fff7a14b</color></IconStyle></Style>` +
      `<Style id="park"><IconStyle><color>ff6d6d6d</color></IconStyle></Style>`;
    const folders = [];
    for (const [f, s] of items) { let x = folders.find(y => y[0] === f); if (!x) folders.push(x = [f, []]); x[1].push(s); }
    return `<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>${xml(title)}</name>` +
      `<description>${xml(credit(d, title))}</description>${styles}\n` +
      folders.map(([f, s]) => `<Folder><name>${xml(f === "Creeks" ? `Creeks, fish score ${min} or more` : f)}</name>\n${s.join("")}</Folder>\n`).join("") +
      `</Document></kml>\n`;
  }
  // the items cut into files of at most ITEMS items and BYTES bytes
  function split(items, size, room) {
    const parts = [];
    let cur = [], n = 0;
    for (const it of items) {
      const b = size(it);
      if (cur.length && (cur.length + 1 > ITEMS || n + b > BYTES - room)) { parts.push(cur); cur = []; n = 0; }
      cur.push(it); n += b;
    }
    if (cur.length) parts.push(cur);
    return parts;
  }

  // o: {scope: "map"|"view", format: "gpx"|"kml", min, falls, park, view: bounds or null}; returns [{name, type, text, items, bytes, blob}]
  async function build(ctx, o, step) {
    step = step || (() => {});
    const d = await collect(ctx, o, step);
    const what = o.scope === "view" ? "view" : "map", label = (ctx.label || ctx.area).replace(/ streams$/, "");
    const stem = `${ctx.area}-${what}-fish${o.min}`;
    const title = `${label}: ${o.scope === "view" ? "creeks in a view" : "creeks"} with a fish score of ${o.min} or more` +
      (o.falls || o.park ? `, ${[o.falls ? "waterfalls" : "", o.park ? "trailheads and parking" : ""].filter(Boolean).join(", ")}` : "");
    let parts;
    if (o.format === "kml") {
      const items = kmlItems(d, ctx, o.min);
      parts = split(items, it => utf8(it[1]), 4000).map((p, i, all) => kmlFile(d, ctx, title + (all.length > 1 ? ` (${i + 1} of ${all.length})` : ""), p, o.min));
    } else {
      const items = gpxItems(d, ctx, o.min);
      parts = split(items, utf8, 4000).map((p, i, all) => gpxFile(d, ctx, title + (all.length > 1 ? ` (${i + 1} of ${all.length})` : ""), p));
    }
    const ext = o.format === "kml" ? "kml" : "gpx", type = o.format === "kml" ? "application/vnd.google-earth.kml+xml" : "application/gpx+xml";
    const files = parts.map((t, i) => {
      const name = `${stem}${parts.length > 1 ? `-${i + 1}of${parts.length}` : ""}.${ext}`;
      const items = o.format === "kml" ? (t.match(/<Placemark>/g) || []).length : (t.match(/<wpt /g) || []).length + (t.match(/<trk>/g) || []).length;
      return {name, type, text: t, items, bytes: utf8(t), blob: new Blob([t], {type})};
    });
    files.counts = {creeks: d.creeks.length, falls: d.falls.length, parking: d.parking.length, osm: d.osm};
    return files;
  }

  // ---- the sheet ----
  let css = false;
  function style() {
    if (css) return;
    css = true;
    const st = document.createElement("style");
    st.textContent = `
.sx-back { position: fixed; inset: 0; z-index: 100000; background: rgba(0,0,0,.35); display: flex; align-items: flex-end; justify-content: center; }
.sx { background: #fff; color: #1d1d1f; width: 100%; max-width: 480px; max-height: 92vh; overflow: auto; border-radius: 14px 14px 0 0;
      padding: 14px 16px calc(16px + env(safe-area-inset-bottom)); font: 15px/1.4 system-ui, -apple-system, sans-serif; box-shadow: 0 -2px 16px rgba(0,0,0,.25); }
.sx-h { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.sx-h b { font-size: 17px; }
.sx-x { min-width: 44px; min-height: 44px; border: 0; background: none; font-size: 26px; line-height: 1; color: #495057; cursor: pointer; }
.sx-q { margin: 10px 0 6px; font-weight: 600; font-size: 13px; color: #495057; }
.sx-seg { display: flex; gap: 8px; }
.sx-seg label { flex: 1; }
.sx-seg input { position: absolute; opacity: 0; pointer-events: none; }
.sx-seg span { display: flex; flex-direction: column; justify-content: center; min-height: 48px; padding: 6px 10px; border: 1.5px solid #ced4da;
               border-radius: 10px; text-align: center; font-weight: 600; cursor: pointer; }
.sx-seg span small { font-weight: 400; color: #6b7280; font-size: 12px; }
.sx-seg input:checked + span { border-color: #1864ab; background: #e7f1fb; color: #0b3d91; }
.sx-seg input:disabled + span { opacity: .45; cursor: default; }
.sx-c { display: flex; align-items: center; gap: 10px; min-height: 44px; }
.sx-c input { width: 22px; height: 22px; }
.sx select { font: inherit; min-height: 36px; padding: 2px 6px; border-radius: 8px; border: 1px solid #ced4da; background: #fff; }
.sx-go { width: 100%; min-height: 48px; margin-top: 10px; border: 0; border-radius: 10px; background: #1864ab; color: #fff; font: 600 16px system-ui, -apple-system, sans-serif; cursor: pointer; }
.sx-go:disabled { background: #adb5bd; }
.sx-st { margin-top: 8px; color: #495057; font-size: 13px; min-height: 18px; }
.sx-st.err { color: #a61e4d; }
.sx-f { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 6px 0; border-top: 1px solid #e9ecef; font-size: 13px; }
.sx-f a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 12px; border-radius: 10px; background: #e7f1fb; color: #0b3d91; font-weight: 600; text-decoration: none; white-space: nowrap; }
.sx-share { width: 100%; min-height: 48px; margin-top: 8px; border: 1.5px solid #1864ab; border-radius: 10px; background: #fff; color: #0b3d91; font: 600 16px system-ui, -apple-system, sans-serif; cursor: pointer; }
.sx-tip { margin-top: 10px; font-size: 12.5px; color: #5c3d0e; background: #fff4e6; border-radius: 8px; padding: 7px 9px; }`;
    document.head.appendChild(st);
  }

  function viewOf(ctx) {
    const b = ctx.bounds && ctx.bounds();
    if (b) return b;
    const m = ctx.map;
    if (m && m.getBounds) { const g = m.getBounds(); return [[g.getSouth(), g.getWest()], [g.getNorth(), g.getEast()]]; }
    return null;
  }

  function open(ctx) {
    if (ctx.online && !ctx.online()) {
      ctx.note && ctx.note("Exporting needs a connection: it reads the map's full data from the site.", "oerr");
      return;
    }
    style();
    const prev = document.querySelector(".sx-back");
    if (prev) prev.remove();
    const view = viewOf(ctx);
    const back = document.createElement("div");
    back.className = "sx-back";
    back.innerHTML = `<div class="sx" role="dialog" aria-modal="true" aria-label="Export for Gaia GPS or onX">
      <div class="sx-h"><b>Export for Gaia GPS / onX</b><button class="sx-x" aria-label="Close">×</button></div>
      <div class="sx-q">What</div>
      <div class="sx-seg"><label><input type="radio" name="sx-w" value="map" checked><span>Whole map</span></label>
        <label><input type="radio" name="sx-w" value="view"${view ? "" : " disabled"}><span>Creeks in this view</span></label></div>
      <div class="sx-q">File</div>
      <div class="sx-seg"><label><input type="radio" name="sx-f" value="gpx" checked><span>GPX<small>onX, Gaia GPS</small></span></label>
        <label><input type="radio" name="sx-f" value="kml"><span>KML<small>Gaia GPS, Google Earth</small></span></label></div>
      <div class="sx-q">Creeks with a fish score of at least <select class="sx-min">${[45, 55, 65, 75].map(v =>
        `<option${v === 55 ? " selected" : ""}>${v}</option>`).join("")}</select></div>
      <label class="sx-c"><input type="checkbox" class="sx-falls" checked> Waterfalls and swimming holes</label>
      <label class="sx-c"><input type="checkbox" class="sx-park" checked> Named trailheads, parking and water access</label>
      <button class="sx-go">Make the files</button>
      <div class="sx-st" role="status"></div>
      <div class="sx-out"></div>
      <div class="sx-tip"><b>Gaia GPS:</b> open the file from Files and choose Gaia, or import it at gaiagps.com (up to 1,000 items a
        file). <b>onX:</b> import a GPX in the app; a KML through the onX web map (up to 4 MB a file). Bigger exports come as
        numbered files: import each.</div></div>`;
    document.body.appendChild(back);
    const $ = s => back.querySelector(s);
    const close = () => { back.remove(); document.removeEventListener("keydown", esc); };
    const esc = e => { if (e.key === "Escape") close(); };
    document.addEventListener("keydown", esc);
    $(".sx-x").onclick = close;
    back.addEventListener("click", e => { if (e.target === back) close(); });
    const st = (t, err) => { $(".sx-st").textContent = t || ""; $(".sx-st").className = "sx-st" + (err ? " err" : ""); };
    $(".sx-go").onclick = async () => {
      const go = $(".sx-go"), out = $(".sx-out");
      const scope = back.querySelector("input[name=sx-w]:checked").value;
      const o = {scope, format: back.querySelector("input[name=sx-f]:checked").value, min: +$(".sx-min").value,
                 falls: $(".sx-falls").checked, park: $(".sx-park").checked, view: scope === "view" ? viewOf(ctx) : null};
      go.disabled = true; out.innerHTML = "";
      try {
        const files = await build(ctx, o, t => st(t));
        StreamsExport.last = files;
        const c = files.counts;
        if (!c.creeks && !c.falls && !c.parking) { st("Nothing to export here: no creek scores that high in this view."); return; }
        st(`${c.creeks.toLocaleString("en-US")} creeks, ${c.falls} waterfalls and swimming holes, ${c.parking} trailheads and parking` +
           (files.length > 1 ? `, in ${files.length} files (import each)` : "") + ".");
        files.forEach(f => {
          const row = document.createElement("div");
          row.className = "sx-f";
          const url = URL.createObjectURL(f.blob);
          row.innerHTML = `<span>${xml(f.name)}<br><small>${f.items.toLocaleString("en-US")} items · ${mb(f.bytes)}</small></span>` +
            `<a href="${url}" download="${xml(f.name)}">Download</a>`;
          out.appendChild(row);
        });
        const share = files.map(f => new File([f.blob], f.name, {type: f.type}));
        if (navigator.canShare && navigator.share && navigator.canShare({files: share})) {
          const b = document.createElement("button");
          b.className = "sx-share";
          b.textContent = files.length > 1 ? "Share or save the files" : "Share or save the file";
          b.onclick = () => navigator.share({files: share, title: files[0].name}).catch(() => {});
          out.appendChild(b);
        }
      } catch (e) {
        st(ctx.online && !ctx.online() ? "No connection: exporting reads the map's full data from the site." : "That didn't work: " + (e && e.message || e), true);
      } finally { go.disabled = false; }
    };
  }

  window.StreamsExport = {open, build, last: null};
})();
