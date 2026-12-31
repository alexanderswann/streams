// What are you after? (the user, 2026-12-29: "different scores on each stream for different species or groups of fish ... it tells you
// what kind of trout you are likely to find there, i want to be able to sort the streams by size of fish and likely species"). All of it
// comes from troutkinds.py; this file only words and draws it:
//   - two scores more in the legend's choice: Native (wild native trout, small) and Bigger (browns and rainbows), beside All trout
//     (the fish score, as it always was), Stocked and Best;
//   - one kind alone, in a second row of the choice: Brook, Brown, Rainbow, Cutthroat, those this map can tell apart better than the fish score
//     does (troutkinds.kind_score; the user, 2026-12-29 and 30: "separate fish scores for different types of trout"). The score is how good the creek is
//     for that kind; how sure we are that it lives there stands beside it in words: Known here, Very likely, Likely, Possible;
//   - on a creek's card "What you are likely to find", a row a kind: how likely, wild or stocked, the usual size, what is on record,
//     its score. A tap on the card's score opens it;
//   - for the page's creek list (map_list.js): what a row says of the kinds asked for, and the size its creeks sort by.
// A reach carries "ns" and "bs" (the scores) and "tk", its rows: "kind;word;origin;size;low;high;big;score;records" joined by "|".
// Taken by map_filter.js (score, scoreOf), map3d.html (colours, legend, init) and map_shell.js (card), each by a line of its own.
window.troutKinds = (function () {
  "use strict";
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const NAME = {b: "Brook trout", n: "Brown trout", r: "Rainbow trout", c: "Cutthroat trout", d: "Redband trout", s: "Stocked trout"};
  const WORD = {v: ["Very likely", 4], l: ["Likely", 3], p: ["Possible", 2], u: ["Unlikely", 1], x: ["Not known", 0]};
  const FROM = {n: "wild, native", w: "wild", u: "wild or stocked, not known", s: "stocked", e: ""};
  const KEY = {n: "ns", g: "bs", kb: "kb", kn: "kn", kr: "kr", kc: "kc"};      // a choice's column on the reaches (k + the kind's letter: that kind alone)
  const one = k => (k || "").length === 2 ? k[1] : "";
  const CH = [["", "All trout"], ["n", "Native"], ["g", "Bigger"], ["s", "Stocked"], ["b", "Best"]];
  let o = null, meta = {};

  // a score that isn't better than the fish score on this map isn't offered; nor either on a map built before the kinds were
  const off = k => !!KEY[k] && (one(k) ? !(meta.one || "").includes(one(k)) : !meta.native || !!(meta.off || {})[k]);
  const has = k => !!KEY[k] && !off(k);
  const of = (p, k) => { const v = p[KEY[k]]; return v == null ? null : +v; };
  const expr = k => has(k) ? ["to-number", ["get", KEY[k]], -1] : null;
  // a half-month's colours: the score as that half-month rates the reach for all trout (hm: the calendar's x the fish score)
  const cal = (k, hm) => has(k) ? ["min", 100, ["*", ["max", 0, hm], ["/", ["max", 0, expr(k)], ["max", 1, ["to-number", ["get", "fs"], 0]]]]] : null;

  // ---- the words ----
  const inch = v => { const h = Math.round(v * 2) / 2, w = Math.floor(h); return (w || "") + (h > w ? "½" : ""); };
  // the kinds that "Bigger" is about on this map, and in words
  const big = () => meta.big || "nr", word = k => NAME[k].replace(/ trout$/i, "").toLowerCase();
  const bigs = (one, and) => [...big()].map(k => word(k) + (one ? "" : "s")).join(", ").replace(/, ([^,]*)$/, ` ${and} $1`);
  const rows = p => (p.tk || "").split("|").filter(Boolean).map(t => { const f = t.split(";");
    return {k: f[0], w: f[1] || "x", o: f[2] || "e", s: +f[3] || 0, lo: +f[4] || 0, hi: +f[5] || 0, big: +f[6] || 0, v: f[7] === "" ? null : +f[7], ev: (f[8] || "").split(",").filter(Boolean), x: f[9] || ""}; });
  const nameOf = r => r.x && r.k === "c" ? r.x : NAME[r.k];
  // a record in words: "s2018:11" a survey found 11, "z1997" a survey of all fish found none, "p2023" a photo, "d" DNA, "f2026" stocked,
  // "j" the states' trout samples of 2001 to 2012 found some, "i" found other trout alone, "m2024:2078" measured on this creek,
  // "l" + w (the state's wild trout list), n (native range), t (named among a water's fish), k (expected) + ":" + whose
  // (whose list, in plain words: the agencies' short names mean nothing to most)
  const WHOSE = [[/VA DWR/, "Virginia"], [/PFBC/, "Pennsylvania"], [/WGFD/, "Wyoming"], [/IDFG|StreamNet/, "Idaho"], [/CT DEEP/, "Connecticut"], [/MassWildlife/, "Massachusetts"], [/NCWRC/, "North Carolina"],
    [/ODFW/, "Oregon"], [/WDFW|SWIFD/, "Washington"], [/CDFW/, "California"], [/WVD|WV D/, "West Virginia"], [/GRSM/, "the national park"], [/EBTJV/, "the brook trout joint venture"], [/^range-wide|^\d{4}$/, "the states' biologists"]];
  const whose = x => (WHOSE.find(w => w[0].test(x || "")) || [0, x && !/^the state/.test(x) ? x : "the state"])[1], up = t => t[0].toUpperCase() + t.slice(1);
  function said(e, k) {
    const m = /^([a-z]+?)(\d{4})?(?::(.*))?$/.exec(e) || [], [, c, y, x] = m, it = NAME[k].toLowerCase(), who = whose(x);
    return {s: `A survey in ${y} found ${x ? (+x).toLocaleString("en-US") + " of them" : "them"}.`, z: `A survey in ${y} found none.`, p: `Seen by an angler in ${y}; a photo can't tell wild from stocked.`,
      c: `Caught by an angler in ${y}.`, d: `Their DNA was in the water in ${y}.`, f: `The state stocked some, last in ${y}.`,
      lw: `On ${who}'s list of wild ${it} streams.`, ln: `Native ${it} water, says ${who}.`, lt: up(`${who} names them among this water's fish.`), lk: up(`${who} expects them in this area; no list of this creek's own.`),
      j: "Found by the state's trout samples of 2001 to 2012.", i: "The state's trout samples of 2001 to 2012 found other trout here, but none of these.",
      a: +x >= 10 ? "No survey on file of this creek, or within 10 miles." : `No survey of this creek on file; the nearest is ${+x < 1 ? "under a mile" : +x === 1 ? "about a mile" : `about ${x} miles`} away.`,
      o: "The surveys on file here say nothing of them.",
      e: up(`${bigs(0, "or")} are likely here, but which of them isn't known.`),
      r: `Wyoming counts ${x} pounds of trout a mile here, all kinds together.`}[c]?.replace("  ", " ") || "";
  }
  const none = " Worked out from its water and from creeks nearby.", why = r => { const e = r.ev.find(x => /^(a:|o$)/.test(x)); return e ? said(e, r.k) : "The surveys on file are too few to say."; };
  const dots = r => `<span class="tk-d" aria-hidden="true">${[1, 2, 3, 4].map(i => `<i${i <= WORD[r.w][1] ? ' class="on"' : ""}></i>`).join("")}</span>`;
  // a row's number is its kind's own score, the one its choice colours the map by; on a map where that kind has none, the one of all
  // the bigger kinds together, and it says so
  const chip = (v, k) => v == null ? "" : `<span class="tk-c"><b class="tk-v" style="background:${o ? o.col(v) : "#495057"}">${Math.round(v)}</b>${k && meta.one && k !== "s" && has("g") && !has("k" + k) && big().includes(k) ? "<small>Bigger</small>" : ""}</span>`;
  // (the size: measured on this creek, else told from its water, else nothing: the card says once which aren't known)
  function size(r) {
    if (!r.s) return "";
    if (r.k === "s") return `About <b>${inch(r.s)} in</b>, mostly ${inch(r.lo)} to ${inch(r.hi)} in: stocked trout measured in this state's surveys`;
    const lo = inch(r.lo), hi = inch(r.hi), m = r.ev.map(e => /^m(\d{4})(?::(\d+))?$/.exec(e)).find(Boolean);
    if (m) return `<b>${inch(r.s)} in</b> on average${r.lo ? `, most ${lo} to ${hi} in` : ""}: measured here in ${m[1]}${m[2] ? ` (${(+m[2]).toLocaleString("en-US")} fish${+m[2] < 20 ? "; so few count for less in the score" : ""})` : ""}`;
    return `About <b>${inch(r.s)} in</b> on average${lo !== hi ? `; ${lo} to ${hi} in on most creeks like it` : ", as on most creeks like it"}${r.big ? `. A good one: ${inch(r.big)} in or more` : ""}`;
  }
  // a creek in one line: its likeliest kinds
  function brief(rs, of) {                                // (of: the kinds asked about)
    if (of) rs = rs.filter(r => of.includes(r.k));
    const top = rs.filter(r => r.k !== "s" && (r.w === "v" || r.w === "l")), st = rs.find(r => r.k === "s"), w = r => (r.o === "n" || r.o === "w" ? "wild " : "") + nameOf(r).replace(/ [Tt]rout$/, "").replace(/^[A-Z](?=[a-z]+$)/, c => c.toLowerCase());
    const t = top.length ? top.slice(0, 3).map(w).join(", ") + " trout" : "";
    // (none likely by itself, but one or the other of the bigger kinds is)
    const one = t ? null : rs.find(r => r.w === "p" && r.ev.includes("e"));
    if (one) return `Likely ${bigs(1, "or")} trout` + (st ? "; stocked too" : "");
    // (none likely: a kind that a survey found here or the state lists)
    const maybe = t ? null : rs.find(r => r.w === "p" && r.ev.some(e => /^(s\d|j$|m\d|l[wnt]:|P$)/.test(e))) || (of && rs.find(r => r.w === "p"));
    // (nor that: the kinds that are possible there by its water)
    const may = t || maybe ? [] : rs.filter(r => r.w === "p" && r.k !== "s").slice(0, 2).map(r => w({...r, o: "-"}));
    return [t ? t[0].toUpperCase() + t.slice(1) : maybe ? `Possibly ${w(maybe)} trout` : may.length ? `Possibly ${may.join(" or ")} trout` : "", st ? (t || maybe || may.length ? "stocked too" : "Stocked trout") : ""].filter(Boolean).join("; ") || "Which trout: not known";
  }

  // ---- the card's row "Trout?" (map_rows.js), from the same rows as the section ----
  const isWild = r => r.o === "n" || r.o === "w", LET = {B: "b", N: "n", R: "r", C: "c"};
  // whether every kind of a survey's find (map_filter.js's letters) is wild here, as the section says it
  const allWild = (p, cs) => { const rs = rows(p); return cs.length > 0 && [...cs].every(c => rs.some(r => r.k === LET[c] && isWild(r))); };
  // the kinds likely here though nobody found them, in words ("wild brook trout"; "": none)
  const likely = p => { const rs = rows(p).filter(r => r.k !== "s" && (r.w === "v" || r.w === "l")).slice(0, 2); if (!rs.length) return "";
    return (rs.every(isWild) ? "wild " : "") + rs.map(r => nameOf(r).replace(/ [Tt]rout$/, "").replace(/^[A-Z](?=[a-z]+$)/, c => c.toLowerCase())).join(" and ") + " trout"; };
  // the answer where the score chosen is about some kinds alone [dot, word, rest]: the likeliest of them, with what is on record; null: ask about all trout
  const RANK = "vlpux";
  function answer(p, k) {
    const a = told(p, k); return a && window.creekRows ? [a[0], a[1], creekRows.kind(a[1], a[2])] : a;        // (two lines of a phone: map_rows.js)
  }
  function told(p, k) {
    if (!about_[k] || k !== "s" && !has(k)) return null;
    const it = k === "n" ? natives() : k === "g" ? bigs(0, "or") : k === "s" ? "stocked trout" : NAME[one(k)].toLowerCase(), cap = s => s[0].toUpperCase() + s.slice(1);
    const r = rows(p).filter(about_[k]).sort((a, b) => RANK.indexOf(a.w) - RANK.indexOf(b.w))[0];
    if (k === "s") return r ? ["yes", "Stocked", r.x ? "and fished " + r.x.replace("–", " to ") : "by the state's list"] : null;      // (else the general answer: it says a stocking, or that nothing is on record)
    if (!r) return ["unknown", "Not known.", `Nothing on record of ${it} here`];
    const Y = c => Math.max(0, ...r.ev.map(e => +((new RegExp(`^${c}(\\d{4})`)).exec(e) || [])[1] || 0)), n = nameOf(r) === NAME[r.k] ? NAME[r.k].toLowerCase() : nameOf(r), N = cap((isWild(r) ? "wild " : "") + n);
    const s = Math.max(Y("s"), Y("m")), z = Y("z");
    // (a find says yes only where the section holds the kind likely today too: else its word stands, with the find beside it)
    // (red only where a survey looked and found none: "unlikely" by the water alone is an estimate, and no survey never counts against a creek)
    const word = [r.w === "x" ? "unknown" : r.w === "u" && z > s ? "no" : "maybe", WORD[r.w][0] + "."];
    if (s) return z > s ? [...word, `${N} in ${s}, none in ${z}`] : "vl".includes(r.w) ? ["yes", "Yes.", `${N} found, ${s}`] : [...word, `${N} found, ${s}`];
    const e = Y("d") ? `DNA in the water, ${Y("d")}` : z ? `none in a ${z} survey` : Y("c") ? `caught by an angler, ${Y("c")}` : Y("p") ? `seen by an angler, ${Y("p")}` : r.ev.some(x => /^lw/.test(x)) ? "on a list of wild streams"
      : r.ev.includes("j") ? "in the state's samples of 2001 to 2012" : r.ev.some(x => /^l[nt]/.test(x)) ? "named by the state" : Y("f") ? `last stocked in ${Y("f")}` : r.ev.includes("e") ? "which kind isn't known" : r.ev.includes("i") || r.ev.includes("o") ? "no survey here names them" : r.ev.some(x => /^a:/.test(x)) ? "no survey here" : r.w === "x" ? "too little to go on" : "by its water";
    return [...word, `${r.ev.includes("e") ? cap(bigs(1, "or") + " trout") : N}: ${e}`];
  }

  // ---- the card (map_shell.js, once it has built it): its badge for the chosen score, and the section ----
  const badge = (p, k) => has(k) && of(p, k) != null ? [Math.round(of(p, k)), one(k) ? word(one(k)).toUpperCase() : k === "n" ? "NATIVE" : "BIGGER"] : null;
  // (one kind chosen, and not known whether it lives there: gray on the map, no number on the card either)
  const blank = (p, k) => one(k) && has(k) && of(p, k) == null ? ["?", word(one(k)).toUpperCase()] : null;
  const full_ = rs => rs.filter(r => r.w !== "u" && r.w !== "x" || r.k === "s");
  function card(pp, p) {
    const rs = rows(p), hd = pp.querySelector(".sh-hd");
    if (!rs.length || !hd) return;
    const full = full_(rs), ns = full_(rs).filter(r => !r.s), un = rs.filter(r => r.w === "u" && r.k !== "s"), nk = rs.filter(r => r.w === "x" && r.k !== "s");
    // (no survey of this creek: said once where it holds for more than one kind)
    const far = full.filter(r => r.k !== "s").map(r => r.ev.find(e => /^a:/.test(e))).filter(Boolean), once = far.length > 1 ? far[0] : null;
    const list = a => a.map(r => nameOf(r) === NAME[r.k] ? NAME[r.k].toLowerCase() : nameOf(r)).join(", ").replace(/, ([^,]*)$/, " and $1");
    const d = document.createElement("details");
    d.className = "sh-sec tk";
    d.innerHTML = `<summary>What you are likely to find<span class="v"></span></summary><div>` + full.map(r =>
      `<div class="tk-r"><div class="tk-h"><div><b class="tk-n">${esc(nameOf(r))}</b><span class="tk-w">${r.k === "s" ? (r.x ? "Stocked and fished " + esc(r.x.replace("–", " to ")) : "On the state's stocking list") : WORD[r.w][0]}${r.k === "s" ? "" : dots(r)}${FROM[r.o] && r.k !== "s" ? `<em>${FROM[r.o]}</em>` : ""}</span></div>${chip(r.v, r.k)}</div>` +
      `${size(r) ? `<div class="tk-s">${size(r)}</div>` : ""}<div class="tk-e">${esc(r.ev.filter(e => e !== once).sort((a, b) => (b === "e") - (a === "e")).map(e => said(e, r.k)).filter(Boolean).join(" ") + (r.k !== "s" && !r.ev.some(e => !/^(a:|o$|r:|e$)/.test(e)) ? none : ""))}</div></div>`).join("") +
      (once ? `<div class="tk-l">${esc(said(once, full[0].k))}</div>` : "") + (un.length ? `<div class="tk-l"><b>Unlikely:</b> ${esc(list(un))}.</div>` : "") + (nk.length ? `<div class="tk-l"><b>Not known:</b> ${esc(list(nk))}. ${esc([...new Set(nk.map(why))].join(" "))}</div>` : "") +
      (ns.length ? `<div class="tk-l"><b>Size not known:</b> ${esc(list(ns))}. ${ns.every(r => r.o === "u") ? "Wild and stocked fish can't be told apart here." : "Too few of them are measured in this region."}</div>` : "") +
      `<div class="tk-f">In our tests on creeks kept back, "very likely" was right 9 times in 10, "likely" 7 in 10, and "unlikely" was wrong about 1 in 10.${full.some(r => r.s) ? " Sizes are averages of fish of 4 in and longer." : ""}</div></div>`;
    const at = pp.querySelector(":scope > details.sh-sec");
    pp.insertBefore(d, at);
    const b = hd.querySelector(".sh-badge");
    b.setAttribute("role", "button"); b.tabIndex = 0; b.setAttribute("aria-label", `${b.textContent}: what you are likely to find`);
    const go = () => { d.open = true; d.scrollIntoView({block: "start", behavior: "smooth"}); };
    b.onclick = go; b.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
    const line = document.createElement("button");
    line.type = "button"; line.className = "tk-b"; line.textContent = brief(rs); line.onclick = go;
    hd.querySelector(".sh-hx").appendChild(line);
  }

  // ---- the legend's words ----
  const natives = () => meta.native || "native trout";
  const same = k => meta.native === "brook trout" && has("n") && has("kb") && (k === "n" || k === "kb");
  const about = k => one(k) ? `${NAME[one(k)]} alone: how likely they are, ${one(k) === "b" ? "and how good the water is for them" : "how big they run and how good the water is"}. ${same(k) ? "The same as Native here: brook trout are this map's native trout. " : ""}Gray can also mean not known. ` : k === "n" ? `Wild ${natives()}: how likely, and how good the water is for them. Most are small. ` : k === "g" ? `${bigs(0, "and").replace(/^./, c => c.toUpperCase())}, wild or stocked fish that stayed. How surely they live there sets how high a creek can score; then their size, measured where somebody did, else told by the size of the creek. ` : "";
  const title = k => one(k) ? NAME[one(k)].toLowerCase() + " score" : k === "n" ? "native trout score" : k === "g" ? "bigger trout score" : null;

  // ---- for the creek list (map_list.js) ----
  // t: a stretch's kinds in short (troutkinds.short): "bvn12 nPw s-s20"; k: the score chosen. of: which kinds that score is about
  const about_ = {n: r => "bcd".includes(r.k), g: r => big().includes(r.k), s: r => r.k === "s", ...Object.fromEntries([..."bnrc"].map(c => ["k" + c, r => r.k === c]))};
  const short = t => (t || "").split(" ").filter(Boolean).map(q => ({k: q[0], w: "PMEF".includes(q[1]) ? "p" : q[1].toLowerCase(), found: "VLM".includes(q[1]), o: q[2], s: (+q.slice(3) || 0) / 2, ev: "EF".includes(q[1]) ? ["e"] : "PM".includes(q[1]) ? ["P"] : [], m: "MF".includes(q[1]), x: ""}));
  function line(t, k) {
    // one kind asked for: how sure, wild or stocked
    const r = one(k) && short(t).find(about_[k]);
    if (r) return (r.w === "p" ? r.ev.includes("P") ? "Possible, on record here" : "Possible" : r.found ? "Known here" : WORD[r.w][0]) + (r.o === "n" || r.o === "w" ? ", wild" : r.o === "u" ? ", wild or stocked" : "");
    const b = brief(short(t), k === "n" ? "bcd" : k === "g" ? big() : ""), m = k === "s" && /^(.*); stocked too$/.exec(b);
    return m ? `Stocked; ${m[1][0].toLowerCase() + m[1].slice(1)} too` : b;                 // (Stocked asked for: that first)
  }
  // the size a creek sorts by: the biggest of its kinds asked for that are likely there, or were measured there
  const inches = (t, k) => Math.max(0, ...short(t).filter(r => (!about_[k] || about_[k](r)) && (r.w === "v" || r.w === "l" || r.k === "s" && k === "s" || r.m)).map(r => r.s)) || null;
  // whether a stretch belongs in the list for the score chosen: one of its kinds is possible there at least
  const fits = (t, k) => !KEY[k] || short(t).some(about_[k]);
  // the choice's second row: one kind alone
  const ones = () => [...(meta.one || "")].map(c => ["k" + c, NAME[c].replace(/ trout$/, "")]);
  const nameOne = k => one(k) && has(k) ? NAME[one(k)].toLowerCase() : "";
  const choose = k => { streamFilter.setScore(k); o.restyle(); };

  // ---- the styles ----
  const css = `.sh-badge[role=button]{cursor:pointer}
.tk-b{display:block;border:0;background:none;padding:3px 0;margin:0;font:600 14px/1.3 system-ui,-apple-system,sans-serif;color:#1864ab;text-align:left;cursor:pointer}
.sh-card details.tk{scroll-margin-top:22px}
.tk-r{padding:11px 0;border-top:1px solid #edf0f2}.tk-r:first-child{border-top:0;padding-top:2px}
.tk-h{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.tk-n{display:block;font-size:16px;line-height:21px}.tk-w{display:flex;flex-wrap:wrap;align-items:center;gap:3px 8px;font-size:14px;line-height:19px}.tk-w em{font-style:normal;color:#495057}
.tk-d{display:inline-flex;gap:3px}.tk-d i{width:8px;height:8px;border-radius:4px;background:#d3dae0}.tk-d i.on{background:#3a4fb0}
.tk-c{flex:none;text-align:center}.tk-c small{display:block;font-size:12px;line-height:16px;color:#495057}.tk-v{display:block;min-width:40px;padding:4px 0;border-radius:8px;color:#fff;text-align:center;font-size:16px;line-height:21px}
.tk-s{font-size:14px;line-height:20px;margin-top:4px}.tk-e,.tk-l,.tk-f{font-size:13px;line-height:18px;color:#495057;margin-top:3px}.tk-l{margin-top:8px}.tk-f{margin-top:10px;color:#5c666f}
`;
  function init(opt) {
    o = opt; meta = ((o.D || {}).lbl || {}).kinds || {};
    const k = window.streamFilter ? streamFilter.score() : ""; if (k && off(k)) streamFilter.setScore("");       // (a link from a map that offers it)
    const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
  }
  return {choices: () => CH.filter(c => !off(c[0])), ones, nameOne, has, of, expr, cal, badge, blank, answer, likely, allWild, card, title, about, init, rows, brief, said, line, inches, inch, fits, choose, LINK: {n: "native", g: "bigger", kb: "brook", kn: "brown", kr: "rainbow", kc: "cutthroat"}};
})();
