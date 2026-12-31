// The fishing log and the letter to a landowner on the area maps (Andrew's sandbox had both; the user, 2026-12-28, had
// them built here on the saved places, map_saved.js, whose list they are two more tabs of). pages.py puts this file in
// both map pages, after map_saved.js; it works with no connection.
//   The log: a trip is {i: id, d: "YYYY-MM-DD", p: place, w: the water, f: the fish, t: note, y, x, a, at: where, if it
//     was logged from a card or a saved place, u: when last changed (ms)}, kept under KEY in this browser alone, in the
//     same copy file as the places. From a card with a gauge on its creek, the water starts as the gauge's reading of
//     the last three hours.
//   The letter: the visitor fills in a few boxes and gets a short letter they can change, copy, share or print, and
//     send themselves. Nothing of it is kept or sent. It never holds the owner's phone number, e-mail or address: this
//     file asks for none, and the owner's name is the visitor's to type.
// On the cards (map_shell.js "shell-card"): a creek's, fall's or spot's has one folded line for both; a lake, an access
// point and a gauge a "Log a trip" button; private land "Write to the landowner".
(function () {
  "use strict";
  const V = window.savedPlaces;
  if (!V) return;
  const KEY = "streams.trips.v1", esc = V.esc, line = V.line;
  const okDay = d => /^\d{4}-\d\d-\d\d$/.test(d || "") && !isNaN(Date.parse(d)) && d > "1900";
  const dayText = d => { const [y, m, q] = d.split("-").map(Number); return new Date(y, m - 1, q).toLocaleDateString("en-US", {weekday: "short", month: "short", day: "numeric", year: "numeric"}); };

  // ---- the log ----
  function clean(o) {
    if (!o || typeof o !== "object" || typeof o.i !== "string" || !/^[\w-]{4,40}$/.test(o.i) || !okDay(o.d) || !line(o.p, 120)) return null;
    const y = V.num(o.y, -90, 90), x = V.num(o.x, -180, 180), t = {i: o.i, d: o.d, p: line(o.p, 120), w: line(o.w, 160), f: line(o.f, 160), t: V.text(o.t, 4000)};
    if (y !== null && x !== null) Object.assign(t, {y, x, a: /^[a-z0-9_]{1,40}$/.test(o.a) ? o.a : "", at: line(o.at, 60)});
    t.u = V.when(o.u) || Date.now();
    return t;
  }
  const part = {k: "trips", one: "trip", all: () => { const L = V.read(KEY); return Array.isArray(L) ? L.filter(t => t && t.i) : []; },
    set: L => V.write(KEY, L), id: t => t.i, clean, twin: (a, b) => a.d === b.d && a.p === b.p && a.f === b.f && a.t === b.t};
  V.addPart(part);
  const trips = () => part.all().sort((a, b) => a.d < b.d ? 1 : a.d > b.d ? -1 : (b.u || 0) - (a.u || 0));
  // the entry being written: {i: a trip's id, or "" for a new one, and its fields so far}; kept while the page is open
  let draft = null;
  function form() {
    const x = draft;
    const box = (k, t, ph) => `<label>${t}<input name="${k}" autocomplete="off" maxlength="160" placeholder="${ph}" value="${esc(x[k])}"></label>`;
    return `<form class="sv-ed" novalidate><label>Date<input type="date" name="d" max="${V.today()}" value="${esc(x.d)}"></label>${box("p", "Place", "Creek, bridge or bend")}` +
      `${box("w", "Water", "Low and clear, 52 °F")}${box("f", "Fish", "2 brook trout, or none")}<label>Note<textarea name="t" rows="3" maxlength="4000" placeholder="Flies, weather, where to stand">${esc(x.t)}</textarea></label>` +
      `<div class="sv-msg" role="alert"></div><div class="sv-bs"><button type="submit" class="pri">Save trip</button><button type="button" data-act="cancel">Cancel</button>` +
      (x.i ? `<button type="button" class="del" data-act="del">Delete</button>` : "") + `</div></form>`;
  }
  const row = t => `<div class="sv-i" data-k="${esc(t.i)}"><div class="sv-t"><div class="tl-h"><b>${esc(t.p)}</b><small>${esc(dayText(t.d))}</small></div>` +
    (draft && draft.i === t.i ? "" : `<button type="button" class="sv-b" data-act="edit">Edit</button>`) + `</div>` +
    (draft && draft.i === t.i ? form() : [["Water", t.w], ["Fish", t.f]].filter(r => r[1]).map(r => `<div class="tl-r"><span>${r[0]}</span>${esc(r[1])}</div>`).join("") +
      (t.t ? `<div class="tl-n">${esc(t.t)}</div>` : "") + (t.y != null ? `<button type="button" class="tl-go" data-act="go">Show on the map ›</button>` : "")) + `</div>`;
  V.addTab({k: "trips", t: "Trips", n: () => part.all().length,
    html() {
      const L = trips();
      return (draft && !draft.i ? form() : `<div class="sv-bs"><button type="button" class="pri" data-act="new">Log a trip</button></div>`) +
        (L.length ? L.map(row).join("") : draft ? "" : `<div class="sv-none"><b>No trips yet.</b> A day without fish counts too: it shows where they weren't.</div>`);
    },
    input(e) { if (draft && e.name) draft[e.name] = e.value; },
    act(act, el) {
      const t = el && part.all().find(x => x.i === el.dataset.k);
      if (act === "new") draft = fresh();
      else if (act === "cancel") draft = null;
      else if (act === "edit" && t) draft = Object.assign({w: "", f: "", t: ""}, t);
      else if (act === "go" && t) { V.show({i: "", k: "spot", n: t.p, y: t.y, x: t.x, a: t.a}); return; }
      else if (act === "del" && draft) { const old = part.all().find(x => x.i === draft.i); draft = null; if (old) V.remove(part, old, `the trip to ${old.p}`); return; }
      V.redraw();
    },
    submit(fm) {
      const bad = t => { fm.querySelector(".sv-msg").textContent = t; };
      ["d", "p", "w", "f", "t"].forEach(k => { draft[k] = fm.elements[k].value; });
      if (!line(draft.p, 120)) { bad("Say where it was."); return; }
      if (!okDay(draft.d) || draft.d > V.today()) { bad("Pick today or an earlier day."); return; }
      const x = clean(Object.assign({}, draft, {i: draft.i || V.newId(), u: Date.now()}));
      const kept = V.put(part, x);
      draft = null;
      V.toast(kept ? "Trip saved" : V.trouble());
      V.redraw();
    }});
  const fresh = q => Object.assign({i: "", d: V.today(), p: "", w: "", f: "", t: ""}, q);
  // the flow and water temperature now, in words, where the card has its creek's own gauge
  function waterNow(el) {
    const g = el.querySelector("[data-gauge-now], [data-gauge]"), s = g && (g.dataset.gaugeNow || g.dataset.gauge), c = s && window.gaugeLive ? gaugeLive.cur(s) : null;
    const now = x => x && x[0] != null && Date.now() - x[1] < 3 * 3600e3;
    return !c ? "" : [now(c.q) ? `${Math.round(c.q[0]).toLocaleString("en-US")} cfs` : "", now(c.w) ? `${Math.round(c.w[0])} °F` : ""].filter(Boolean).join(", ");
  }
  function logFrom(el, info) {
    const q = V.placeOf(el, info);
    // (the visitor's own name for the place, where it is saved)
    draft = fresh({p: savedName(q) || q.n, w: waterNow(el), y: q.y, x: q.x, a: q.a, at: q.at});
    V.open({tab: "trips"});
  }
  const savedName = q => { const s = V.saved(q); return s ? s.n : ""; };

  // ---- the letter ----
  const L = {water: "", county: "", day: "", name: "", town: "", reach: "", owner: "", keep: false, text: "", own: false};     // own: changed by hand
  const FIELDS = [["water", "Creek or place", "Mill Creek"], ["county", "County or town it is in", "Rockbridge County"], ["day", "When you'd like to come", "a Saturday in April"],
    ["name", "Your name", ""], ["town", "Where you live", ""], ["reach", "How they can reach you (your phone or e-mail)", ""], ["owner", "Owner's name, if you know it", ""]];
  function letter() {
    const v = (k, blank) => line(L[k], 120) || blank || "____________", me = v("name", "");
    return `Dear ${v("owner", "landowner")},

My name is ${me || "____________"} and I live in ${v("town")}. I would like to ask if I may fish ${v("water", "the creek")} on your land${line(L.county, 120) ? ` in ${line(L.county, 120)}` : ""}${line(L.day, 120) ? `, ${line(L.day, 120)}` : ""}.

I would come on foot, stay by the water, close every gate behind me and take my trash home. ${L.keep ? "I would ask you before I keep any fish." : "I would let the fish go."} I will follow any rule you set. If the answer is no, I understand, and I won't come onto your land.

You can reach me at ${v("reach")}.

Thank you for your time,

${me || "____________"}


- - - - - - - - - - - - - - - - - - - -
If the answer is yes, please fill in and return:

I give ${me || "____________"} permission to fish on my land.
Dates: ____________________
Conditions: ____________________
Signed: ____________________   Date: ____________
`;
  }
  V.addTab({k: "letter", t: "Letter", n: () => 0,
    html() {
      if (!L.own) L.text = letter();
      return `<p class="tl-p">Where a creek crosses private land, ask first. Fill this in, then copy or print it, and hand it over or post it yourself. ` +
        `To find the owner, turn on <b>Public land</b> on the map, zoom in and tap the land: its card links the county's record.</p>` +
        `<form class="sv-ed" novalidate>${FIELDS.map(([k, t, ph]) => `<label>${t}<input name="${k}" autocomplete="${{name: "name"}[k] || "off"}" maxlength="120" placeholder="${ph}" value="${esc(L[k])}"></label>`).join("")}` +
        `<label class="tl-c"><input type="checkbox" name="keep"${L.keep ? " checked" : ""}>I may want to keep a fish</label></form>` +
        `<label class="tl-t">Your letter (you can change it here)<textarea name="text" rows="18">${esc(L.text)}</textarea></label>` +
        `<button type="button" class="tl-again" data-act="again"${L.own ? "" : " hidden"}>Start the text again from the boxes</button>`;
    },
    input(e) {
      const box = document.querySelector("#sv .tl-t textarea"), again = document.querySelector("#sv .tl-again");
      if (e.name === "text") { L.text = e.value; L.own = true; again.hidden = false; return; }
      if (e.name === "keep") L.keep = e.checked; else if (e.name in L) L[e.name] = e.value;
      if (!L.own && box) box.value = L.text = letter();       // (a text changed by hand stays as it is)
    },
    act(act) {
      if (act === "again") { L.own = false; V.redraw(); }
      else if (act === "l-copy") copy();
      else if (act === "l-share") navigator.share({text: L.text}).catch(() => {});
      else if (act === "l-print") print();
    },
    submit() {},
    foot: () => `<div class="sv-bs"><button type="button" class="pri" data-act="l-copy">Copy</button>${navigator.share ? `<button type="button" data-act="l-share">Share</button>` : ""}` +
      `<button type="button" data-act="l-print">Print</button></div><div>This letter isn't kept or sent by the maps. It goes when you close the page.</div>`});
  function copy() {
    const box = document.querySelector("#sv .tl-t textarea"), done = () => V.toast("Letter copied");
    const byHand = () => { box.focus(); box.select(); let ok = false; try { ok = document.execCommand("copy"); } catch (e) { /* not allowed */ } if (ok) done(); else V.toast("Press and hold the letter to copy it"); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(L.text).then(done, byHand); else byHand();
  }
  function print() {
    const f = document.createElement("iframe");
    f.style.cssText = "position:fixed;width:0;height:0;border:0"; f.title = "Letter to print";
    document.body.appendChild(f);
    const pre = f.contentDocument.createElement("pre");
    pre.style.cssText = "font:12pt/1.5 Georgia,serif;white-space:pre-wrap;margin:.6in";
    pre.textContent = L.text;
    f.contentDocument.title = "Permission to fish"; f.contentDocument.body.appendChild(pre);
    f.contentWindow.focus(); f.contentWindow.print();
    setTimeout(() => f.remove(), 60e3);
  }
  function letterFrom(el, info) {
    // the creek: the card's own, else the one drawn nearest
    const q = V.placeOf(el, info), creek = info.id === "streams" ? line((info.p || {}).n, 80) : line((info.p || {}).cr, 80) || V.creekNear(info.lngLat);
    L.water = creek || (q.k === "spot" ? "" : q.g || "");
    L.own = false;
    V.open({tab: "letter"});
  }

  // ---- on the cards ----
  document.addEventListener("shell-card", e => {
    const {el, info} = e.detail || {}, c = el && el.querySelector(".maplibregl-popup-content"), id = info && info.id;
    if (!c || !info.lngLat) return;
    const button = (cls, t, fn) => { const b = document.createElement("button"); b.type = "button"; b.className = cls; b.textContent = t; b.addEventListener("click", () => fn(el, info)); return b; };
    const priv = id === "parcels-f" || id === "land-p";
    if (c.querySelector(".sh-card")) {
      const d = document.createElement("details");
      d.className = "sh-sec tl-sec";
      d.innerHTML = `<summary>Log a trip, ask a landowner</summary><div></div>`;
      d.lastChild.append(button("sv-pill", "Log a trip", logFrom), button("sv-pill", "Write to the landowner", letterFrom));
      const secs = c.querySelectorAll(".sh-sec"), more = [...secs].find(s => /^More details/.test(s.textContent));
      if (more) more.before(d); else (c.querySelector(".fall-src") || {before: x => c.querySelector(".sh-card").append(x)}).before(d);
      return;
    }
    if (!priv && id !== "lakes" && id !== "gauges" && !/^poi-/.test(id)) return;
    let r = c.querySelector(".sv-row");
    if (!r) { r = document.createElement("div"); r.className = "sv-row"; c.append(r); }
    r.append(priv ? button("sv-pill", "Write to the landowner", letterFrom) : button("sv-pill", "Log a trip", logFrom));
  });
  const st = document.createElement("style");
  st.id = "tl-css";
  st.textContent = `
.tl-h{flex:1;min-width:0;padding:6px 0}.tl-h b{display:block;font-size:15px;overflow-wrap:anywhere}.tl-h small{color:#5c6670;font-size:13px}
.tl-r{display:flex;gap:10px;font-size:14px;overflow-wrap:anywhere}.tl-r span{flex:none;width:44px;color:#5c6670}
.tl-n{margin-top:2px;white-space:pre-wrap;overflow-wrap:anywhere;color:#343a40}
#sv .tl-go{border:0;padding:0;justify-content:flex-start}
.tl-p{margin:4px 0 8px;color:#343a40}.sv-ed .tl-c{display:flex;align-items:center;gap:8px;min-height:44px;margin:0;font-weight:400;font-size:14px}.tl-c input{width:20px;height:20px;margin:0}
.tl-t{display:block;font-weight:600;font-size:13px}.tl-t textarea{display:block;width:100%;box-sizing:border-box;margin-top:4px;font:400 16px/1.45 Georgia,serif;border:1px solid #adb5bd;border-radius:8px;padding:10px;background:#fff;color:#1d1d1f}
#sv .tl-again{margin:6px 0 12px;border:0;padding:0}#sv .tl-again[hidden]{display:none}
.tl-sec>div{display:flex;flex-wrap:wrap;gap:8px}`;
  document.head.appendChild(st);
  // a trip begun, or a letter with anything in it, lives in this page alone, its panel open or not: the page doesn't load itself again over it
  if (window.StreamsLoad && StreamsLoad.hold) StreamsLoad.hold("fishLog", () => !!draft || !!L.own || FIELDS.some(([k]) => !!L[k]));
  window.fishLog = {trips, clean, letter};
})();
