// Who owns the private land at a tap away from the water (the user, 2026-12-30: owners' names "looked up away from the water too. Name only"). The
// parcels beside the streams and lakes come with the map (11d_parcels.py); for the rest of the private land a tap asks the county's or state's own
// public service once, for that one spot and the owner's name alone: no address, phone or e-mail is asked for, and nothing is kept. The services are those
// of scripts/parcel_sources.csv, whose terms allow it (parcelsrc.page_table: window.OWNER_SRC, put before this file by pages.py). Without a
// service, a connection or an answer the card stays as it is: the link to the county's own record. A creek's and a lake's card never ask.
(function () {
  const T = window.OWNER_SRC || {}, WAIT = 9000;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const norm = c => String(c || "").trim().replace(/\s+/g, " ").toLowerCase();
  // the service for a county as the land layer names it ("Bath County, VA"), or null
  function source(county) {
    const n = norm(county), st = n.slice(-2).toUpperCase();
    const i = !T.s ? null : (T.c || {})[n] ?? ((T.no || []).includes(n) ? null : (T.all || {})[st]);
    if (i == null) return null;
    const [name, publisher, licence, terms, url, where, own, co, table, join, withheld] = T.s[i];
    return {name, publisher, licence, terms, url, where, own, co, table, join, withheld};
  }
  // ---- a name as the record has it, cleaned by parcelsrc.py's own rules (its patterns come with the table) ----
  const RX = (T.mail || []).map(p => new RegExp(p, "i")), HELD = new RegExp(T.held || "^$", "i"), UP = new Set(T.up || []);
  const strip = (s, set) => { let a = 0, b = s.length; while (a < b && set.includes(s[a])) a++; while (b > a && set.includes(s[b - 1])) b--; return s.slice(a, b); };
  const unmail = s => strip(RX.reduce((n, rx) => n.replace(rx, ""), s), " ,;&-");
  function pretty(s) {
    const n = strip(String(s).split(/\s+/).filter(Boolean).join(" "), " ,;");
    if (!n || n.toUpperCase() !== n || !/[A-Z]/.test(n)) return n;
    return n.split(" ").map(w => {
      const core = w.replace(/[^A-Za-z]/g, "");
      if (UP.has(core.toUpperCase()) || (core.length > 1 && !/[AEIOUY]/.test(core.toUpperCase()))) return w;
      w = /^\d/.test(w) ? w.toLowerCase() : w[0].toUpperCase() + w.slice(1).toLowerCase();
      return w.replace(/^(Mc)([a-z])/, (_, a, b) => a + b.toUpperCase()).replace(/(['-])([a-z])/g, (_, a, b) => a + b.toUpperCase());
    }).join(" ");
  }
  const fields = (...t) => [...new Set(t.flatMap(x => [...String(x || "").matchAll(/\{([^}]+)\}/g)].map(m => m[1])))].sort();
  function fill(tpl, at) {
    const low = {};
    for (const k in at) low[k.toLowerCase()] = at[k];
    return String(tpl || "").replace(/\{([^}]+)\}/g, (_, k) => { const v = low[k.toLowerCase()]; return v ? String(v).trim() : ""; }).split(/\s+/).filter(Boolean).join(" ");
  }
  // the owner's name; "" where the law withholds it; null where the record gives none (or only a mailing address)
  function owner(q, at) {
    let o = fill(q.own, at), co = fill(q.co, at);
    if (!o) return null;
    if (HELD.test(o) || String(q.withheld || "").split(";").some(w => w.trim() && w.trim().toLowerCase() === o.toLowerCase())) return "";
    o = unmail(o).replace(/\s*(&|\band)\s*$/i, "");
    co = unmail(co).replace(/^\s*(&|and\b)\s*/i, "");
    return !o ? null : pretty(o) + (co && !o.toLowerCase().includes(co.toLowerCase()) ? " & " + pretty(co) : "");
  }
  // ---- the question ----
  async function get(url, q, signal) {
    // (the page says nothing of itself or of who asks, and the answer goes into no store)
    const r = await fetch(url + "/query?" + new URLSearchParams({...q, returnGeometry: "false", f: "json"}), {signal, cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer"});
    if (!r.ok) throw new Error("answer " + r.status);
    const j = await r.json();
    if (!j || j.error || !j.features) throw new Error("no record");
    return j.features.map(f => f.attributes || {});
  }
  const at = (row, f) => { const k = Object.keys(row).find(x => x.toLowerCase() === f.toLowerCase()); return k == null ? null : row[k]; };
  // the names of the owners at a spot (one, or a few where parcels lie over each other), [] where the record has none
  async function ask(q, lat, lon) {
    const stop = new AbortController(), t = setTimeout(() => stop.abort(), WAIT);
    try {
      const [pf, rest] = q.table ? q.join.split("=") : [], own = fields(q.own, q.co);
      let rows = await get(q.url, {where: q.where || "1=1", geometry: JSON.stringify({x: +lon.toFixed(6), y: +lat.toFixed(6)}), geometryType: "esriGeometryPoint",
        inSR: "4326", spatialRel: "esriSpatialRelIntersects", outFields: q.table ? pf : own.join(",")}, stop.signal);
      if (q.table) {          // the parcel's number, then its owner in the county's table
        const [tf, how] = rest.split("~"), keys = [...new Set(rows.map(r => at(r, pf)).filter(v => v != null && String(v).trim() !== ""))].slice(0, 5)
          .map(v => how === "num" ? (Number.isFinite(+v) ? String(Math.trunc(+v)) : "") : "'" + String(v).trim().replace(/'/g, "''") + "'").filter(Boolean);
        rows = keys.length ? await get(q.table, {where: `${tf} IN (${keys.join(",")})`, outFields: own.join(",")}, stop.signal) : [];
      }
      return [...new Set(rows.map(r => owner(q, r)).filter(n => n !== null))];
    } finally { clearTimeout(t); }
  }
  // ---- the card (map_land.js marks its row: tr.own-ask with data-q "county|lat|lon", the link to the record as it stands without a name) ----
  // a public body by the plainest forms of its name (publicowner.py knows more, of the parcels that come with the map)
  const PUBLIC = /^(?:the )?(?:county|city|town|township|borough|state|commonwealth) of\b|^united states\b|^u\.? ?s\.? ?a\.?$|\b(?:school board|board of (?:supervisors|education)|forest service|park service|department of (?:transportation|forestry|conservation|wildlife|natural))\b/i;
  const say = names => (names.length > 3 ? `${names.length} owners at this spot<div class="dm">The county's record names them</div>` :
    names.map(n => n ? esc(n) : `<span class="dm">Withheld by law at the owner's request</span>`).join("<br>")) +
    (names.length === 1 && PUBLIC.test(names[0]) ? `<div class="dm">A public body by its name. Whether you may go in isn't recorded: ask it</div>` : "");
  function fillCard(el) {
    const tr = el && el.querySelector("tr.own-ask");
    if (!tr || tr.dataset.on || navigator.onLine === false) return;
    const [county, lat, lon] = tr.dataset.q.split("|"), q = source(county);
    if (!q) return;
    tr.dataset.on = "1";
    const w = document.createElement("tr"), was = tr.innerHTML;
    w.className = "own-is";
    w.innerHTML = `<td>Owner</td><td><span class="dm">Asking the county's record…</span></td>`;
    tr.before(w);
    tr.innerHTML = tr.dataset.rec;          // the link, now as "Record"
    const back = () => { w.remove(); tr.innerHTML = was; };
    return ask(q, +lat, +lon).then(names => {
      if (!names.length) return back();
      w.cells[1].innerHTML = `${say(names)}<div class="dm">Looked up just now: ${esc(q.name)} (${esc(q.publisher)})` +
        `${q.licence ? "; " + (q.terms ? `<a href="${esc(q.terms)}" target="_blank" rel="noopener">${esc(q.licence.replace("[DATE]", "today"))} ↗</a>` : esc(q.licence.replace("[DATE]", "today"))) : ""}</div>`;
    }, back);
  }
  window.landOwner = {fill: fillCard, can: c => !!source(c), _: {source, unmail, pretty, fill, owner, ask, fields, say}};
})();
