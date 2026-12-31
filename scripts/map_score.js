// The fish score's breakdown in the stream popups: it opens under the score while the pointer is on that line on a
// computer, and on a tap on a phone (another tap folds it; a click pins it on a computer). Shared by the area maps
// (map3d.html, inlined by pages.py) and the one-file map (portable.html); it adds its
// own styles. Each reach carries fx (06_map.py fs_parts): the terms scoring.score() combines, which fsParts multiplies
// out as score() does, operation by operation, so the breakdown comes to the score shown:
//   100 × water × (0.30 size + 0.30 thermal + 0.15 gradient + 0.25 remoteness) × burn × trout × heat × channel × warm
//   × acid × none found, capped at 100 and rounded (a half to the even number, as numpy does); thermal = 0.5 water temperature + 0.35 shade
//   + 0.15 north-facing slope; deep, cold water counts as cover where it gives more than the shade (scoring.deep_cover)
// Each line gives what the reach reads, in the popup's own words and imperial units (units.py), and what it adds or
// multiplies. 06_map.py checks that every drawn reach's fx comes to its score, and audit/scripts/fish_breakdown_check.js
// runs this file on every reach of every map.
// The stocked-trout score (stocked.py; the user, 2026-12-01) has its own row under it where a reach has one (ss), with
// its breakdown from sx the same way (ssParts): 100 × flow_s × (0.35 temp_s + 0.20 length + 0.25 size + 0.20 wading)
// × DH × amount (where the state publishes its counts: sf) × burn. The fish score is the maps' wild-trout score: its row is "Wild score".
// <rivers
// The lines between <rivers and rivers> are scoring.RIVER_SCORE's, and pages.py leaves them out of the pages while that is "off". On a stream of over 10
// sq mi shade and slope count less (fx's S: the share that counts, none from 100 sq mi on) and the water's temperature takes their weight. The state's class
// of trout water (fx's L and its key) then closes a part of what is left to 100, less by every term under 1.
// rivers>
(function () {
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const clip = v => Math.min(Math.max(v, 0), 1);
  const num = v => v === undefined || v === "-" ? null : Number(v);
  // units.py's degf and sqmi; a number keeps its unit on its line (\u00a0, a space no line breaks at)
  const degf = c => Math.round(c * 9 / 5 + 32) + "\u00a0°F";
  const sqmi = km2 => { const v = km2 * 0.386102;
    return (v >= 100 ? Math.round(v).toLocaleString("en-US") : v >= 1 ? v.toFixed(1) : v.toFixed(2)) + "\u00a0sq\u00a0mi"; };
  // numpy's round: a half goes to the even number (the score lies between 0 and 100)
  const rint = x => { const f = Math.floor(x), d = x - f; return d > 0.5 ? f + 1 : d < 0.5 ? f : f % 2 ? f + 1 : f; };
  const BROOK = 6;             // scoring.BROOK_SCALE: wild brook trout water's drainage counts six times over
  // <rivers
  const CLASSES = {blue: [0.5, "Wyoming's blue ribbon water"], red: [0.25, "Wyoming's red ribbon water"],       // scoring.CLASS_LIFT, troutdata.CLASSES
                   A: [0.5, "Pennsylvania's Class A wild trout water"], I: [0.5, "Virginia's class I wild trout stream"],
                   II: [0.25, "Virginia's class II wild trout stream"]};
  const way = v => v === 0.5 ? "half" : v === 0.25 ? "a quarter" : Math.round(100 * v) + "%";
  // rivers>

  // fx -> the reach's terms and its score before and after rounding; null for a reach without fx
  function fsParts(p) {
    if (!p || typeof p.fx !== "string" || p.gr == null) return null;
    const t = p.fx.split(" ");
    const r = {W: num(t[0]), S: num(t[1]), wt: num(t[2]), cp: num(t[3]), sp: num(t[4]),
               nn: t[5] === "-" ? null : Number(t[5]) / 100, am: num(t[6]), bm: num(t[7]), gr: p.gr,
               B: 1, H: 1, T: 1, Ch: 1, K: 1, Ac: 1, No: 1, Ba: 1, C: null, A: null, brook: false, tw: false, deep: 0, ft: null};
    // <rivers
    r.seen = 1;
    r.lift = 0;
    t.slice(8).forEach(k => { if (k[0] === "S") r.seen = Number(k.slice(1)); else if (k[0] === "L") r.cls = CLASSES[k.slice(1)]; });
    // rivers>
    t.slice(8).forEach(k => {
      const v = Number(k.slice(1));
      if (k === "t") r.T = 1.2; else if (k === "c") r.Ch = 0.2; else if (k === "b") r.brook = true;
      else if (k === "d") { r.Ch = 0.2; r.chWhy = "nhd"; }        // channels.py: in NHD's canal areas
      else if (k === "u") { r.Ch = 0.2; r.chWhy = "buried"; }     // channels.py: under a city's streets
      else if (k === "x") r.K = 0.5;            // the warm-water gate (scoring.warm_factor)
      else if (k === "v") { r.K = 0.5; r.listed = true; }         // ... by the state's own list of warm waters (statewarm.py)
      else if (k === "a") r.Ac = 0.2;           // measured acid water (scoring.acid_factor, chemistry.py)
      // that year's survey took every fish and found no trout, and none are on record (scoring.none_factor)
      else if (k[0] === "n") { r.No = 0.7; r.noYear = v; }
      else if (k === "f") r.Ba = 1.2;           // native trout above a waterfall (scoring.barrier_factor)
      else if (k === "e") r.Ba = 0.5;           // above a waterfall, no trout on record there (scoring.BARRIER_EMPTY_ON)
      else if (k === "w") r.tw = true; else if (k[0] === "B") r.B = v; else if (k[0] === "H") r.H = v;
      else if (k[0] === "C") r.C = v; else if (k[0] === "A") r.A = v; else if (k[0] === "G") r.gr = v;
      else if (k[0] === "N") r.nn = v; else if (k[0] === "P") r.deep = v; else if (k[0] === "D") r.ft = v;
    });
    // as in scoring.score(), with its fills for an input that is missing: canopy 0, terrain 20, northness 0, approach 0
    const terrain = (r.sp == null ? 20 : r.sp) / 100, canopy = clip((r.cp == null ? 0 : r.cp) / 100);
    r.shadeAll = 1 - (1 - terrain) * (1 - 0.8 * canopy);
    r.shade = clip(r.shadeAll / 0.45);
    r.north = clip(((r.nn == null ? 0 : r.nn) + 0.15) / 0.30);
    r.c1 = r.C != null ? r.C : r.tw ? 1 : clip((25 - r.wt) / 5);
    r.cover = Math.max(r.shade, r.deep);       // deep water as cover, where it beats the shade
    r.thermal = 0.5 * r.c1 + 0.35 * r.cover + 0.15 * r.north;
    // <rivers
    if (r.seen < 1) r.thermal = (1 - 0.5 * r.seen) * r.c1 + r.seen * 0.35 * r.cover + r.seen * 0.15 * r.north;
    // rivers>
    // scoring.GRAD_TOP, BROOK_GRAD_TOP: best 1-8 %, on wild brook trout water 1-12 % (the user's choice, 2026-11-30)
    r.gtop = r.brook ? 12 : 8;
    r.G = clip(1 - Math.max(Math.max(1 - r.gr, r.gr - r.gtop), 0) / 10);
    r.R = clip(((r.am == null ? 0 : r.am) + (r.bm == null ? 0 : r.bm)) / 120);
    r.habitat = 0.30 * r.S + 0.30 * r.thermal + 0.15 * r.G + 0.25 * r.R;
    r.raw = 100 * r.W * r.habitat * r.B * r.T * r.H * r.Ch * r.K * r.Ac * r.No * r.Ba;
    r.x = Math.min(Math.max(r.raw, 0), 100);
    // <rivers
    if (r.cls) {
      r.before = r.x;
      r.lift = r.cls[0] * r.W * r.B * r.H * r.Ch * r.K * r.Ac * r.No * Math.min(r.Ba, 1);
      r.x += (100 - r.x) * r.lift;
    }
    // rivers>
    r.score = rint(r.x);
    return r;
  }

  // points to one decimal that add up to their total to one decimal (the largest remainders take the spare tenths)
  function tenths(vals, total) {
    const fl = vals.map(v => Math.floor(v * 10 + 1e-9));
    let left = Math.round(total * 10) - fl.reduce((a, b) => a + b, 0);
    vals.map((v, i) => [v * 10 - fl[i], i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left > 0) { fl[i]++; left--; } });
    return fl.map(v => (v / 10).toFixed(1));
  }
  const times = v => "× " + String(+v.toFixed(3));
  const face = nn => nn == null ? "aspect unknown" : `faces ${nn > 0.04 ? "north" : nn < -0.04 ? "south" : "east/west or mixed"}`;

  function table(p, r) {
    const hab = 100 * r.habitat;
    const pts = tenths([30 * r.S, 15 * r.c1, 10.5 * r.cover, 4.5 * r.north, 15 * r.G, 25 * r.R], hab);
    const full = [30, 15, 10.5, 4.5, 15, 25];
    // each line: what the reach reads, and a hint where the term falls short of full (left out on the narrowest
    // phones, 360 px and under, with the heading: the breakdown must fit whole between the map's controls there)
    const mins = (r.am == null ? 0 : r.am), ride = (r.bm == null ? 0 : r.bm), sc = r.brook ? BROOK : 1;
    const rows = [
      ["Size", (r.A != null ? `scored on ${sqmi(r.A)}` : sqmi(p.a)) + (r.brook ? ", ×6 as brook trout water" : ""),
       r.S <= 0 ? `none under ${sqmi(1 / sc)}` : r.S < 1 ? `full from ${sqmi(50 / sc)}` : ""],
      ["Water temp", r.tw ? "tailwater: the dam releases cold water" : r.wt == null ? "no estimate" : `about ${degf(r.wt)}`,
       r.c1 >= 1 ? "" : r.c1 <= 0 ? "none from 77\u00a0°F" : "full to 68\u00a0°F, none from 77\u00a0°F"],
      r.deep > r.shade ? ["Cover", `deep water, about ${r.ft}\u00a0ft on average in late summer (${Math.round(100 * r.shadeAll)}%\u00a0shade)`,
       r.cover < 1 ? "full from 1.25\u00a0ft and 68\u00a0°F" : ""] :
      ["Shade", `${Math.round(100 * r.shadeAll)}%: tree canopy\u00a0${r.cp == null ? "?" : r.cp + "%"}, terrain\u00a0` +
       `${r.sp == null ? "?" : r.sp + "%"}`, r.shade < 1 ? "full from 45%" : ""],
      ["Slope", face(r.nn), r.north < 1 ? "full facing north" : ""],
      ["Gradient", +r.gr ? `${(+r.gr).toFixed(1)}%` : "under 0.2%", r.G < 1 ? (r.brook ? "best 1–12% on brook trout water" : "best 1–8%") : ""],
      // (land closed to entry, closedwaters.py: the points stay, as the score does; no time in is given)
      p.shut != null ? ["Remoteness", "no time given: closed to the public", ""]
        : ["Remoteness", `typical approach ${mins}\u00a0min` + (ride > 0 ? `, ${ride} of them ridden, counted twice` : ""),
           r.R < 1 ? "full from 2\u00a0h" : ""]];
    // <rivers
    if (r.seen < 1) {
      full.splice(1, 3, ...[30 - 15 * r.seen, 10.5 * r.seen, 4.5 * r.seen].map(v => +v.toFixed(1)));
      pts.splice(0, 6, ...tenths([30 * r.S, (30 - 15 * r.seen) * r.c1, 10.5 * r.seen * r.cover, 4.5 * r.seen * r.north, 15 * r.G, 25 * r.R], hab));
      const part = `counts ${Math.max(1, Math.round(100 * r.seen))}% as much on a stream this big`;
      if (r.seen > 0) [2, 3].forEach(i => { rows[i][2] = (rows[i][2] ? rows[i][2] + "; " : "") + part; });
      else rows.splice(2, 2, ["Shade", "wide river: shade not counted", ""], ["Slope", "wide river: not counted", ""]);
    }
    // rivers>
    const row = (a, b, c, cls) => `<tr${cls ? ` class="${cls}"` : ""}><td>${a}</td><td>${b}</td><td>${c}</td></tr>`;
    let h = rows.map(([a, b, x], i) => row(a, esc(b) + (x ? `<span class="fsx"> (${esc(x)})</span>` : ""),
                                           `${pts[i]}<span class="fsm"> of ${full[i]}</span>`)).join("") +
      row("Habitat", "", `${hab.toFixed(1)}<span class="fsm"> of 100</span>`, "fss");
    const fl = String(p.fl || "").replace(/^summer: /, "");
    const mult = [["Summer flow", fl, r.W]];
    if (r.T !== 1) mult.push(["Trout", r.No !== 1 ? "designated trout water" : "trout found or trout water", r.T]);
    if (r.B !== 1) mult.push(["Fire", fireWhy(p), r.B]);
    if (r.H !== 1) mult.push(["Heat", "desert heat gate (see Heat)", r.H]);
    if (r.Ch !== 1) mult.push(["Channel", r.chWhy === "nhd" ? "a built channel: NHD maps it as a canal or concrete flood channel"
      : r.chWhy === "buried" ? "buried under the city's streets (culvert or tunnel)" : "a built channel, by its name", r.Ch]);
    // the warm-water gate: summer water estimated at 74 °F or more, with no tailwater, trout survey or wild brook trout
    if (r.K !== 1) mult.push(["Warm water", r.listed ? "the state lists it as warm water, and we have no record of trout here" : `est. ${r.wt == null ? "?" : degf(r.wt)} in summer (see Heat)`, r.K]);
    if (r.Ac !== 1) mult.push(["Acid water", "measured too acid for trout (pH under 5; see Water quality)", r.Ac]);
    if (r.No !== 1) mult.push(["None found", `A survey in ${r.noYear} took all the fish here and found no trout: ${Math.round(100 * (1 - r.No))}\u00a0% off`, r.No]);
    if (r.Ba > 1) mult.push(["Waterfall", "Native trout live above a waterfall here, one that fish can't climb", r.Ba]);
    if (r.Ba < 1) mult.push(["Waterfall", "Above a waterfall that fish can't climb, and no trout are on record up here", r.Ba]);
    h += mult.map(([a, b, v]) => row(a, esc(b), times(v))).join("");
    const half = r.x * 2 === Math.round(r.x * 2) && r.x % 1 !== 0;
    // <rivers
    if (r.lift > 0 && r.before < 100) {
      const up = `+ ${(r.x - r.before).toFixed(1)}`;
      h += row("Trout class", esc(`${r.cls[1]}: ${way(r.lift)} of the way to 100`), up) +
        row("Score", `${hab.toFixed(1)} ${mult.map(m => times(m[2])).join(" ")} = ${r.raw.toFixed(1)}, ${up} = ${r.x.toFixed(1)}` +
            (half ? ", a half rounding to even" : ""), `<b>${p.fs}</b>`, "fsf");
      return `<div class="fsh">How the wild ${esc(p.fs)} is made</div><table>${h}</table>`;
    }
    // rivers>
    h += row("Score", `${hab.toFixed(1)} ${mult.map(m => times(m[2])).join(" ")} = ${r.raw.toFixed(1)}` +
             (r.raw > 100 ? ", capped at 100" : "") + (half ? ", a half rounding to even" : ""), `<b>${p.fs}</b>`, "fsf");
    return `<div class="fsh">How the wild ${esc(p.fs)} is made</div><table>${h}</table>`;
  }

  // ---- the stocked-trout score (stocked.py): sx -> its terms; the season's half-months from its runs of letters
  const CH = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_";
  const MONS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const LASTD = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const SW = [0.35, 0.20, 0.25, 0.20], DHB = 1.2, SFULL = 16;     // stocked.WEIGHTS, DH_BONUS, SEASON_FULL
  const span = (a, b) => { const o = []; for (let h = a; ; h = (h + 1) % 24) { o.push(h); if (h === b) break; } return o; };
  // the fire term is the stronger of the latest fire at the reach and the debris-flow hazard below a recent one (scoring.py)
  const fireWhy = p => /debris-flow hazard/.test(p.burn || "") ? "a recent fire, or the debris-flow hazard below it (see Fire)" : "a fire since 2016 (see Fire)";
  function ssParts(p) {
    if (!p || p.ss == null || typeof p.sx !== "string" || p.gr == null) return null;
    const t = p.sx.split(" ");
    const r = {Q: num(t[0]), Tm: num(t[1]), S: num(t[2]), Wd: num(t[3]), Tc: num(t[4]), how: t[6], dh: false, B: 1, F: 1};
    r.runs = (t[5] || "").split(",").filter(Boolean).map(x => [CH.indexOf(x[0]), CH.indexOf(x[1])]);
    r.hs = new Set(r.runs.flatMap(([a, b]) => span(a, b)));
    t.slice(7).forEach(k => { if (k === "D") r.dh = true; else if (k[0] === "B") r.B = Number(k.slice(1));
                              else if (k[0] === "F") r.F = Number(k.slice(1)); });    // the stocking amount (stocked.AMOUNT)
    r.Ln = Math.min(r.hs.size / SFULL, 1);
    r.habitat = SW[0] * r.Tm + SW[1] * r.Ln + SW[2] * r.S + SW[3] * r.Wd;
    r.raw = 100 * r.Q * r.habitat * (r.dh ? DHB : 1) * r.F * r.B;
    r.x = Math.min(Math.max(r.raw, 0), 100);
    r.score = rint(r.x);
    return r;
  }
  // "Oct 1–Jun 15" for the season's runs of half-months
  const seasonWords = r => r.runs.length === 1 && r.hs.size === 24 ? "all year" : r.runs.map(([a, b]) =>
    `${MONS[a >> 1]} ${a % 2 ? 16 : 1}–${MONS[b >> 1]} ${b % 2 ? LASTD[b >> 1] : 15}`).join(", ");
  function ssTable(p, r) {
    const hab = 100 * r.habitat;
    const pts = tenths([35 * r.Tm, 20 * r.Ln, 25 * r.S, 20 * r.Wd], hab), full = [35, 20, 25, 20];
    const how = r.how === "d" ? "the delayed-harvest window" : r.how === "r" ? "its own stockings" : "when the agency stocks it";
    const rows = [
      ["Water temp", `about ${r.Tc == null ? "?" : degf(r.Tc)} on average in season`, r.Tm < 1 ? "best 50–64\u00a0°F" : ""],
      ["Season", `${seasonWords(r)} (${how})`, r.Ln < 1 ? "full from 8 months" : ""],
      ["Size", sqmi(p.a), r.S <= 0 ? `none under ${sqmi(1)}` : r.S < 1 ? `full from ${sqmi(50)}` : ""],
      ["Wading", `gradient ${+p.gr ? (+p.gr).toFixed(1) + "%" : "under 0.2%"}` + (p.q != null && +p.q > 300 ? `, ${p.qs === "g" ? "" : "about "}${Math.round(+p.q).toLocaleString("en-US")}\u00a0cfs mean` : ""),
       r.Wd < 1 ? "best 0.5–5%, under 300\u00a0cfs" : ""]];
    const row = (a, b, c, cls) => `<tr${cls ? ` class="${cls}"` : ""}><td>${a}</td><td>${b}</td><td>${c}</td></tr>`;
    let h = rows.map(([a, b, x], i) => row(a, esc(b) + (x ? `<span class="fsx"> (${esc(x)})</span>` : ""),
                                           `${pts[i]}<span class="fsm"> of ${full[i]}</span>`)).join("") +
      row("Stocked water", "", `${hab.toFixed(1)}<span class="fsm"> of 100</span>`, "fss");
    const mult = [["In-season flow", "runoff, low water or ice in its season", r.Q]];
    if (r.dh) mult.push(["Delayed harvest", "catch and release keeps the fish", DHB]);
    // the state's published count (stocked.AMOUNT: 170 a mile or fewer × 0.85, 1,550 or more × 1.15)
    if (r.F !== 1) mult.push(["Stocking amount", p.sf || "trout stocked a mile a year", r.F]);
    if (r.B !== 1) mult.push(["Fire", fireWhy(p), r.B]);
    h += mult.map(([a, b, v]) => row(a, esc(b), times(v))).join("");
    const half = r.x * 2 === Math.round(r.x * 2) && r.x % 1 !== 0;
    h += row("Score", `${hab.toFixed(1)} ${mult.map(m => times(m[2])).join(" ")} = ${r.raw.toFixed(1)}` +
             (r.raw > 100 ? ", capped at 100" : "") + (half ? ", a half rounding to even" : ""), `<b>${p.ss}</b>`, "fsf");
    return `<div class="fsh">How the stocked ${esc(p.ss)} is made</div><table>${h}</table>` +
      `<div class="fsk">No remoteness here: stocked fish are put where people reach them.</div>`;
  }
  // the popup's stocked lines: the score (with its breakdown), what the agency says, and the delayed-harvest rule
  // the next planned stocking and a current agency notice (06_map.py sn, sw): shown only while a planned date is still
  // ahead of the viewer (today, in the viewer's own zone) and a notice is under 45 days old
  const isoDay = d => { const z = n => String(n).padStart(2, "0"); return d.getFullYear() + "-" + z(d.getMonth() + 1) + "-" + z(d.getDate()); };
  const dayWords = s => new Date(s + "T12:00:00").toLocaleDateString("en-US", {month: "short", day: "numeric"});
  function planRows(p) {
    const now = new Date(), today = isoDay(now), old = isoDay(new Date(now.getTime() - 45 * 864e5));
    const nx = (Array.isArray(p.sn) ? p.sn : []).filter(x => x && x[0] >= today)[0];
    const nt = (Array.isArray(p.sw) ? p.sw : []).filter(x => x && x[0] >= old)[0];
    return (nx ? `<tr class="nxr"><td>Next stocking</td><td>${esc(dayWords(nx[0]))}<div class="dm">${esc(nx[1])} (planned; dates can change)</div></td></tr>` : "") +
      (nt ? `<tr class="ntr"><td>Notice</td><td class="warn">${esc(nt[2])}<div class="dm">${esc(dayWords(nt[0]))}: ${nt[3] && /^https:\/\//.test(nt[3]) ? `<a href="${esc(nt[3])}" target="_blank" rel="noopener">${esc(nt[1])}</a>` : esc(nt[1])}</div></td></tr>` : "");
  }
  window.ssRow = function (p) {
    if (!p) return "";
    const info = planRows(p) + (p.st ? `<tr class="str"><td>Stocking</td><td>${esc(p.st)}${p.sf ? `<div class="dm">${esc(p.sf)}</div>` : ""}</td></tr>` : "") +
      (p.dh ? `<tr class="dhr"><td>Delayed harvest</td><td>${esc(p.dh.replace(/^Delayed harvest /, ""))}</td></tr>` : "");
    if (p.ss == null) return info;
    const r = ssParts(p), head = `<b class="fsn">${esc(p.ss)}</b> · stocked trout${r && r.dh ? ", delayed harvest" : ""}`;
    if (!r) return `<tr><td>Stocked score</td><td>${head}</td></tr>` + info;
    return `<tr class="fsr ssr" onclick="fsTap(this)" onmouseenter="fsFit(this)"><td>Stocked score</td><td>${head}` +
      `<span class="fsi" title="How the score is made">ⓘ</span><div class="fsb">${ssTable(p, r)}</div></td></tr>` + info;
  };

  // the popup's wild score line ("Wild score": the fish score), with the breakdown under it where the reach has its
  // terms; then the stocked score's lines where the reach has them
  window.fsRow = function (p) {
    const head = `<b class="fsn">${esc(p.fs)}</b>${p.rk != null ? ` · ahead of ${esc(p.rk)}% of reaches here` : ""}`;
    const r = fsParts(p);
    if (!r) return `<tr class="fwr"><td>Wild score</td><td>${head}</td></tr>` + window.ssRow(p);
    return `<tr class="fsr fwr" onclick="fsTap(this)" onmouseenter="fsFit(this)"><td>Wild score</td><td>${head}` +
      `<span class="fsi" title="How the score is made">ⓘ</span><div class="fsb">${table(p, r)}</div></td></tr>` + window.ssRow(p);
  };
  // a tap or click: open or fold, place it, and tell the page (map3d.html places the popup again)
  window.fsTap = tr => {
    tr.classList.toggle("open");
    fsFit(tr);
    document.dispatchEvent(new CustomEvent("fs-toggle", {detail: tr}));
  };
  // under the line; above it where its foot would be off the screen or under a control or panel and its head is seen
  // above (the 3D map's popups don't pan into view: on a phone one opened low on the screen hid the breakdown)
  window.fsFit = tr => {
    const b = tr.querySelector(".fsb"), pp = tr.closest(".pp");
    if (!b || !pp) return;
    b.style.top = "";
    const hidden = getComputedStyle(b).display === "none";
    if (hidden) b.style.display = "block";
    const seen = (x, y) => { const e = document.elementFromPoint(x, y); return !!e && b.contains(e); };
    let box = b.getBoundingClientRect();
    if (!(seen(box.left + 6, box.bottom - 3) && seen(box.right - 6, box.bottom - 3))) {
      b.style.top = (tr.getBoundingClientRect().top - pp.getBoundingClientRect().top - box.height - 6) + "px";
      box = b.getBoundingClientRect();
      if (!(seen(box.left + 6, box.top + 3) && seen(box.right - 6, box.top + 3))) b.style.top = "";
    }
    if (hidden) b.style.display = "";
  };
  window.fsParts = fsParts;
  window.ssParts = ssParts;

  if (typeof document !== "undefined" && !document.getElementById("fs-style")) {
    const st = document.createElement("style");
    st.id = "fs-style";
    st.textContent = ".pp{position:relative}.fsr{cursor:pointer}.fsr .fsn{text-decoration:underline dotted #8a929c;" +
      "text-underline-offset:2px}.fsi{color:#1864ab;margin-left:5px}" +
      ".fsb{display:none;position:absolute;left:-2px;right:-2px;z-index:20;margin-top:3px;background:#fff;" +
      "border:1px solid #cfd6de;border-radius:7px;box-shadow:0 4px 14px rgba(0,0,0,.22);padding:6px 8px 5px;" +
      "color:#1d1d1f;font-size:12px;line-height:1.35;cursor:pointer;text-align:left}" +
      "@media (hover:hover){.fsr:hover .fsb{display:block}}.fsr.open .fsb{display:block}" +
      ".fsb .fsh{font-weight:600;margin-bottom:2px}.pp .fsb table{width:100%;border-collapse:collapse;margin:0}" +
      ".pp .fsb td{padding:1px 6px 1px 0;vertical-align:top;color:#1d1d1f;white-space:normal}" +
      ".pp .fsb td:first-child{color:#6b7280;white-space:nowrap}" +
      ".pp .fsb td:last-child{text-align:right;white-space:nowrap;padding-right:0;font-variant-numeric:tabular-nums}" +
      ".fsb .fsm{color:#8a929c;font-size:11px}.fsb .fsk{color:#6b7280;font-size:11px;margin-top:3px}.fsb tr.fss td,.fsb tr.fsf td{border-top:1px solid #e3e7ec;padding-top:2px}" +
      ".fsb tr.fsf td{padding-bottom:0}" +
      // the narrowest phones (320 px): no hints or heading, a smaller face, so the whole breakdown fits on the screen
      "@media (max-width:360px){.fsb .fsx,.fsb .fsh{display:none}.fsb{font-size:11px;padding:5px 6px 4px}" +
      ".fsb .fsm{font-size:10px}.pp .fsb td{padding-right:4px}}";
    document.head.appendChild(st);
  }
})();
