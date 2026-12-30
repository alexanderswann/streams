// Land ownership on the map pages. The user, 2026-11-24: "add another overlay layer that specifically shows public
// land, private but ngo/open/ non profit land, and strictly private. include land owner names and their contact info";
// 2026-11-25: "the land ownership layer is horrible, i want names of owners, clearly private land, clearly public land
// etc". Look A, the user's pick of three iPhone mockups: public land solid green, conservation land teal, tribal land
// violet, private land red stripes with a red edge, a key in plain words, names written on the land once zoomed in.
// 11c_land.py writes a map's pieces of land to land_data.js (window.LAND); 11d_parcels.py writes the private parcels
// beside its streams and lakes, with their owners' names, to parcels_data.js (window.PARCELS). A page loads the first
// when the layer is turned on and the second once zoomed in to PZ with the layer on. Every name says where it comes
// from and as of when. A private owner gets no phone, e-mail or address: the popup links the county's official
// record, opened at the spot. 06_map.py inlines this file in both pages: landLeaflet(map, ctrl) on the 2D map,
// landMaplibre(map, D) on the 3D map, whose hover and popups call landTip(), landPopup(), landParcelTip() and
// landParcelPopup().
(function () {
  const CLS = [
    {c: "#2f9e44", e: "#2b8a3e", f: 0.42, t: "Public land", w: "mostly open; tap it for its rules", lc: "#1e6b30"},
    {c: "#1098ad", e: "#0b7285", f: 0.42, t: "Conservation land", w: "often open; tap it for its rules", lc: "#0b7285"},
    {c: "#7048e8", e: "#5f3dc4", f: 0.38, t: "Tribal land", w: "the tribe's rules apply; ask for its permit", lc: "#5f3dc4"},
    {c: "#e03131", e: "#e03131", f: 1, t: "Private land", w: "or no public land recorded: ask the owner", lc: "#c92a2a"}];
  // a town's, county's or other public body's parcel by its owner's name (publicowner.py), which PAD-US lacks
  const PUB = {c: "#b7e4c0", e: "#2b8a3e", f: 0.85, t: "Publicly owned land", w: "access not recorded", lc: "#1e6b30"};
  // military land (x on a piece: 11c_land.py, landwords.military): drawn as private land is, in grey; never "public", never "open"
  const MIL = {c: "#495057", e: "#495057", f: 1, t: "Military land", w: "closed unless the base says otherwise", lc: "#343a40"};
  // an owner by name among the parcels (publicowner.kind(): 1 a public body, 2 the military, 3 a tribe)
  const PBS = {1: PUB, 2: {...MIL, c: "#ced4da", f: 0.7}, 3: {...CLS[2], f: 0.5}};
  const FLAG = "#c92a2a", PZ = 13, LZ = 13, OZ = 15;   // parcels from zoom PZ, holdings' names from LZ, owners' from OZ
  const STRIPES = "repeating-linear-gradient(135deg,#e03131 0 2px,#ffe3e3 2px 5px)", GREYS = "repeating-linear-gradient(135deg,#495057 0 2px,#e9ecef 2px 5px)";
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const lbl = () => window.LBL || (window.MAP3D || {}).lbl || {};
  let D = null, P = null, waitL = null, waitP = null, MAP = null, MD = null;
  // an agency's own access site at the spot (map_places.js): the class of the ground alone called a state's ramp private
  const siteNote = (lat, lon) => window.placeSay && MAP ? placeSay.landNote(MAP, {lat, lng: lon}, MD) : "";
  function script(src, ok, no) {
    if (window.StreamsLoad) { StreamsLoad.script(src).then(ok, no); return; }   // lib/streams/load.js: <src>.gz on the site
    const s = document.createElement("script");
    s.src = src;
    s.onload = ok;
    s.onerror = () => { s.remove(); no(new Error(src + " did not load")); };
    document.head.appendChild(s);
  }
  // with tiles (tiles.py land(): the map page's D.tiles.land) the shapes are in land.pmtiles and the tables in
  // land_core.js, which sets LAND and PARCELS (the parcels' owners' names are in their tiles: nm)
  let TILED = false;
  function load() {
    if (!D && window.LAND) D = window.LAND;
    if (D) return Promise.resolve(D);
    return waitL || (waitL = new Promise((ok, no) => script(TILED ? "land_core.js" : "land_data.js",
      () => { D = window.LAND || null; if (D) ok(D); else { waitL = null; no(new Error("no land data")); } },
      e => { waitL = null; no(e); })));
  }
  // the parcels: none on a map whose counties publish no owner names (no file); tried again on the next zoom if missing
  function loadParcels() {
    if (!P && window.PARCELS) P = window.PARCELS;
    if (P) return Promise.resolve(P);
    if (TILED) return load().then(() => (P = window.PARCELS || null), () => null);
    return waitP || (waitP = new Promise(ok => script("parcels_data.js",
      () => { P = window.PARCELS || null; if (!P) waitP = null; ok(P); },
      () => { waitP = null; ok(null); })));
  }
  // a ring as Google's encoded polyline (1e-5 degrees, 11c_land.py and 11d_parcels.py): [[lat, lon], ...]
  function dec(str) {
    const out = [];
    let lat = 0, lon = 0;
    for (let i = 0; i < str.length;) {
      let b, sh = 0, r = 0;
      do { b = str.charCodeAt(i++) - 63; r |= (b & 31) << sh; sh += 5; } while (b >= 32);
      lat += r & 1 ? ~(r >> 1) : r >> 1;
      sh = 0; r = 0;
      do { b = str.charCodeAt(i++) - 63; r |= (b & 31) << sh; sh += 5; } while (b >= 32);
      lon += r & 1 ? ~(r >> 1) : r >> 1;
      out.push([lat / 1e5, lon / 1e5]);
    }
    return out;
  }
  // private land's stripes: red on a pale red, military land's grey on a pale grey, 10 px repeat (a canvas pattern on the 2D map, an image on the 3D map)
  function stripesCanvas(px, mil) {
    const c = document.createElement("canvas");
    c.width = c.height = 10 * px;
    const x = c.getContext("2d");
    x.scale(px, px);
    x.fillStyle = mil ? "rgba(233,236,239,0.5)" : "rgba(255,227,227,0.38)"; x.fillRect(0, 0, 10, 10);
    x.strokeStyle = mil ? "rgba(73,80,87,0.85)" : "rgba(224,49,49,0.85)"; x.lineWidth = 2.4; x.lineCap = "square";
    x.beginPath(); x.moveTo(-1, 11); x.lineTo(11, -1); x.moveTo(-1, 1); x.lineTo(1, -1); x.moveTo(9, 11); x.lineTo(11, 9); x.stroke();
    return c;
  }
  const S = i => (i === undefined || i === null || !D) ? "" : D.s[i] || "";
  const arr = v => typeof v === "string" ? JSON.parse(v) : v || [];    // MapLibre hands nested values over as JSON
  const tel = ph => ph ? `<a href="tel:${esc(String(ph).replace(/[^\d+]/g, ""))}">${esc(ph)}</a>` : "";
  const row = (a, b) => b ? `<tr><td>${a}</td><td>${b}</td></tr>` : "";
  const look = p => p.x ? MIL : CLS[p.c] || CLS[3];
  const swatch = c => { const k = c === "pb" ? PUB : c === "mil" ? MIL : typeof c === "object" ? c : CLS[c] || CLS[3];
    return `<i style="display:inline-block;width:15px;height:11px;border-radius:2px;margin-right:6px;vertical-align:-1px;` +
      `background:${k === CLS[3] ? STRIPES : k === MIL ? GREYS : k.c};border:1px solid ${k.e};box-sizing:border-box"></i>`; };
  // a source by its number: its whole name with its day, or its short name ("PAD-US 4.1")
  const source = i => { const t = D && D.t && D.t[i]; return t ? t[0] + (t[1] ? ", " + t[1] : "") : ""; };
  const brief = i => { const t = D && D.t && D.t[i]; return t ? t[0].replace(/ \((?!CCED).*$/, "").replace(/ \[[^\]]*\]/, "") : "another record"; };
  const SAID = {OA: "open to the public", RA: "open with rules or by permit", XA: "closed to the public"};
  // what kind of easement: only a conservation easement is called one (z: 11c_land.py, landwords.right_words)
  const right = p => S(p.z) || "a conservation easement";
  const cap = t => t ? t[0].toUpperCase() + t.slice(1) : "";
  // land no list and no record says anything of: not known to be private, to be treated so
  const bare = p => p.c === 3 && !p.x && !p.a && !p.e && !S(p.n) && !S(p.o) && !arr(p.g).length;
  const madeOn = () => D ? day(D.built) : "";
  const day = x => { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(x || "");
    return m ? `${"Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[m[2] - 1]} ${+m[3]}, ${m[1]}` : ""; };
  // a parcel record's day in words (11d_parcels.as_of(): a day, a month, the day it was read, the day of a copy older than the record, or years)
  const recordDay = a => { a = a || ""; const m = /^(\d{4})-(\d\d)$/.exec(a);
    return !a ? "; no day of the record given" : /^read /.test(a) ? "; no day of the record given, " + a : /^copy /.test(a) ? ", in a copy read " + day(a.slice(5)) :
      /^\d/.test(a) ? ", as of " + (day(a) || (m ? day(a + "-01").replace(/ \d+,/, "") : a)) : ", " + a; };
  // whose word the access is, where it isn't the holding's own record, and the record that says otherwise (v: 11c_land.py, landwords.careful)
  function whoSays(p) {
    const v = arr(p.v);
    if (!v.length) return "";
    if (v.length === 1) return `<div class="dm">From ${esc(brief(v[0]))}</div>`;
    return `<div class="dm">${p.a === "C" ? "" : `So says ${esc(brief(v[0]))}. `}${v[0] === v[2] && p.a !== "C" ? "Another record of it" : esc(brief(v[2]))} lists it as ${SAID[v[1]] || "unknown"}: go by the signs, or ask.</div>`;
  }
  function accessText(p) {
    if (p.x) return `<span class="warn">Closed unless the base says otherwise: ask the base first</span>`;
    const fl = arr(p.g).map(i => D.g[i]);
    // 11_context.py's restricted holdings: what a creek's popup there says
    const flagged = fl.map(([st, unit, asof]) => `<span class="warn">⚠ ${esc(st)}${unit ? ": " + esc(unit) : ""}${asof ? " " + esc(asof) : ""}</span>`).join("<br>");
    if (p.c === 2) return (flagged ? flagged + "<br>" : "") + "The tribe's rules apply: you may need the tribe's own permit to fish or to go in. Ask the tribe first";
    if (fl.length) return flagged + whoSays(p);
    // PAD-US's restricted (RA) land that 11_context.py doesn't flag is public land open on foot (its rule)
    return ({OA: "Open to the public", RA: p.c === 0 ? "Open on foot; rules on use apply (a licence, pass, season or zone)"
                                                    : "Restricted: by permit, registration or set hours",
            L: "On the lake: in the lake's own popup (Lakes layer)",       // 05d_lakes.py's rule, not 11_context.py's
            C: "Ask first: by its name this is a club's, an association's or a firm's land",
            G: "A golf course: ask before you walk or fish there",
            H: "To hunters only, by permit or agreement: nothing here says that you may fish",
            XA: "<span class='warn'>Closed to the public</span>", UK: "Public access not recorded: ask before you go in"}[p.a] ||
           "Private: ask the owner before you cross it") + whoSays(p);
  }
  // what the owner's or the agency's own page asks of a visitor there (ru: data/access_rules.csv), with whose page and the day it was read
  const rules = p => arr(p.ru).map(i => (D.ru || [])[i]).filter(Boolean).map(([t, s, u, d]) => `${esc(t)}${/[.!?]$/.test(t) ? "" : "."}<div class="dm">` +
    `${u ? `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(s)} ↗</a>` : esc(s)}${d ? ", read " + esc(day(d)) : ""}</div>`).join("");
  // the county's official parcel map, opened at the spot where its viewer allows it: where an owner's record is
  function record(y, lat, lon, label, text) {
    const c = y !== undefined && y !== null && D ? D.y[y] : null;
    if (!c) return "";
    const [county, name, url, at] = c;
    if (!url) return row(label, `In the land records of the town or county assessor (${esc(county)})`);
    const href = at ? at.replace(/\{(lat|lon)([+-][\d.]+)?\}/g, (_, k, d) => ((k === "lat" ? lat : lon) + (+d || 0)).toFixed(6)) : url;
    return row(label, `${text ? esc(text) + " " : ""}<a href="${esc(href)}" target="_blank" rel="noopener">${esc(name || county + " parcel viewer")} ↗</a>` +
                      `<div class="dm">The official parcel map for ${esc(county)}${at ? ", opened at this spot" : ""}</div>`);
  }
  // the popup for piece p tapped at lat, lon (both maps)
  // (par: the parcel under it, where an easement lets the public in: the ground is still its owner's)
  function popup(p, lat, lon, par) {
    if (!D) return `<div class="pp lp"><strong>${swatch(look(p))}${esc(look(p).t)}</strong>` +
      `<div class="dm" style="margin-top:4px">Its owner and access records haven't loaded (no connection?). Tap it again in a moment.</div></div>`;
    const k = look(p), easement = !!p.e, name = S(p.n), own = S(p.o), from = source(p.s);
    const title = p.x ? k.t : p.c === 3 ? (easement ? "Private land under " + right(p) : bare(p) ? "No public land recorded here" : "Private land") : p.u !== undefined && p.u !== null ? "Private land open by agreement" : k.t;
    const o = p.k !== undefined && p.k !== null ? D.o[p.k] : null;
    const site = siteNote(lat, lon), ask = bare(p) ? "treat it as private and ask" : "ask";
    const contact = o ? (o[1] ? `<a href="${esc(o[1])}" target="_blank" rel="noopener">${esc(o[0])} ↗</a>` : esc(o[0])) + (o[2] ? `<br>${tel(o[2])}` : "") : "";
    // (<strong>, not <b>: the phone placement, map_phone.js and map3d.html, keeps the part down to a popup's first <b>
    // in view; here all of it is what matters, the owner and the record at its foot)
    return `<div class="pp lp"><strong>${swatch(k)}${esc(title)}</strong>` + site +
      (p.x ? `<div class="dw">${site ? "Beyond the site: closed" : "Closed"} unless the base says otherwise; ask the base</div>` :
       p.c === 3 ? `<div class="dw">${site ? "Beyond the site: " + ask : cap(ask)} the owner before you fish or cross it</div>` : "") +
      (name ? `<div class="dw">${esc(name)}</div>` : "") + `<table>` +
      row("Owner", own ? `${esc(own)}${p.q ? `<div class="dm">as ${esc(brief(p.s))} files it; its name is a members' club's</div>` : ""}` :
        S(p.w) ? `${esc(S(p.w))}<div class="dm">No source gives its name</div>` : "") +
      row(own ? "Managed by" : "Manager", esc(S(p.m))) + row("Public use", esc(S(p.u))) +
      (easement ? row("Easement", p.h !== undefined && p.h !== null ? (S(p.z) ? cap(esc(S(p.z))) + ", held by " : "Held by ") + esc(S(p.h)) : cap(esc(right(p)))) : "") +
      (par ? row("Parcel owner", `${esc(par.name)}<div class="dm">${par.from}. The owner keeps the land: go by the signs</div>`) : "") +
      row("Kind", esc(S(p.d))) + (p.c === 3 && !p.a && !arr(p.g).length ? "" : row("Access", accessText(p))) + row("Rules", rules(p)) +
      row("Contact", contact) +
      (p.c === 3 && !p.x ? record(p.y, lat, lon, own ? "Record" : "Owner", own ? "" : "Look it up in") : "") +
      `</table><div class="dm">${from ? "Names and outlines: " + esc(from) : "On none of this map's lists of public and conservation land: " + esc((D.t || []).map((_, i) => brief(i)).join(", ") || D.src)}` +
      `; outlines are approximate, not a survey${madeOn() ? "; layer made " + madeOn() : ""}</div></div>`;
  }
  function tip(p) {
    if (!D) return "";
    const k = look(p), n = S(p.n) || S(p.o) || S(p.m) || S(p.h);
    return `<b>${esc(p.x ? `${k.t}: ${k.w}` : p.c === 3 ? (p.e ? "Private: " + right(p).replace(/^an? /, "") : bare(p) ? "No public land recorded: treat it as private" : "Private land: ask the owner") : k.t)}</b>${n ? "<br>" + esc(n) : ""}` +
           (arr(p.g).length ? `<br><span class="warn">⚠ ${esc(D.g[arr(p.g)[0]][0])}</span>` : "");
  }
  // a parcel's popup: q is {n: its owner's name (an index), src, y: its county, pb: publicowner.kind(), eh and ep, or i: the easement on it},
  // tapped at lat, lon
  const WATERCO = /\bwater (?:co|company|corp|corporation|works|service|supply)\b|^aqua (?:pa|penn\w*|america)\b/i;
  function parcelPopup(q, lat, lon) {
    if (!P) return "";
    const nm = q.nm != null ? q.nm : P.s[q.n] || "", s = P.src[q.src] || [], [ds, pub, lic, asof, terms] = s;
    // on an easement that the public may use, its own card, whose access and rules count there, and the owner on it
    const on = MAP && MAP.getLayer && MAP.getLayer("land") && D ? MAP.queryRenderedFeatures(MAP.project([lon, lat]), {layers: ["land"]}).map(f => f.properties).find(p => p.e) : null;
    if (on && nm) return popup(on, lat, lon, {name: nm, from: `${esc(ds)} (${esc(pub)})${esc(recordDay(asof))}; ${terms ? `<a href="${esc(terms)}" target="_blank" rel="noopener">${esc(lic)} ↗</a>` : esc(lic)}`});
    const site = siteNote(lat, lon), k = PBS[q.pb], water = !q.pb && WATERCO.test(nm);
    const ask = q.pb === 2 ? "Closed unless the base says otherwise: ask the base" : q.pb === 3 ? "The tribe's rules apply, and you may need its permit: ask the tribe" :
      q.pb ? "Public access not recorded: check with the owner" : water ? "A water company's land, often closed to guard the supply: ask the company" : "Ask the owner";
    const ez = q.eh != null ? [q.eh, q.ep, q.ek] : q.i != null && P.ez && P.ez[q.i] || null;
    return `<div class="pp lp"><strong>${q.pb ? swatch(q.pb === 1 ? "pb" : q.pb === 2 ? "mil" : 2) + k.t : swatch(3) + "Private land"}</strong>${site}<div class="dw">` +
      `${site ? "Beyond the site: " + ask[0].toLowerCase() + ask.slice(1) : ask} before you fish or cross it</div><table>` +
      row("Owner", nm ? esc(nm) : `<span class="dm">Withheld by law at the owner's request</span>`) +
      (ez ? row("Easement", `${cap(esc(ez[2] || "a conservation easement"))}${+ez[1] ? " on part of it" : ""}${ez[0] ? ", held by " + esc(ez[0]) : ""}` +
        `<div class="dm">The owner keeps the land: an easement doesn't open it to the public</div>`) : "") +
      row("Source", `${esc(ds)} (${esc(pub)})${esc(recordDay(asof))}` +
                    `<div class="dm">${terms ? `<a href="${esc(terms)}" target="_blank" rel="noopener">${esc(lic)} ↗</a>` : esc(lic)}</div>`) +
      record(q.y, lat, lon, "Record", "") +
      `</table><div class="dm">Parcel lines are approximate, not a survey</div></div>`;
  }
  const parcelTip = q => P ? `<b>${q.pb ? `${PBS[q.pb].t}: ${PBS[q.pb].w}` : "Private land: ask the owner"}</b><br>${esc((q.nm != null ? q.nm : P.s[q.n]) || "Owner withheld by law")}` : "";
  // the key, in plain words: in a map's legend while the layer is on (and on the 2D map a copy of its own while the
  // legend is folded)
  const keyHtml = () => `<div class="landkey" style="margin-top:6px;border-top:1px solid #eee;padding-top:6px;font-size:12px;line-height:1.55">` +
    `<div class="dm" style="margin-bottom:2px">Who owns the land</div>` +
    CLS.map((k, i) => `<div>${swatch(i)}<b>${k.t}</b>: ${k.w}</div>`).join("") +
    `<div>${swatch("mil")}<b>${MIL.t}</b>: ${MIL.w}</div>` +
    `<div>${swatch("pb")}<b>Town, county or other public owner</b>: ${PUB.w}</div>` +
    `<div><svg width="15" height="11" style="vertical-align:-1px;margin-right:6px"><rect x="1" y="1" width="13" height="9" fill="none" stroke="${FLAG}" stroke-width="1.8" stroke-dasharray="3 2"/></svg>No public access or restricted</div>` +
    `<div class="dm">Owners' names once zoomed in, from county and state records; tap the land for the source${madeOn() ? ". Layer made " + madeOn() : ""}</div></div>`;
  function showKey(parent, on) {
    if (!parent) return;
    let el = parent.querySelector(".landkey");
    if (on && !el) { parent.insertAdjacentHTML("beforeend", keyHtml()); el = parent.querySelector(".landkey"); }
    if (el) el.style.display = on ? "block" : "none";
  }
  // label spots in view, without overlaps, most important first: [{lat, lon, t, col, big}] -> the ones that fit
  function fit(cands, toPt, max) {
    const boxes = [], out = [];
    for (const c of cands) {
      const p = toPt(c), w = c.t.length * (c.big ? 6.8 : 6.2) + 10, h = 15;
      const b = [p.x - w / 2, p.y - h / 2, p.x + w / 2, p.y + h / 2];
      if (boxes.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) continue;
      boxes.push(b); out.push(c);
      if (out.length >= max) break;
    }
    return out;
  }

  // ---- the 2D map (Leaflet): the entry 06_map.py made (an empty group) fills on its first use ----
  window.landLeaflet = function (map, ctrl) {
    const LB = lbl();
    if (!LB.land || typeof layerKey2d !== "function") return;
    const ent = ctrl._layers.find(o => o.overlay && layerKey2d(o.name, LB) === "land");
    if (!ent) return;
    const group = ent.layer, legend = () => document.querySelector(".lgd .lb");
    const pieces = [], shownTiles = new Map(), labels = L.layerGroup();
    let drawn = false, pat = null, patM = null, tiles = null, keyCtl = null, raf = 0, popped = false;
    // the land under everything else drawn (the shared canvas draws in order): pieces at the bottom, parcels on them
    const sink = () => { shownTiles.forEach(ps => ps.forEach(p => p.bringToBack())); pieces.forEach(p => p.bringToBack()); };
    const draw = () => load().then(() => {
      if (drawn) return;
      drawn = true;
      pat = pat || stripesCanvas(1).getContext("2d").createPattern(stripesCanvas(1), "repeat");
      patM = patM || stripesCanvas(1).getContext("2d").createPattern(stripesCanvas(1, true), "repeat");
      D.f.forEach(p => {
        const k = look(p), priv = p.c === 3;
        const poly = L.polygon(p.r.map(q => q.map(dec)), {color: p.g ? FLAG : k.e, weight: p.g ? 1.8 : priv ? 1.4 : 1,
          opacity: 0.9, dashArray: p.g ? "5 4" : null, fillColor: p.x ? patM : priv ? pat : k.c, fillOpacity: k.f});
        poly.on("click", e => L.popup({maxWidth: 300}).setLatLng(e.latlng).setContent(popup(p, e.latlng.lat, e.latlng.lng)).openOn(map));
        if (!L.Browser.mobile) poly.bindTooltip(() => tip(p), {sticky: true, direction: "top", offset: [0, -6]});
        group.addLayer(poly);
        pieces.push(poly);
      });
      sink();
      update();
    }).catch(() => {
      group.addLayer(L.marker(map.getCenter(), {icon: L.divIcon({className: "", html: "<div class='dm' style='background:#fff;padding:3px 6px;border-radius:6px;width:180px'>The land layer didn't load (no connection?)</div>"})}));
    });
    // parcels, by tiles of 0.05 degrees, drawn only in and around the view once zoomed in to PZ
    const tkey = (la, lo) => Math.floor(la * 20) + ":" + Math.floor(lo * 20);
    function showParcels() {
      if (!P) return;
      if (!tiles) {
        tiles = new Map();
        P.f.forEach((f, i) => { const k = tkey(f[1] / 1e5, f[2] / 1e5); (tiles.get(k) || tiles.set(k, []).get(k)).push(i); });
      }
      const b = map.getBounds().pad(0.4), want = new Set();
      for (let la = Math.floor(b.getSouth() * 20); la <= Math.floor(b.getNorth() * 20); la++)
        for (let lo = Math.floor(b.getWest() * 20); lo <= Math.floor(b.getEast() * 20); lo++) want.add(la + ":" + lo);
      shownTiles.forEach((ps, k) => { if (!want.has(k)) { ps.forEach(p => group.removeLayer(p)); shownTiles.delete(k); } });
      want.forEach(k => {
        if (shownTiles.has(k) || !tiles.has(k)) return;
        shownTiles.set(k, tiles.get(k).map(i => {
          const f = P.f[i], q = {n: f[3], src: f[4], y: f[5], pb: f[6], i};
          const poly = L.polygon(f[0].map(r => r.map(dec)), {color: q.pb ? PBS[q.pb].e : FLAG, weight: 0.9, opacity: 0.85, fill: true,
            fillColor: (PBS[q.pb] || PUB).c, fillOpacity: q.pb ? PBS[q.pb].f : 0});
          poly.on("click", e => L.popup({maxWidth: 300}).setLatLng(e.latlng).setContent(parcelPopup(q, e.latlng.lat, e.latlng.lng)).openOn(map));
          if (!L.Browser.mobile) poly.bindTooltip(() => parcelTip(q), {sticky: true, direction: "top", offset: [0, -6]});
          group.addLayer(poly);
          return poly;
        }));
      });
      sink();
    }
    function hideParcels() { shownTiles.forEach(ps => ps.forEach(p => group.removeLayer(p))); shownTiles.clear(); }
    // names on the land: holdings' from LZ, private owners' from OZ
    function writeNames() {
      labels.clearLayers();
      const z = map.getZoom();
      if (!D || z < LZ || !map.hasLayer(group)) return;
      const b = map.getBounds(), seen = new Set(), cands = [];
      D.f.forEach(p => {
        const t = S(p.n) || S(p.o);
        if (!t || !p.l) return;
        p.l.forEach(([la, lo]) => {
          const ll = [la / 1e5, lo / 1e5];
          if (!b.contains(ll) || seen.has(t)) return;
          seen.add(t);
          cands.push({ll, t, col: look(p).lc, big: p.c !== 3 || !!p.x});
        });
      });
      if (P && z >= OZ) shownTiles.forEach((ps, k) => tiles.get(k).forEach(i => {
        const f = P.f[i], t = P.s[f[3]], ll = [f[1] / 1e5, f[2] / 1e5];
        if (t && b.contains(ll)) cands.push({ll, t, col: f[6] ? PBS[f[6]].lc : FLAG});
      }));
      fit(cands, c => map.latLngToContainerPoint(c.ll), 90).forEach(c => labels.addLayer(L.marker(c.ll, {interactive: false,
        icon: L.divIcon({className: "", iconSize: null, html: `<div style="transform:translate(-50%,-50%);white-space:nowrap;` +
          `pointer-events:none;font:${c.big ? 600 : 600} ${c.big ? 12 : 11.5}px -apple-system,system-ui,sans-serif;color:${c.col};` +
          `text-shadow:0 0 3px #fff,0 0 3px #fff,0 0 2px #fff,0 0 2px #fff">${esc(c.t)}</div>`})})));
    }
    function update() {
      if (!map.hasLayer(group)) return;
      if (map.getZoom() >= PZ) loadParcels().then(() => { showParcels(); writeNames(); });
      else { hideParcels(); writeNames(); }
    }
    // the key of its own while the legend is folded (a phone's usual state), above it
    const KeyCtl = L.Control.extend({options: {position: "bottomleft"}, onAdd() {
      const d = L.DomUtil.create("div", "landkey-float");
      d.style.cssText = "background:rgba(255,255,255,.95);border-radius:8px;padding:4px 9px 6px;box-shadow:0 1px 5px rgba(0,0,0,.3);max-width:260px";
      d.innerHTML = keyHtml().replace("margin-top:6px;border-top:1px solid #eee;padding-top:6px;", "");
      L.DomEvent.disableClickPropagation(d);
      return d;
    }});
    function syncKey() {
      const lg = document.querySelector(".lgd"), on = map.hasLayer(group), folded = !lg || lg.classList.contains("min");
      showKey(legend(), on);
      if (on && folded && !popped) { if (!keyCtl) keyCtl = new KeyCtl().addTo(map); }
      else if (keyCtl) { keyCtl.remove(); keyCtl = null; }
    }
    const lgd = document.querySelector(".lgd");
    if (lgd && window.MutationObserver) new MutationObserver(syncKey).observe(lgd, {attributes: true, attributeFilter: ["class"]});
    map.on("overlayadd overlayremove", e => {
      if (e.layer !== group) return;
      syncKey();
      if (e.type === "overlayadd") { labels.addTo(map); update(); } else labels.remove();
    });
    map.on("moveend zoomend", () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(update); });
    map.on("popupopen popupclose", e => { popped = e.type === "popupopen"; syncKey(); });   // a popup gets the room
    group.on("add", draw);
    if (map.hasLayer(group)) { draw(); labels.addTo(map); syncKey(); }
  };

  // ---- the 3D map (MapLibre): empty sources filled on first use; returns the overlay entry's layers and loader ----
  window.landMaplibre = function (map, D3) {
    if (!((D3 || {}).lbl || {}).land) return null;
    MAP = map; MD = D3;
    const by = vals => ["match", ["get", "c"], 0, vals[0], 1, vals[1], 2, vals[2], vals[3]];
    const pub = k => ["case", ["has", "pb"], ["match", ["get", "pb"], 2, PBS[2][k], 3, PBS[3][k], PUB[k]], FLAG];
    const mil = (a, b) => ["case", ["has", "x"], a, b];
    const none = () => ({type: "FeatureCollection", features: []});
    const st = stripesCanvas(2);
    if (!map.hasImage("land-stripes")) map.addImage("land-stripes", st.getContext("2d").getImageData(0, 0, st.width, st.height), {pixelRatio: 2});
    const sm = stripesCanvas(2, true);
    if (!map.hasImage("land-stripes-mil")) map.addImage("land-stripes-mil", sm.getContext("2d").getImageData(0, 0, sm.width, sm.height), {pixelRatio: 2});
    const vis = {visibility: "none"}, font = ["Noto Sans Medium"];
    TILED = !!(D3.tiles && D3.tiles.land && window.StreamsTiles);
    // with tiles: one vector source on land.pmtiles, each layer reading its own source-layer (named as the GeoJSON
    // sources were), fetched only while the layer is on; the labels' colour from the piece's class
    const src = s => TILED ? {source: "landvt", "source-layer": s} : {source: s};
    if (TILED) map.addSource("landvt", {type: "vector", url: StreamsTiles.archive("land.pmtiles")});
    else ["land", "parcels", "land-lbl", "parcels-lbl"].forEach(s => map.addSource(s, {type: "geojson", data: none()}));
    map.addLayer({id: "land", type: "fill", ...src("land"), filter: ["!=", ["get", "c"], 3], layout: vis,
                  paint: {"fill-color": by(CLS.map(k => k.c)), "fill-opacity": by(CLS.map(k => k.f))}});
    map.addLayer({id: "land-p", type: "fill", ...src("land"), filter: ["==", ["get", "c"], 3], layout: vis,
                  paint: {"fill-pattern": mil("land-stripes-mil", "land-stripes")}});
    map.addLayer({id: "land-o", type: "line", ...src("land"), filter: ["!", ["has", "g"]], layout: vis,
                  paint: {"line-color": mil(MIL.e, by(CLS.map(k => k.e))), "line-width": ["case", ["==", ["get", "c"], 3], 1.4, 1], "line-opacity": 0.9}});
    map.addLayer({id: "land-g", type: "line", ...src("land"), filter: ["has", "g"], layout: vis,
                  paint: {"line-color": FLAG, "line-width": 1.8, "line-dasharray": [3, 2]}});
    // (a layer of its own in the tiles, at every zoom; without tiles from zoom PZ, as the parcels are)
    map.addLayer({id: "parcels-pb", type: "fill", ...src(TILED ? "parcels-pb" : "parcels"), filter: ["has", "pb"], layout: vis,
                  paint: {"fill-color": pub("c"), "fill-opacity": ["match", ["get", "pb"], 2, PBS[2].f, 3, PBS[3].f, PUB.f]}});
    map.addLayer({id: "parcels-f", type: "fill", ...src("parcels"), minzoom: PZ, layout: vis,
                  paint: {"fill-color": "#e03131", "fill-opacity": 0.01}});
    map.addLayer({id: "parcels-o", type: "line", ...src("parcels"), minzoom: PZ, layout: vis,
                  paint: {"line-color": pub("e"), "line-width": 0.9, "line-opacity": 0.85}});
    const text = (size) => ({...vis, "text-field": ["get", "t"], "text-font": font, "text-size": size, "text-max-width": 10,
                             "text-padding": 3, "symbol-sort-key": ["get", "r"]});
    const halo = {"text-color": ["get", "col"], "text-halo-color": "#fff", "text-halo-width": 1.6};
    map.addLayer({id: "land-l", type: "symbol", ...src("land-lbl"), minzoom: LZ, layout: text(12),
                  paint: TILED ? {...halo, "text-color": mil(MIL.lc, by(CLS.map(k => k.lc)))} : halo});
    map.addLayer({id: "parcels-l", type: "symbol", ...src("parcels-lbl"), minzoom: OZ, layout: text(11.5),
                  paint: TILED ? {...halo, "text-color": pub("lc")} : halo});
    let filled = false, fillingP = false, filledP = false, on = false;
    // the key goes in the page layout's place for keys (map_shell.js #shell-keys), where it is seen: #legend is hidden
    const legend = () => document.getElementById("shell-keys") || document.querySelector("#legend .pb");
    const close = r => { const c = r.map(([la, lo]) => [lo, la]); c.push(c[0]); return c; };
    function fillParcels() {
      if (TILED) { loadParcels(); return; }          // the tiles carry them (PARCELS: land_core.js, for the sources)
      if (filledP || fillingP || map.getZoom() < PZ - 1) return;
      fillingP = true;
      loadParcels().then(() => {
        fillingP = false;
        if (!P) return;
        filledP = true;
        map.getSource("parcels").setData({type: "FeatureCollection", features: P.f.map((f, i) => ({type: "Feature",
          properties: {i, n: f[3], src: f[4], y: f[5], ...(f[6] ? {pb: f[6]} : {})}, geometry: {type: "MultiPolygon", coordinates: f[0].map(pl => pl.map(s => close(dec(s))))}}))});
        map.getSource("parcels-lbl").setData({type: "FeatureCollection", features: P.f.filter(f => P.s[f[3]]).map(f => ({type: "Feature",
          properties: {t: P.s[f[3]], col: f[6] ? PBS[f[6]].lc : FLAG, r: 1}, geometry: {type: "Point", coordinates: [f[2] / 1e5, f[1] / 1e5]}}))});
      });
    }
    map.on("zoomend", () => { if (on) fillParcels(); });
    return {
      ids: ["land", "land-p", "land-o", "land-g", "parcels-pb", "parcels-f", "parcels-o", "land-l", "parcels-l"],
      shown(v) {
        on = v;
        showKey(legend(), v);
        if (!v) return;
        fillParcels();
        if (filled) return;
        if (TILED) { load().then(() => { filled = true; }).catch(() => {}); return; }
        load().then(() => {
          filled = true;
          map.getSource("land").setData({type: "FeatureCollection", features: D.f.map(p => {
            const {r, l, ...q} = p;
            return {type: "Feature", properties: q, geometry: {type: "MultiPolygon", coordinates: r.map(pl => pl.map(s => close(dec(s))))}};
          })});
          const pts = [];
          D.f.forEach(p => { const t = S(p.n) || S(p.o); if (t && p.l) p.l.forEach(([la, lo]) => pts.push({type: "Feature",
            properties: {t, col: look(p).lc, r: p.c === 3 ? 2 : 0}, geometry: {type: "Point", coordinates: [lo / 1e5, la / 1e5]}})); });
          map.getSource("land-lbl").setData({type: "FeatureCollection", features: pts});
        }).catch(() => {});
      },
    };
  };
  window.landLoad = () => { D = D || window.LAND || null; P = P || window.PARCELS || null; return !!D; };    // the tables a page has already (tests)
  window.landPopup = popup;
  window.landTip = tip;
  window.landParcelPopup = parcelPopup;
  window.landParcelTip = parcelTip;
})();
