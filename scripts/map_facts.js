// Names, stream type and fish history (the user, 2026-12-28): what facts.js holds (12b_facts.py), on the map, on a creek's
// card and in the search. pages.py puts this file in the pages of a map that has a facts.js; a map without one is as it was.
//   the map    the river sections the states' fish agencies name themselves, written at their middle (from zoom SEC_Z)
//   the card   the section or the agency's other name for the creek with where it runs; the stream type with what says so, in
//              one line; "Fish history": the stockings and the surveys by year and species, each with its source
//   the search the agencies' names (map_search.js adds entries() to its own)
// None of it is in a score. Called by map3d.html (init), map_shell.js (card) and map_search.js (entries).
window.streamFacts = (function () {
  "use strict";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const SEC_Z = 10.3, NEAR_MI = 2, ROWS = 5;
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  let O = null, F = null, loading = null, creekOf = null, linesOf = null, namesOf = null, damOf = null;

  const unpack = s => { let a = 0; return s ? s.split(",").map(x => a += +x) : []; };
  // facts.js once; one made for another build of the map (its reaches' count) is passed over
  function load() {
    if (!loading) loading = StreamsLoad.script("facts.js").then(() => {
      const f = window.STREAM_FACTS, t = (O && O.D.tiles) || {};
      if (!f || f.v !== 1 || (t.n0 && f.n !== t.n0)) throw new Error("facts.js is another map's");
      creekOf = new Map(); linesOf = new Map(); namesOf = new Map(); damOf = new Map();
      const put = (m, k, v) => { const a = m.get(k); if (a) a.push(v); else m.set(k, [v]); };
      f.creeks.forEach((c, k) => unpack(c.i).forEach(i => creekOf.set(i, k)));
      f.stock.forEach((c, k) => unpack(c.i).forEach(i => put(linesOf, i, k)));
      f.names.forEach(n => { n.ids = unpack(n.i); n.ids.forEach(i => put(namesOf, i, n)); });
      f.type.di.forEach((s, k) => unpack(s).forEach(i => damOf.set(i, f.type.d[k])));
      F = f;
    }).catch(e => { loading = null; throw e; });
    return loading;
  }

  // ---- the names on the map ----
  function labels(map) {
    if (!F || map.getSource("facts-names")) return;
    map.addSource("facts-names", {type: "geojson", data: {type: "FeatureCollection", features: F.names.filter(n => n.k === "s").map(n => (
      {type: "Feature", geometry: {type: "Point", coordinates: n.p}, properties: {t: n.n, z: n.ids.length}}))}});
    map.addLayer({id: "facts-names", type: "symbol", source: "facts-names", minzoom: SEC_Z,
      layout: {"text-field": ["get", "t"], "text-font": ["Noto Sans Medium"], "text-size": ["interpolate", ["linear"], ["zoom"], 10, 10.5, 14, 13],
               "text-max-width": 9, "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 0.7, "text-justify": "auto",
               "text-padding": 4, "symbol-sort-key": ["-", 0, ["get", "z"]]},
      paint: {"text-color": "#0b4f8a", "text-halo-color": "#fff", "text-halo-width": 1.8}});
    // they go with the streams they name
    const vis = () => {
      const v = map.getLayer("streams") && map.getLayoutProperty("streams", "visibility") === "none" ? "none" : "visible";
      if ((map.getLayoutProperty("facts-names", "visibility") || "visible") !== v) map.setLayoutProperty("facts-names", "visibility", v);
    };
    vis();
    map.on("idle", vis);
  }
  function init(o) {
    O = o;
    const map = o.map, st = document.createElement("style");
    st.textContent = `.sf-name{color:#0b4f8a;font-size:13px;font-weight:600;margin-top:1px}
.sf-type{margin-top:9px;color:#343a40}.sf-type.no{color:#6c757d;font-size:13px}
.sf-h{font-weight:600;margin:9px 0 2px}.sf-h:first-child{margin-top:0}.sf-n{color:#6c757d;font-size:12.5px;margin:3px 0 0}
.sh-card .sh-sec table.sf-t{width:100%;border-collapse:collapse}.sh-card .sh-sec .sf-t td{padding:3px 8px 3px 0;vertical-align:top;border-top:1px solid #f1f3f5}
.sf-t td:first-child{white-space:nowrap;font-weight:600;width:1%}.sf-t small{color:#6c757d;font-size:12.5px}
.sf-m{border:0;background:none;color:#1864ab;font:600 13px system-ui,sans-serif;padding:9px 12px 9px 0;min-height:36px;cursor:pointer}`;
    document.head.appendChild(st);
    const want = () => { if (map.getZoom() >= SEC_Z - 0.5) { map.off("moveend", want); load().then(() => labels(map)).catch(() => {}); } };
    map.on("moveend", want);
    want();
  }

  // ---- the card ----
  const trim = v => String(+(+v).toFixed(v < 10 ? 1 : 0));
  const num = c => c === 126 ? null : c >= 192 ? c - 107 : c - 40 - (c > 92 ? 1 : 0);          // (12b_facts.py letters)
  const pct = i => num(F.type.l.charCodeAt(i));
  const fall = i => { const v = num(F.type.g.charCodeAt(i)); return v === null ? null : v * v / 100 * 52.8; };   // ft a mile
  // the stream type and what says so, in one line
  function typeLine(i) {
    const T = F.type, t = T.t[i], w = T.w[i], l = pct(i), ft = fall(i), s = T.s[i], dam = damOf.get(i), m = (T.m || {})[i];
    if (!t || t === " ") return "";
    // (the springs' middle flow, and the least and most they were found to give; the creek's low flow is the one its flow row tells)
    const spr = s ? (s[1] === 1 ? "a measured spring gives" : `${s[1]} measured springs give`) + ` about ${trim(s[0])} cfs ` +
      (s.length > 3 ? `(${trim(s[3])} to ${trim(s[4])} when measured)` : s[1] === 1 ? "(measured once)" : "(each measured once)") +
      // (a creek's low flow under what its springs give at their least is the flow model's, which knows nothing of springs)
      (s[2] < (s.length > 3 ? 0.9 * s[3] : 0.5 * s[0]) ? `; the estimate of its late-summer flow (${s[2] < 0.1 ? "under 0.1" : trim(s[2])} cfs) leaves ${s[1] === 1 ? "it" : "them"} out`
        : `; the creek runs about ${trim(s[2])} cfs in late summer`) : "";
    const K = {T: "Tailwater", S: "Spring creek", L: "Limestone stream", F: "Freestone stream"}, up = t.toUpperCase();
    if (K[up]) {
      const name = up === t ? K[up] : "Probably a " + K[up].toLowerCase();
      const why = up === "T" ? `below the dam of ${esc(dam || "a reservoir")}` + (m != null ? `, measures about ${m} °F in summer` : "")
        : w === "y" ? `its water stays steady, only about ${m} °F between summer and winter` + (s ? `; ${spr}` : "") : up === "S" ? spr
        : w === "a" ? `hard water measured on this creek (alkalinity about ${m} mg/L)` + (l > 0 ? `, ${l}% of its watershed is limestone or dolomite` : "")
        : w === "r" ? `soft water measured on this creek (alkalinity about ${m} mg/L)`
        : up === "L" ? `${l}% of its watershed is limestone or dolomite`
        : `${l > 0 ? l + "%" : "no"} limestone in its watershed, drops ${ft >= 100 ? Math.round(ft / 10) * 10 : Math.round(ft)} ft a mile`;
      return `<div class="sf-type"><b>${name}</b>: ${why}.</div>`;
    }
    if (w === "h") return `<div class="sf-type"><b>Not a cold tailwater</b>: below the dam of ${esc(dam || "a reservoir")}, but it measures about ${m} °F in summer.</div>`;
    const why = {b: `below the dam of ${esc(dam || "a reservoir")}, no known trout tailwater`,
                 e: `${l}% limestone in its watershed, but its water measures soft (alkalinity about ${m} mg/L)`, n: "no rock map here",
                 o: "part of its watershed is off this map", m: `${l}% limestone in its watershed, between a freestone and a limestone stream`,
                 w: "slow water with little limestone"}[w];
    return `<div class="sf-type no">Stream type not known: ${why || "too little to go on"}.</div>`;
  }
  const src = k => { const s = F.src[k] || ["", null]; return s[1] ? `<a href="${esc(s[1])}" target="_blank" rel="noopener">${esc(s[0])}</a>` : esc(s[0]); };
  const srcName = k => esc((F.src[k] || [""])[0]);
  const list = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
  const KIND = / trout$/;
  // "brook, brown and rainbow trout"
  function fish(codes) {
    const n = codes.map(c => F.sp[c]).sort(), tr = n.filter(x => KIND.test(x)).map(x => x.replace(KIND, "")), ot = n.filter(x => !KIND.test(x));
    return esc(list((tr.length ? [list(tr) + " trout"] : []).concat(tr.length || n.length > 1 ? ot.filter(x => x !== "trout") : ot.map(x => x === "trout" ? "trout, kind not given" : x))));
  }
  function months(mask) {              // Jan–May, Oct
    const on = MON.map((_, k) => mask >> k & 1), out = [];
    for (let k = 0; k < 12; k++) if (on[k]) { let e = k; while (e < 11 && on[e + 1]) e++; out.push(e > k ? `${MON[k]}–${MON[e]}` : MON[k]); k = e; }
    return out.join(", ");
  }
  const table = rows => `<table class="sf-t">${rows.map((r, k) => `<tr${k >= ROWS ? " hidden" : ""}><td>${r[0]}</td><td>${r[1]}</td></tr>`).join("")}</table>` +
    (rows.length > ROWS ? `<button type="button" class="sf-m">Show all ${rows.length}</button>` : "");
  const miles = (a, b) => { const x = (a[0] - b[0]) * Math.cos(a[1] * Math.PI / 180) * 69.17, y = (a[1] - b[1]) * 69.0; return Math.hypot(x, y); };
  const mi = d => d < 0.15 ? "here" : d < 10 ? d.toFixed(1) + " mi away" : Math.round(d) + " mi away";
  const span = ys => { const a = Math.min(...ys), b = Math.max(...ys); return a === b ? `${a}` : `${a}–${b}`; };
  function history(i, at) {
    const c = F.creeks[creekOf.get(i)];
    if (!c) return null;
    let h = "", v = [];
    const here = linesOf.get(i) || [], other = c.s.filter(k => !here.includes(k));
    here.forEach(k => {
      const L = F.stock[k];
      h += `<div class="sf-h">Stocked: ${esc(L.w)}${L.d ? " · delayed harvest" : ""}</div>` + table(L.y.map(y => [y[0],
        `${y[1]} ${y[1] === 1 ? "day" : "days"}, ${months(y[2])}` + (y[4] ? ` · ${y[4].toLocaleString("en-US")} fish` : "") + (y[3].length ? ` · ${fish(y[3])}` : "")]));
      const [Y, M] = String(F.since[L.s]).split("-"), sp = L.y.some(y => y[3].length), n = L.y.some(y => y[4]);
      h += `<div class="sf-n">${src(L.s)}'s stocking list. It starts in ${M ? MON[+M - 1] + " " : ""}${Y}${sp && n ? "" : ` and gives no ${sp ? "" : "kinds"}${sp || n ? "" : " or "}${n ? "" : "numbers"} of fish`}.</div>`;
    });
    if (here.length) v.push("stocked");
    if (other.length) h += `<div class="sf-h">Stocked elsewhere on this creek</div>` + other.slice(0, 6).map(k => { const L = F.stock[k];
      return `<div>${esc(L.w)}: ${span(L.y.map(y => y[0]))} <span class="sf-n">(${srcName(L.s)})</span></div>`; }).join("");
    if (c.v.length) {
      const S = c.v.map(s => ({d: miles(at, s), h: s[2]})).sort((a, b) => a.d - b.d);
      let near = S.filter(s => s.d <= NEAR_MI);
      const far = near.length ? S.filter(s => s.d > NEAR_MI) : S.slice(1);
      const title = near.length ? `Surveys within ${NEAR_MI} miles on this creek` : "Nearest survey on this creek";
      if (!near.length) near = S.slice(0, 1);
      // a line a year: its species together, the most brook trout counted in one place, who looked, how near
      const by = new Map();
      near.forEach(s => s.h.forEach(y => {
        const r = by.get(y[0]) || {sp: new Set(), who: new Set(), n: null, d: s.d, k: 0};
        y[2].forEach(c => r.sp.add(c)); y[1].forEach(w => r.who.add(w));
        if (y[3] != null) r.n = Math.max(r.n || 0, y[3]);
        r.k++;
        by.set(y[0], r);
      }));
      const rows = [...by].sort((a, b) => b[0] - a[0]).map(([y, r]) => [y, `${r.sp.size ? fish([...r.sp]) : r.n === 0 ? "no brook trout found" : "no trout found"}` +
        `${r.n ? ` (${r.k > 1 ? "up to " : ""}${r.n} brook trout counted)` : ""} <small>· ${[...r.who].map(srcName).join(", ")} · ${r.k > 1 ? `${r.k} places, ` : ""}${mi(r.d)}</small>`]);
      h += `<div class="sf-h">${title}</div>` + table(rows.map(r => [r[0] || "no year", r[1]]));
      const fy = far.flatMap(s => s.h.map(y => y[0])).filter(Boolean), fs = [...new Set(far.flatMap(s => s.h.flatMap(y => y[2])))].sort();
      if (far.length) h += `<div class="sf-n">${far.length} more ${far.length === 1 ? "place" : "places"} surveyed on this creek${fy.length ? `, ${span(fy)}` : ""}${fs.length ? `: ${fish(fs)}` : ""}.</div>`;
      const ys = S.flatMap(s => s.h.map(y => y[0])).filter(Boolean);
      v.push(ys.length ? `surveys ${span(ys)}` : "surveyed");
    }
    if (!v.length && other.length) v.push("stocked elsewhere");
    return h ? {h, v: v.join(", ")} : null;
  }
  // the surveys on this creek within 3 miles of the stretch (11_context.py's distance for a survey), in the words of measuredwords.py: [the few beside the section's
  // name, the row's first words, those under the creek's name], or null. The newest that found trout, and a later one that
  // found none. (The trout records leave out what an agency's list gives without calling it a survey: Virginia DWR's
  // records of brown trout in Mossy Creek, West Virginia DNR's without a year. The card tells of them in its fish history,
  // so it can't say there is no survey.)
  function surveyed(i, at) {
    const c = F.creeks[creekOf.get(i)];
    if (!c || !c.v.length) return null;
    const R = c.v.flatMap(s => s[2].map(y => ({d: miles(at, s), y: y[0], sp: y[2], w: y[1]}))).filter(r => r.d <= 3);
    const top = a => a.sort((p, q) => q.y - p.y || p.d - q.d)[0], got = top(R.filter(r => r.sp.length)), no = top(R.filter(r => !r.sp.length));
    if (!got && !no) return null;
    const far = r => (r.d < 0.15 ? " " : ", ") + mi(r.d), late = got && no && got.y && no.y > got.y, m = got || no;
    const kind = got ? fish(got.sp).replace(", kind not given", "") : "no trout", yr = m.y ? ` in ${m.y}` : "";
    const said = `a survey${m.y ? "" : " (year not given)"} found ${kind}${yr}${far(m)}` + (late ? `; a later one found none in ${no.y}` : "");
    return [`measured, ${got ? "found" : "none found"}${late ? ` ${got.y}, none ${no.y}` : m.y ? ` ${m.y}` : ""}`, `measured on this creek: ${said} (${m.w.map(srcName).join(", ")})`, said];
  }
  // ... in place of "no survey" on the card
  function noSurvey(pp, i, at) {
    const sec = [...pp.querySelectorAll("details.sh-sec")].find(d => d.firstChild.firstChild && d.firstChild.firstChild.data === "Trout"), v = sec && sec.querySelector("summary .v");
    if (!v || !/no survey/.test(v.textContent)) return;
    const s = surveyed(i, at);
    if (!s) return;
    v.innerHTML = s[0];
    const td = [...sec.querySelectorAll("tr")].map(r => r.cells).filter(c => c.length > 1 && c[0].textContent.trim() === "Trout").map(c => c[1])[0];
    if (td) td.innerHTML = td.innerHTML.replace(/estimated from [^·<]*/, `${s[1]} `);
    const k = pp.querySelector(".sh-know b");
    if (k) k.innerHTML = k.innerHTML.replace(/^No survey here yet \(many creeks have none\)/, s[2].replace(/^a/, "A")).replace(/no survey (?:here )?yet/, s[2]);
  }
  const RULES = {SR: "Special regulations", DH: "Delayed harvest", YTH: "Youth only", CR: "Catch and release"};
  // an agency's place in a sentence: "base of Elkhorn Dam" is "the base of Elkhorn Dam"
  const the = t => (/^[a-z]/.test(t) && !/^(?:an?|its|about|one|just|low) /.test(t) ? "the " : "") + esc(t);
  function nameRows(ns, i) {
    return ns.map(n => {
      const rows = [], h = (n.h || []).find(x => x[0] === i);
      if (n.a || n.b) rows.push(["Where", (/^inside /.test(n.a || "") ? "The part " + esc(n.a).replace(/^inside (?!the )/, "inside the ") : n.b === "upstream" ? `Upstream from ${the(n.a)}` : `${n.a ? "From " + the(n.a) : ""}${n.b ? " to " + the(n.b) : ""}`) +
        (n.m ? `, ${/^about/.test(n.m) ? "" : "about "}${esc(n.m)}` : "")]);
      else if (n.l) rows.push(["Length", `about ${n.l} miles, as ${srcName(n.s)} draws it`]);
      // the agency's words and its own line don't always agree (Buffalo Creek: 2.9 miles in words, a line of 2.1)
      const said = n.m && parseFloat(n.m.replace(/^\D+/, ""));
      if (said && n.l && !(n.l / said > 0.8 && n.l / said < 1.27)) rows.push(["Drawn", `about ${n.l} miles: ${srcName(n.s)}'s own line does not match its words, so check the signs`]);
      // this reach runs on past the stretch's end: its rules may not hold on all of it
      if (h) rows.push(["Here", `<b>only part of this piece of creek is in it</b>: about ${h[1]} of its ${h[2]} miles. Check the signs`]);
      if (n.c) rows.push(["In", esc(n.c)]);
      if (RULES[n.e]) rows.push(["Rules", RULES[n.e]]);
      rows.push(["Named by", `<a href="${esc(n.u)}" target="_blank" rel="noopener">${srcName(n.s)}</a>`]);
      return `<div class="sf-h">${esc(n.n)}</div><table class="sf-t">${rows.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td></tr>`).join("")}</table>`;
    }).join("");
  }
  function fold(title, v, html) {
    const d = document.createElement("details");
    d.className = "sh-sec sf-sec";
    d.innerHTML = `<summary>${title}<span class="v">${v}</span></summary><div>${html}</div>`;
    d.addEventListener("click", ev => {
      const b = ev.target.closest(".sf-m");
      if (b) { b.previousElementSibling.querySelectorAll("tr[hidden]").forEach(r => { r.hidden = false; }); b.remove(); }
    });
    return d;
  }
  // el: the popup, its card already made (map_shell.js); p, info: the reach's properties and { fid, lngLat }
  function card(el, p, info) {
    const pp = el.querySelector(".sh-card"), i = info && info.fid;
    if (!pp || i == null) return;
    load().then(() => {
      if (!pp.isConnected || pp.querySelector(".sf-sec,.sf-type,.sf-name") || i >= F.n) return;
      const ns = namesOf.get(i) || [], sec = ns.filter(n => n.k === "s"), oth = ns.filter(n => n.k === "o"), hx = pp.querySelector(".sh-hx");
      const where = hx && hx.querySelector(".dw"), nm = hx && hx.querySelector(".sh-name");
      const line = sec.map(n => ((n.h || []).some(x => x[0] === i) ? "Partly " : "") + n.n).concat(oth.map(n => `${(F.src[n.s] || [""])[0]}: ${n.n}`));
      if (line.length && nm) nm.insertAdjacentHTML("afterend", `<div class="sf-name">${line.map(esc).join("<br>")}</div>`);
      const t = typeLine(i), acts = pp.querySelector(".sh-now") || pp.querySelector(".sh-hd");
      if (t && acts) acts.insertAdjacentHTML("afterend", t);
      const ll = info.lngLat, at = p.x != null ? [+p.x, +p.y] : [ll.lng, ll.lat], h = history(i, at);
      const all = [...pp.querySelectorAll("details.sh-sec")], last = all[all.length - 1];
      const add = d => last ? last.parentNode.insertBefore(d, last.nextSibling) : pp.appendChild(d);
      if (h) { noSurvey(pp, i, at); add(fold("Fish history", h.v, h.h)); }
      if (sec.length) add(fold("River section", esc(sec.length === 1 ? (/\((.*)\)$/.exec(sec[0].n) || ["", ""])[1] : `${sec.length} names`), nameRows(sec, i)));
    }).catch(() => {});
  }

  // ---- the search: [kind, name, detail, lon, lat, extent, reach, first zoom, its reaches] ----
  function entries() {
    return load().then(() => F.names.map(n => ["s", n.n, (n.k === "s" ? "river section" : n.k === "o" ? `${n.r} on this map` : "creek") +
      `${n.c ? " · " + n.c : ""} · named by ${(F.src[n.s] || [""])[0]}`, n.p[0], n.p[1], n.q, n.j, n.z, n.ids]));
  }
  return {init, card, entries, load, _type: typeLine, _history: history};
})();
