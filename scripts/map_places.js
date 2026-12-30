// The places people are sent to: what a card says of a closed place, and the cards of the access sites, trailheads and
// parking lots. 06_map.py (accesssites.py) writes the words; here they are put on the page, and what depends on the day is
// worked out as the card opens: a closure that has ended says nothing, one that comes back each winter says it is in
// force only while it is, and a road closure written as "upcoming" at the build reads as closed, or over, by its dates.
//   lbl.place_rules    a place's rule {t: the sentence, s: whose word, u: its address, d: the day it was read, k: in (closed) / ask / care}
//   lbl.orders         the closed areas and the rules on a creek: the same, with z the day it ends and y [first, last day] of each winter
//   lbl.closed_places  [lat, lon, name, its rule's place in place_rules, a(ccess) / t(railhead) / p(arking)]: a way in that starts there says so
// pages.py puts this file in both pages, before map3d.html's own script; map_shell.js and map_land.js ask it too.
(function () {
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const lbl = D => (D || window.MAP3D || {}).lbl || {};
  const two = n => String(n).padStart(2, "0");
  // the day, "2026-12-30" (window.PLACES_DAY: a test's)
  const today = () => { if (window.PLACES_DAY) return window.PLACES_DAY; const d = new Date(); return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`; };
  // null once it is over; else {r, now}: in force today, or only at another time of the year
  function state(r) {
    if (!r) return null;
    const t = today(), md = t.slice(5);
    if (r.z && t > r.z) return null;
    if (!r.y) return {r, now: true};
    const [a, b] = r.y;
    return {r, now: a <= b ? md >= a && md <= b : md >= a || md <= b};
  }
  // a rule as its card says it: the sentence, and under it whose word it is and when it was read (map3d.html .shut)
  function line(r, off) {
    const src = `Source: ${esc(String(r.s || "").replace(/^the /, "").split(/[,:;]/)[0])}${r.d ? `, read ${esc(r.d)}` : ""}`;
    return `<div class="shut${off ? " off" : r.k === "care" || r.k === "ask" ? " care" : ""}">${esc(r.t)}` +
      (r.u ? `<a href="${esc(r.u)}" target="_blank" rel="noopener" title="${esc(r.s)}">${src} ↗</a>` : r.s ? `<span title="${esc(r.s)}">${src}</span>` : "") + `</div>`;
  }
  // the closed areas and creek rules a feature lies in (its "oc": "0,3")
  const orders = (p, D) => p.oc == null ? [] : String(p.oc).split(",").map(i => state((lbl(D).orders || [])[+i])).filter(Boolean);
  const orderLines = (p, D) => orders(p, D).sort((a, b) => b.now - a.now).map(x => line(x.r, !x.now)).join("");
  // nobody may go in today: no directions there
  const noWay = (p, D) => orders(p, D).some(x => x.now && x.r.k === "in");
  // the closed place a way in starts at, within 200 ft (an access site) or 300 ft: {name, r, hard: its lot or trailhead itself is closed}
  function closedAt(lat, lon, D) {
    let best = null;
    for (const [la, lo, name, ru, k] of lbl(D).closed_places || []) {
      const dy = (la - lat) * 111200, dx = (lo - lon) * 111200 * Math.cos(lat * Math.PI / 180), d = Math.hypot(dx, dy);
      const st = d <= (k === "a" ? 60 : 90) && (!best || d < best.d) ? state((lbl(D).place_rules || [])[ru]) : null;
      if (st) best = {d, name, r: st.r, hard: k !== "a"};
    }
    return best;
  }
  // a rule's words after "X" or "X, where ...": "X is closed: damaged by a storm", but an agency's own sentence as it is ("X: McKenzie Bridge Campground ...")
  const after = (who, t) => /^Closed\b/.test(t) ? `${who} is c${t.slice(1)}` : `${who}: ${t}`;
  const startLine = x => line({...x.r, t: after(/^Closed\b/.test(x.r.t) ? `${x.name}, where the way in starts,` : `${x.name}, where the way in starts`, x.r.t)});

  // ---- the card of an access site, a trailhead or a parking lot ----
  const cap = s => String(s || "").replace(/^./, m => m.toUpperCase());
  const feeText = f => !f ? "" : f === "no" ? "No fee" : f === "yes" ? "A fee or a pass is needed" : f === "donation" ? "Donation asked" : `Fee: ${f}`;
  function facts(p) {
    const cp = p.cap ? (/^\d+$/.test(String(p.cap)) ? `${p.cap} parking spaces` : `Parking: ${p.cap}`) : "";
    return [p.se ? (/^(?:open|closed)/i.test(p.se) ? p.se : `Season: ${p.se}`) : "", p.hr, p.pm, feeText(p.fee), p.k === "access" && p.p && !cp ? "Parking there" : cp].filter(Boolean);
  }
  const ruleOf = (p, D) => p.ru == null ? null : state((lbl(D).place_rules || [])[+p.ru]);
  const kindOf = p => p.k === "access" ? cap(p.t || "fishing access") : p.k === "trailhead" ? "Trailhead" + (p.p ? " with parking" : "") : "Parking";
  function tip(p, D) {
    const st = ruleOf(p, D);
    return `<b>${esc(p.n || kindOf(p))}</b>` + (st ? `<div class="warn">${esc(st.r.t)}</div>` : "") +
      `<div class="dw">${esc(kindOf(p))}${p.w ? " · " + esc(p.w) : ""}</div>` + (p.src ? `<span class="dm">${esc(p.src === "OSM" ? "OpenStreetMap" : p.src)}</span>` : "");
  }
  // whose page a link goes to: the source's, by its address where the source is OpenStreetMap or a list
  function linkName(p) {
    const h = (/^https?:\/\/([^/]+)/.exec(p.u || "") || [])[1] || "";
    return /fs\.usda\.gov|recreation\.gov/.test(h) ? (/recreation\.gov/.test(h) ? "Recreation.gov" : "Forest Service") : p.src && p.src !== "OSM" ? String(p.src).split(", ")[0] : h.replace(/^www\./, "");
  }
  // info: {lngLat}; dir(lat, lon): the map app's address (map_shell.js), ic(name): its icons
  function card(p, info, D, dir, ic) {
    const st = ruleOf(p, D), oc = orders(p, D), shut = st && st.r.k === "in" || oc.some(x => x.now && x.r.k === "in");
    const to = typeof p.pl === "string" ? JSON.parse(p.pl) : p.pl, at = to || [info.lngLat.lat, info.lngLat.lng], name = p.n || kindOf(p);
    const fs = facts(p), src = String(p.src || "").split(", ").map(s => s === "OSM" ? "OpenStreetMap" : s).join(", ");
    return `<div class="pp sh-card place-card"><div class="sh-hd"><div class="sh-hx"><b class="sh-name">${esc(name)}</b><div class="dw">${esc(name === kindOf(p) ? "" : kindOf(p))}${p.w && !name.includes(p.w) ? (name === kindOf(p) ? "" : " · ") + esc(p.w) : ""}</div></div></div>` +
      (st ? line(st.r) : "") + orderLines(p, D) + (p.ow ? `<div class="sh-now place-own">${esc(p.ow)}</div>` : "") +
      (fs.length ? `<ul class="drop-pts">${fs.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : "") +
      (shut ? "" : `<a class="sh-go" target="_blank" rel="noopener" href="${dir(at[0], at[1])}" data-ll="${+at[0]},${+at[1]}">${ic("car")}Directions${to ? " to its parking" : ""}</a>`) +
      `<div class="sh-acts"><button type="button" class="sh-act sh-a-share">${ic("share")}Share</button>` +
      (p.u ? `<a class="sh-act" href="${esc(p.u)}" target="_blank" rel="noopener">${ic("info")}${esc(linkName(p))}</a>` : "") + `</div>` +
      (p.no ? `<div class="fall-note">${esc(p.no)}</div>` : "") + `<div class="dm fall-src">Source: ${esc(src)}</div></div>`;
  }

  // ---- the land's popup at an agency's own site: the parcel's class alone called a state ramp private ----
  // the official places within 330 ft of the tap whose line says they are open to the public
  function officialNear(map, ll) {
    const out = new Map();
    if (!map || !map.getSource) return [];
    for (const [s, o] of [["vt", {sourceLayer: "parking"}], ["pois", {}]]) {
      if (!map.getSource(s)) continue;
      let fs = [];
      try { fs = map.querySourceFeatures(s, o); } catch (e) { fs = []; }
      for (const f of fs) {
        const p = f.properties, c = f.geometry && f.geometry.coordinates;
        if (!c || !p.ow || !/^(?:Public |A site of)/.test(p.ow)) continue;
        const d = Math.hypot((c[1] - ll.lat) * 111200, (c[0] - ll.lng) * 111200 * Math.cos(ll.lat * Math.PI / 180));
        if (d <= 100 && (!out.has(p.n) || d < out.get(p.n).d)) out.set(p.n, {p, d});
      }
    }
    return [...out.values()].sort((a, b) => a.d - b.d);
  }
  function landNote(map, ll, D) {
    return officialNear(map, ll).slice(0, 2).map(({p}) => {
      const st = ruleOf(p, D), shut = st && st.r.k === "in";
      return `<div class="shut ok">${esc(p.n || kindOf(p))} is here: ${esc(shut ? after(kindOf(p).toLowerCase(), st.r.t).replace(" is closed", ", closed") : p.ow[0].toLowerCase() + p.ow.slice(1).replace(/ (?:The land|It lies on).*$/, ""))}</div>`;
    }).join("");
  }

  // ---- a road closure by its dates today, not by what the build called it ----
  const stamp = () => { if (window.PLACES_DAY) return window.PLACES_DAY + " 12:00"; const d = new Date(); return `${today()} ${two(d.getHours())}:${two(d.getMinutes())}`; };
  const short = s => { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(s || ""); return m ? ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][+m[2] - 1] + " " + +m[3] : ""; };
  function closureNow(p) {
    const n = stamp(), dated = s => /^\d{4}-\d\d-\d\d/.test(s || "");
    if (dated(p.end) && p.end < n) return "over";
    if (dated(p.start) && p.start > n) return "ahead";
    return "now";
  }
  const closureWhen = p => ({over: `Over since ${short(p.end)}, by its dates`, ahead: `Planned from ${short(p.start)}${short(p.end) ? " to " + short(p.end) : ""}`, now: "In force" + (short(p.end) ? ` until ${short(p.end)}` : "")})[closureNow(p)];
  // the layer without the closures that are over
  const closureFilter = () => ["any", ["!", ["has", "end"]], ["<", ["length", ["to-string", ["get", "end"]]], 11], [">=", ["to-string", ["get", "end"]], stamp()]];

  window.placeSay = {state, line, orders, orderLines, noWay, closedAt, startLine, card, tip, landNote, officialNear, closureNow, closureWhen, closureFilter, facts, kindOf};
})();
