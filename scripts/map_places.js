// The places people are sent to: what a card says of a closed place, and the cards of the access sites, trailheads and
// parking lots. 06_map.py (accesssites.py) writes the words; here they are put on the page, and what depends on the day is
// worked out as the card opens: a closure that has ended says nothing, one that comes back each winter says it is in
// force only while it is, and a road closure written as "upcoming" at the build reads as closed, or over, by its dates.
//   lbl.place_rules    a place's rule {t: the sentence, s: whose word, u: its address, d: the day it was read, k: in (closed) / ask / care}
//   lbl.orders         the closed areas and the rules on a creek (a feature's "oc") and what a way in depends on ("wn", waysin.py): the same, with z the day it
//                      ends (e: what is said after it) and y [first, last day, first, last day ...] of the stretches of each year it holds
//   lbl.closed_places  [lat, lon, name, its rule's place in place_rules, a(ccess) / t(railhead) / p(arking)]: a way in that starts there says so
// pages.py puts this file in both pages, before map3d.html's own script; map_shell.js and map_land.js ask it too.
(function () {
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const lbl = D => (D || window.MAP3D || {}).lbl || {};
  const two = n => String(n).padStart(2, "0");
  // the day, "2026-12-30" (window.PLACES_DAY: a test's)
  const today = () => { if (window.PLACES_DAY) return window.PLACES_DAY; const d = new Date(); return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`; };
  // null once it is over; else {r, now, to}: in force today (to: the last day of it, "05-01", where it comes and goes by the year), or only at
  // another time of the year
  function state(r) {
    if (!r) return null;
    const t = today(), md = t.slice(5);
    if (r.z && t > r.z) return r.e ? {r: Object.assign({}, r, {t: r.e}), now: false} : null;      // (e: what is left to say of a day that was only planned)
    if (!r.y) return {r, now: true};
    // y: a first and a last day for each stretch of the year it holds
    for (let i = 0; i < r.y.length; i += 2) { const a = r.y[i], b = r.y[i + 1]; if (a <= b ? md >= a && md <= b : md >= a || md <= b) return {r, now: true, to: b}; }
    return {r, now: false};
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
  // what the way in depends on today (its "wn", waysin.py: a closed road on the drive, the season of the road it starts from, a closed area it crosses):
  // in force first, grey what is another season's
  const ways = (p, D) => p.wn == null ? [] : String(p.wn).split(",").map(i => state((lbl(D).orders || [])[+i])).filter(Boolean);
  const wayLines = (p, D) => ways(p, D)
    .sort((a, b) => b.now - a.now).map(x => line(x.r, !x.now).replace('class="shut', 'class="way shut')).join("");
  // ... and the roads on it that are closed to cars, private ones and gates: the access line's own words after its steps
  const wayRoads = t => String(t || "").split(" · ").filter(x => /^(?:Closed|Gate|[\d.,]+ (?:mi|ft) of the way)/.test(x)).map(x => `<div class="way-note">${esc(x)}</div>`).join("");
  // the permit, pass or fee the land on the creek's banks asks for (its "pm", creekfacts.py: places in lbl.permits, [words, whose, page, day read]):
  // each in the agency's own terms; a creek without one says nothing (that isn't "none needed")
  const permitsOf = (p, D) => String(p.pm ?? "").split(",").filter(Boolean).map(i => (lbl(D).permits || [])[+i]).filter(Boolean);
  function permits(p, D) {
    const said = permitsOf(p, D);
    return said.length ? `<div class="sh-permit"><b>Permit or pass</b>` + said.map(([t, s, u, d]) => `<div>${brief(t, p.n)} ` +
      `<a href="${esc(u)}" target="_blank" rel="noopener" title="${esc(s)}">${esc(String(s).split(",")[0])}${d ? `, read ${esc(day(d))}` : ""} ↗</a></div>`).join("") + `</div>` : "";
  }
  // the first sentence, and what follows it (who needs none, and where) a tap away: a card has little room. Open where it names this very creek
  function brief(t, name) {
    const m = t.length > 140 ? /^(.{30,}?\.) (?=[A-Z])/.exec(t) : null, end = x => esc(x) + (/[.!?]$/.test(x) ? "" : ".");
    return m ? `${esc(m[1])} <details${name && t.slice(m[0].length).includes(name) ? " open" : ""}><summary>Exceptions</summary>${end(t.slice(m[0].length))}</details>` : end(t);
  }
  const day = d => { const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(d); return m ? `${"Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[+m[2] - 1]} ${+m[3]}, ${m[1]}` : d; };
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
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const short = s => { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(s || ""); return m ? MON[+m[2] - 1] + " " + +m[3] + (m[1] === today().slice(0, 4) || +m[1] === +today().slice(0, 4) + 1 && +m[2] < 7 ? "" : ", " + m[1]) : ""; };
  function closureNow(p) {
    const n = stamp(), dated = s => /^\d{4}-\d\d-\d\d/.test(s || "");
    if (dated(p.end) && p.end < n) return "over";
    if (dated(p.start) && p.start > n) return "ahead";
    return "now";
  }
  // read: the day its list was read (06_map.py); a closure without an end is said of that day, not of today, and one whose end was a guess (est)
  // "was to end" once that day is past
  function closureWhen(p) {
    const a = short(p.start), b = short(p.end), read = short(p.read) || p.read, now = closureNow(p), part = !/^full closure$/.test(p.severity || "full closure");
    if (now === "over") return +p.est ? `Was to end ${b}${read ? `; still on the list read ${read}` : ""}. Look it up before you go.` : `Over since ${b}, by its dates`;
    if (now === "ahead") return `Planned from ${a}${b ? " to " + b : ""}`;
    if (+p.wx) return `Closed for weather when read, ${read}. Look it up before you go.`;
    const end = b ? `, until ${b}${+p.est ? " as planned" : ""}` : "";
    if (!a) return (read ? `${part ? "So" : "Closed"} when its list was read, ${read}` : "On the list of closures") + (end || ", no end given");
    return (part ? "Since " : "Closed since ") + a + (end || (read ? `; still so on ${read}, no end given` : ", no end given"));
  }
  // what is shown: not a job or an event that is over; a closure that "was to end" stays, pale, until its list is read again
  const over = () => ["all", ["has", "end"], [">", ["length", ["to-string", ["get", "end"]]], 9], ["<", ["to-string", ["get", "end"]], stamp()]];
  const closureFilter = () => ["any", ["!", over()], ["==", ["to-number", ["get", "est"], 0], 1]];
  const closureOpacity = () => ["case", over(), 0.35, 0.85];
  // the card of a road closure: what is closed, since when and until when, the whole of it where the map's edge cuts it, why, whose word it is
  function closureCard(p) {
    const ends = [p.from, p.to].map(x => String(x || "").trim()).filter(Boolean), mi = +p.mi;
    const what = {"full closure": "Closed to all traffic", "full closure (one direction)": "Closed in one direction", "lane / one-way": "Open, with a lane closed or one-way traffic",
                  "phased closure": "Closed in stages as the work goes on", "trail closure": "Trail closed", "ramp / rest area closed": "A ramp or rest area closed, the road open"}[p.severity] || p.severity;
    const len = mi >= 0.3 ? `${mi < 10 ? mi.toFixed(1) : Math.round(mi)} mi${+p.cut ? " in all; the map shows the part inside its edge" : ""}` : "";
    return `<div class="pp"><b>${esc(p.road || "Unnamed road")}</b><div class="${/^full/.test(p.severity) ? "warn" : "dw"}">${esc(what)}</div>` +
      `<div><b>${esc(closureWhen(p))}</b></div>` + (ends.length ? `<div>${ends.length > 1 ? esc(ends[0]) + " to " + esc(ends[1]) : esc(ends[0])}</div>` : "") + (len ? `<div>${len}</div>` : "") +
      (p.reason ? `<div>${esc(p.reason)}</div>` : "") + (p.times ? `<div class="dm">The map's drive and walk times: ${esc(p.times)}</div>` : "") +
      `<div class="dm">Source: ${p.u ? `<a href="${esc(p.u)}" target="_blank" rel="noopener">${esc(p.source || "")} ↗</a>` : esc(p.source || "")}${p.read ? `, read ${esc(short(p.read) || p.read)}` : ""}</div></div>`;
  }
  // a tap inside a fire's closure area
  const areaCard = p => `<div class="pp"><b>Closed after a fire</b><div class="warn">Nobody may go in: the Eaton Fire closure area</div>` +
    `<div class="dm">Closed by ${esc(p.Agency || "the agency")}${p.Closure_Date ? `, ${esc(p.Closure_Date)}` : ""}. Source: <a href="https://trails.lacounty.gov/" target="_blank" rel="noopener">LA County Parks' map of the closures ↗</a></div></div>`;

  // under the layer's switch: what the lists say and the map can't draw. An empty road on the map is no promise that it is open
  function closuresLeft(o, day) {
    if (!o) return "";
    const n = (o.unplaced || []).length;
    return `<div class="sh-left">` + (o.flat ? `Left out on purpose: ${o.flat} closure${o.flat > 1 ? "s" : ""} in flat country, away from the hills. ` : "") +
      ((o.unread || []).length ? `Not read${day ? " on " + esc(day) : ""}: ${o.unread.map(esc).join(", ")}; anything drawn from ${o.unread.length > 1 ? "them" : "it"} is older. ` : "") +
      (n ? `<details><summary>${n} more on the lists, no place found for ${n > 1 ? "them" : "it"} on this map (some lie past its edge)</summary><ul>${o.unplaced.map(t => `<li>${esc(t)}</li>`).join("")}</ul></details>` : "") + `</div>`;
  }

  // a road's card, its first lines: t what it takes to get up it (word: the road layer's own, "Graded dirt: car OK when dry"). A private road
  // says whose it is first, then what it is made of (more), and nothing that reads as "drive in"; told: the list's note (ln) is said by that
  function road(p, word) {
    const note = p.ln || "", bike = p.c === "bike", mine = p.pv === 1;
    if (p.pv && bike) return {t: mine ? "Closed to cars, private" : "Closed to cars, no bikes by its keeper's list"};
    if (p.c === "closed" || !(mine || /\bprivate road\b/i.test(note))) return {t: word};
    return {t: note ? note[0].toUpperCase() + note.slice(1) : "Private road", told: !!note,
      more: (bike ? "Closed to cars" : word.split(":")[0]) + (mine ? " · ask its owner before you use it" : "")};
  }

  window.placeSay = {permits, permitsOf, ways, road, closuresLeft, state, line, orders, orderLines, wayLines, wayRoads, closureOpacity, closureCard, areaCard, noWay, closedAt, startLine, card, tip, landNote, officialNear, closureNow, closureWhen, closureFilter, facts, kindOf};
})();
