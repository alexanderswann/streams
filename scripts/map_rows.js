// The creek card's four answers (the user, 2026-12-30, "Yes, build it"): Trout? Can I fish it? This season? How far? Each is a dot, a word
// and a few words more, on two lines of a phone at most, and a tap on it opens what the card says in full. This file holds the short
// words and nothing else: map_shell.js gives it what it has already worked out for the long ones, so that a row can't say anything
// the long card doesn't, and puts the rows on the card. What else the card says and where it stands: docs/creek-card.md, held by
// tests/test_creek_card.py.
//   an answer   [dot, the word, the rest]
//   dot         yes (green), maybe (amber: read on first), no (red), unknown (an empty gray ring). It never says anything the word doesn't.
// Never "no" where nothing is on record; "you may fish here" is never said: what we know is whose land it is.
window.creekRows = (function () {
  "use strict";
  const FULL = 60;            // letters that two lines of a row hold on a phone, beside "Can I fish it?" (looked at in the browser)
  const up = s => s.replace(/^./, m => m.toUpperCase()), low = s => /^[A-Z][a-z']*(?=[ ,;:]|$)(?! [A-Z])/.test(s) ? s[0].toLowerCase() + s.slice(1) : s;      // ("National Forest Permit" stays)
  const mins = m => m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`;

  // a sentence's beginning that says a whole thing in at most n letters: to its full stop, else to a comma; "" where none does.
  // What it leaves out is never an exception to it: that is said
  function gist(t, n) {
    t = String(t || "").replace(/\s*\([^)]*\)/g, "").replace(/^(?:⚠\s*)+/, "").trim();
    const s = (/^(.+?[.!?])(?=\s+[A-Z“"]|$)/.exec(t) || [0, t])[1].replace(/\.$/, "");
    if (s.length <= n) return s;
    const cut = [...s.matchAll(/[,;] /g)].map(m => m.index).filter(i => i > 8 && i <= n).pop();
    if (!cut) return "";
    const left = /\b(?:except|unless|but)\b/.test(s.slice(cut)) ? "; with exceptions" : "";
    return s.slice(0, cut).length + left.length <= n + 6 ? s.slice(0, cut) + left : "";
  }

  // a rule that comes and goes by the year, said for today: "Winter range: closed to everyone from Dec 1 to May 1" -> [its words without
  // the dates, "May 1"], the end from its own dates (to: "05-01") or from its words
  const MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
  function dated(x) {
    const to = /^(\d\d)-(\d\d)$/.exec(x.to || ""), said = /\buntil ([A-Z][a-z]{2} \d+)/.exec(x.t);
    return [x.t.replace(/ from [A-Z][a-z]{2} \d+ to [A-Z][a-z]{2} \d+/, ""), to ? `${MON[+to[1] - 1]} ${+to[2]}` : said ? said[1] : ""];
  }

  // a permit, pass or fee by its name, from the agency's own sentence (data/access_rules.csv). [what the sentence holds, its short name]
  const PERMIT = [[/from other states need an? (National Forest stamp)/, m => `${m[1]} for out-of-state anglers`, "stamp for out-of-state anglers"], [/\blicense\b.*\bor an? (access permit|lands pass) is needed/i, m => `Fishing license or ${m[1].toLowerCase()} needed`],
    [/needs a (lands pass)/i, () => "Lands pass or fishing license needed"], [/\btribal permit\b/i, () => "Tribal permit needed"], [/park's own fishing permit/, () => "The park's fishing permit needed"],
    [/\blandowner permit\b/i, m => "Landowner permit needed"], [/\b((?:[A-Z][a-z]+ )+(?:Permit|Pass))\b/, m => `${m[1]} needed`], [/\b(ParkPass)\b/, m => `${m[1]} needed to park`],
    [/\bparking tag\b/i, () => "Parking tag needed"], [/\bparking permit\b/i, () => "Parking permit needed"], [/\bentrance (pass|fee)\b/i, m => `Entrance ${m[1].toLowerCase()}`],
    [/\bparking fee\b|\bday parking\b|\bpay to park\b/i, () => "Parking fee"], [/\bcharge[sd]?\b|\bfee\b/i, () => "Entrance fee"]];
  // [the name, a shorter one where there is no room for it]
  const permitName = t => { for (const [re, f, b] of PERMIT) { const m = re.exec(t); if (m) { const n = f(m); return [n, b || (/\bfee$/.test(n) ? "entrance or parking fee" : "permit or pass needed")]; } } return ["Permit or pass needed", "permit needed"]; };

  // the parts that fit beside the word, the first ones first (a part may be [its words, shorter ones]); what doesn't fit isn't dropped in
  // silence: "; more"
  function fit(word, parts) {
    parts = parts.filter(Boolean).map(x => Array.isArray(x) ? x : [x]);
    let t = "", k = 0;
    const put = s => t ? t + "; " + low(s) : word.endsWith(".") ? up(s) : s, room = n => word.length + 1 + n.length + (k < parts.length - 1 ? 6 : 0) <= FULL;
    for (; k < parts.length; k++) { const n = parts[k].map(put).find(room); if (!n) break; t = n; }
    return k < parts.length ? (t ? t + "; more" : "Read the rules first") : t;
  }
  // of several ways to say it, the first that fits
  const best = (word, xs) => xs.find(x => word.length + 1 + x.length <= FULL) || xs[xs.length - 1];
  // what is on record of one kind (map_kinds.js answer): a long name ("Wild Snake River cutthroat trout") goes without "trout", then the record in fewer words
  function kind(word, t) {
    const a = t.replace(/ trout(?=[:, ]|$)/, ""), b = a.replace("in the state's samples of 2001 to 2012", "state samples, 2001–2012").replace("no survey here names them", "not named here").replace("DNA in the water", "DNA here").replace(" by an angler", "").replace("last stocked in", "stocked").replace("which kind isn't known", "kind not known").replace("too little to go on", "little to go on").replace("on a list of wild streams", "on a list").replace(/none in a (\d{4}) survey/, "none in $1");
    return best(word, [t, a, b, b.replace(/^Wild (.)/, (m, c) => c.toUpperCase()).replace("state samples", "samples")]);         // (that it is wild: the section behind the row says it)
  }

  // ---- Trout? ----
  // Where the score chosen is about some kinds alone, map_kinds.js answer() says it; else this, from the records on file (x: map_shell.js
  // proofParts). likely: the kinds that map_kinds.js holds likely here, in words ("wild brook trout"; "": none); wild(letters): all of them wild
  function proof(x, likely, wild) {
    const {q, names, own, near} = x, say = (dot, word, ...ways) => [dot, word, best(word, ways.flat())];
    // the species of a find, and in fewer words where they are many: ["Brook, brown and rainbow trout", "3 kinds of trout"]
    const fish = cs => { const n = names(cs); return !n ? ["trout"] : [...cs].length > 1 ? [n, `${[...cs].length} kinds of trout`] : [n]; };
    const y = t => t.slice(0, 4), sp = t => fish(t.slice(4)), also = "k" in q ? "; also stocked" : "", none = q.x ? `a ${q.x} survey found none` : "", seen = `seen here${q.i ? " in " + q.i : ""}`;
    if (q.f) return none ? say("maybe", "Not sure.", sp(q.f).map(n => `${up(n)} in ${y(q.f)}, none in ${q.x}`))
      : say("yes", "Yes.", sp(q.f).map(n => `${wild(q.f.slice(4)) ? "Wild " + n : up(n)} found, ${y(q.f)}${also}`));
    if (q.d) return none ? say("maybe", "Not sure.", sp(q.d).map(n => `${up(n)} DNA in ${y(q.d)}; ${none}`)) : say("maybe", "Likely.", sp(q.d).map(n => `${up(n)} DNA in the water, ${y(q.d)}${also}`));
    // a test for some kinds that didn't find them
    const test = q.t || q.l, less = test ? sp(test).map(n => q.t ? /^\d/.test(n) ? `no DNA of ${n.replace("kinds of trout", "trout kinds")} in ${y(test)}` : `no ${n} DNA in ${y(test)}` : `no ${n.replace(/^\d kinds of /, "")} seen in ${y(test)}`) : [];
    if ("w" in q || "m" in q) { const l = `Listed as ${"w" in q ? "wild " : ""}trout water`;
      return none ? say("maybe", "Not sure.", `${l}; ${none}`) : "k" in q ? say("maybe", "Likely.", `${l}, and stocked${q.k ? ` (${q.k})` : ""}`) : "i" in q ? say("maybe", "Likely.", `${l}; ${seen}`)
        : say("maybe", "Likely.", less.length ? less.map(t => `${l}; ${t}`) : `${l}; no survey here yet`); }
    if ("k" in q) return say(none ? "maybe" : "yes", "Stocked.", (q.k ? `Last on record: ${q.k}` : "No year is given") + (none ? `; ${none}` : "i" in q ? "; trout also seen here" : ""));
    if (none) return "i" in q ? say("maybe", "Not sure.", `${up(none)}; ${seen}`) : ["no", "None found", `in a ${q.x} survey`];
    if ("i" in q) return ["maybe", q.i ? `Seen here in ${q.i}.` : "Seen here.", "No survey yet"];
    if (own) return say("yes", "Recorded here.", fish(own[0]).flatMap(n => (less.length ? less : ["no survey yet"]).map(t => `${up(n)}, ${own[1]}; ${t}`)));
    const at = near ? `found ${near[1]} mi ${near[2] === "u" ? "downstream" : "upstream"}` : "";
    if (less.length) return say("unknown", "Not known.", near ? less.flatMap(t => fish(near[0]).map(n => `${up(t)}; ${n} ${at}`)) : less.map(t => up(t) + "; no survey yet"), less.map(up));
    // (likely by its water and the creeks nearby, as "What you are likely to find" has it: not a find, and said so)
    if (likely) return say("maybe", "Likely.", near ? `${up(likely)}; ${at}` : `${up(likely)} by its water; no survey here`, `${up(likely)}; no survey here`);
    return near ? say("unknown", "No survey here.", fish(near[0]).map(n => `${up(n)} ${at}`)) : ["unknown", "No survey here", "that we know of"];
  }

  // ---- Can I fish it? ----
  // the land's words (map_shell.js landWords) in short: [its dot, the word, what to do about it]
  const LAND = [[/^Listed as open to the public, but the banks/, ["maybe", "Listed as public,", "but private banks: follow the signs"]], [/^Listed as open to the public\.$/, ["yes", "Listed as public.", ""]],
    [/^Open with limits/, ["maybe", "Open with limits.", "Read them first"]], [/^Part is closed/, ["no", "Part is closed.", "Read which part first"]], [/^Closed to the public/, ["no", "Closed", "to the public"]],
    [/^Public land\.$/, ["yes", "Public land.", ""]], [/^Partly public land\.$/, ["maybe", "Partly public land.", "Stay on the public side"]], [/^Partly public land \((.*?)\)/, ["maybe", "Partly public land", "($1); ask on the rest"]],
    [/^Private land/, ["maybe", "Private land.", "Ask the owner first, unless posted open"]], [/^Limited or closed land/, ["no", "Limited or closed land.", "Check its rules first"]],
    [/^Not known who may fish/, ["unknown", "Not known", "who may fish here. Check first"]], [/^Landowner not known/, ["unknown", "Owner not known.", "Check before you walk in"]]];
  function land(line) {
    for (const [re, a] of LAND) { const m = re.exec(line); if (m) return a.map(x => x.replace("$1", m[1] || "")); }
    return ["unknown", "Not known.", "Check before you walk in"];
  }
  const ruleName = x => { const [t, to] = dated(x), end = to ? ` until ${to}` : "", g = gist(t, 44); return [g ? g + end : `a rule holds here${end}`, `a rule holds here${end}`, "a rule holds here"]; };
  // o: {shut: the sentence of land closed to entry, orders: [{t, k, now}] the closed areas and rules it lies in, fr: a fishing closure or permit,
  //     line: landWords()'s first, permits: [[words, whose, ...]], name: the creek's, flags: its notes}
  function fish(o) {
    const now = (o.orders || []).filter(x => x.now), stop = o.shut ? {t: o.shut} : now.find(x => x.k === "in");
    if (stop) {
      const [t, to] = dated(stop), w = to ? `Closed until ${to}.` : "Closed.", n = FULL - w.length - 1;
      // (what it is without "closed to everyone", which the word says; its exceptions are said)
      const g = to ? t.split(":")[0].slice(0, 30) + (/\b(?:except|unless)\b/.test(t) ? "; with exceptions" : "") : gist(t.replace(/^Listed as closed to the public: /, ""), n);
      return ["no", w, g && g.length <= n ? up(g) : "Nobody may go in"];
    }
    let [d, b, t] = land(o.line);
    const more = now.map(x => /\b(?:permit|pass) is needed|\bneeds? (?:an?|the) .*\b(?:permit|pass)\b/i.test(x.t) ? permitName(x.t) : ruleName(x))
      .concat((o.permits || []).map(x => { const n = permitName(x[0]); return o.name && x[0].includes(o.name) && !gist(x[0], 999).includes(o.name) ? n.map(y => y + ", not on all of it") : n; }))
      .filter((x, i, a) => a.findIndex(y => String(y) === String(x)) === i);
    if (d === "yes" && /⚠ No Public Access/.test(o.flags || "")) { d = "maybe"; b = "Public land,"; t = "but on a list as closed to the public"; }
    if (o.fr) {
      const g = o.fr.length <= 34 || /^[^:]{8,34}:/.test(o.fr) ? o.fr.split(":")[0] : "", shut = /\bclosed\b|\bno fishing\b/i.test(o.fr);
      if (shut) return ["no", "Closed to fishing.", "Read the rule and its dates"];
      const w = (g || (/permit/i.test(o.fr) ? "Permit needed" : "A rule of its own")) + ".", own = /permit/i.test(o.fr);
      return ["maybe", w, fit(w, [b.replace(/[.,]$/, "")].concat(own ? more.filter(x => !/^landowner permit/i.test(x[0])) : more))];
    }
    if (now.length && d === "yes") d = "maybe";
    // a permit or a rule goes before the advice (and before how much of the land is public: that stands behind the row), but where the word goes
    // on in it ("Listed as public, but private banks") or is a stop
    if (more.length && t.startsWith("(")) { b = "Partly public land."; t = "Ask on the rest"; }
    return [d, b, fit(b, d === "no" || !b.endsWith(".") ? [t, ...more] : [...more, t])];
  }

  // ---- This season? ----
  // o: {line: the calendar's "Usual for Dec 16–31: poor (23) · cold water", score, tod: its best hours, high: the water is high today, away: nobody may go in}
  const HOURS = [[/^fish early morning and evening/, "early morning and evening are best"], [/^fish late morning into the afternoon/, "late morning into the afternoon is best"],
    [/^best in low light/, "best early or late"], [/^good all day/, "good all day, often best in the evening"]];
  function season(o) {
    if (o.away) return ["unknown", "Not shown:", "it is closed"];
    const m = /: (\w+)(?:\s*\(\d+\))?(?: · (.+))?$/.exec(o.line || "");
    if (!m) return ["unknown", "Not known", "for this creek"];
    const d = o.score >= 55 ? "yes" : o.score >= 35 ? "maybe" : "no", w = m[1] === "best" ? "Best time" : up(m[1]);
    if (o.high && d !== "no") return ["unknown", `Usually ${m[1]},`, "but high water today"];
    const h = (HOURS.find(x => x[0].test(o.tod || "")) || [])[1] || "";
    return [d, w + ".", fit(w + ".", [m[2], h && [h, h.replace(" into the ", " to ")]])];
  }

  // ---- How far? ----
  // o: {acc: the access line, shut: it lies in land closed to entry, away: nobody may go in today, ways: [{t, now}] what the way in depends on by its
  //     dates, start: the closed place it starts at, walk: some of the walk crosses land not on record as open}
  function far(o) {
    const acc = String(o.acc || ""), dr = /Drive (\d+) min/.exec(acc), drive = dr ? `${mins(+dr[1])} drive` : "";
    if (o.shut) return drive && /Parking outside it/.test(acc) ? ["maybe", drive, "to the parking outside the closed land"] : ["unknown", "No way in shown:", "it is closed"];
    if (o.away) return ["unknown", "No way in shown:", "it is closed today"];
    if (!drive || /^No route/.test(acc)) return ["unknown", "No way in found", /^No route/.test(acc) ? "from an open road" : "yet. Look for one before you drive"];
    const legs = [...acc.matchAll(/\b(walk the bike|bike|hike|walk|paddle)\s+(\d+)\s*min/g)].filter(l => +l[2] > 0), one = legs.length === 1 && legs[0][1] !== "walk the bike" ? legs[0] : null;
    const then = one ? `then a ${mins(+one[2])} ${one[1] === "bike" ? "bike ride" : one[1]}` : legs.length > 2 ? `then ${mins(legs.reduce((a, l) => a + +l[2], 0))} by bike and on foot` : legs.map(l => `${l[1]} ${mins(+l[2])}`).join(", ");
    const tail = acc.split(" · ").slice(1), road = (o.ways || []).find(x => x.now && /^On the way by car: .*is closed|is open to cars .* only/.test(x.t));
    const now = (o.ways || []).filter(x => x.now && x !== road).map(x => x.t);
    // what to check, the weightiest first
    const len = t => (/([\d.,]+ (?:mi|ft)) of the/.exec(t) || [])[1], priv = tail.find(t => /\bprivate\b/.test(t) && len(t));
    const check = [o.start ? ["its start is closed", "start closed"] : "", now.some(t => /through a closed area/.test(t)) ? ["part of it crosses a closed area", "closed area"] : now.length ? [gist(now[0], 40) || "read what is closed on the way", "read what is closed"] : "",
      o.walk ? "check the walk in" : "", priv ? [`${len(priv)} on a private road`, "private road"] : "", /double-check bike access/.test(acc) ? ["check if bikes may go", "check bikes"] : "",
      tail.some(t => /^⚠ .*(?:closed|open to cars|open in summer)/.test(t)) && !road && !now.length && !(o.ways || []).length ? ["check if its road is open", "check the road"] : "",
      tail.some(t => /of the drive is (?!rough)/.test(t) && !/\bprivate\b/.test(t)) ? "check the road in" : "", tail.some(t => /rough dirt/.test(t)) ? ["rough dirt road", "rough road"] : ""].filter(Boolean);
    if (road) {
      const to = dated(road)[1], w = `Road closed ${to ? "until " + to : "now"}.`, go = one ? then.replace(/^then a /, "") : then.replace(/^then /, ""), t = `${to ? "Then" : "Otherwise"} ${drive}`;
      const all = fit(w, [go ? `${t}, ${go}` : t, ...check]);
      return ["no", w, all.startsWith(t) ? all : t + "; more"];
    }
    const b = drive + ",";
    return [check.length ? "maybe" : "yes", b, fit(b, [then || "by the road", ...check])];
  }

  // ---- on the card ----
  const Q = {trout: "Trout?", fish: "Can I fish it?", season: "This season?", far: "How far?"}, DOTS = ["yes", "maybe", "no", "unknown"];
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  // (its last word holds the arrow, which else could stand on a line of its own)
  const say = a => {
    const cut = t => /^([^]*?)(\S*)$/.exec(t).slice(1).map(esc), end = w => `<span class="sq-e">${w}&nbsp;<span class="sq-m" aria-hidden="true">›</span></span>`, [b, bw] = cut(a[1]), [t, tw] = cut(a[2] || "");
    return `<i class="sq-d ${DOTS.includes(a[0]) ? a[0] : "unknown"}" aria-hidden="true"></i>` + (a[2] ? `<b>${esc(a[1])}</b> ${t}${end(tw)}` : `<b>${b}</b>${end(`<b>${bw}</b>`)}`);
  };
  // a row, closed: its question, its answer, and in .sq-b (map_shell.js fills it) what the card says of it in full
  function row(k, a) {
    const d = document.createElement("details");
    d.className = "sq"; d.dataset.q = k;
    d.innerHTML = `<summary><span class="sq-q">${Q[k]}</span><span class="sq-a"></span></summary><div class="sq-b"></div>`;
    set(d, a);
    return d;
  }
  function set(d, a) {
    d.querySelector(".sq-a").innerHTML = say(a);
    d.classList.toggle("stop", a[0] === "no" && d.dataset.q === "fish");
  }
  // (sizes in em: with iPhone's larger text the answer goes under its question, and nothing is cut off)
  const css = `.sq-rows{margin-top:10px;border-top:1px solid #e9ecef}.sq{border-bottom:1px solid #e9ecef;font-size:14px;line-height:1.36}
.sq>summary{display:flex;flex-wrap:wrap;gap:0 .6em;padding:.54em 0;list-style:none;cursor:pointer;color:#212529}.sq>summary::-webkit-details-marker{display:none}
.sq-q{flex:0 0 6.35em;font-weight:600;color:#495057}.sq-a{flex:1 1 13em;min-width:0;overflow-wrap:break-word}
.sq-d{display:inline-block;box-sizing:border-box;width:.66em;height:.66em;border-radius:50%;margin-right:.38em;background:#2b8a3e}
.sq-d.maybe{background:#e67700}.sq-d.no{background:#c92a2a}.sq-d.unknown{background:none;border:.16em solid #868e96}
.sq-e{white-space:nowrap}.sq-m{display:inline-block;color:#1864ab;font-weight:600;transition:transform .15s}.sq[open] .sq-m{transform:rotate(90deg)}
.sq.stop{background:#fff0f0;margin:0 -8px;padding:0 8px}.sq.stop .sq-a b{color:#a51111}
.sq-b{padding:0 0 11px}.sq-b>:first-child{margin-top:0!important}
.sq-note{margin-top:8px;color:#495057;font-size:13px}.sh-card .sh-hurt{margin:8px 0 0;font-size:13px}
.sq-go{display:block;border:0;background:none;padding:9px 0 3px;margin:0;font:600 14px/1.3 system-ui,-apple-system,sans-serif;color:#1864ab;text-align:left;cursor:pointer}`;
  if (typeof document !== "undefined" && document.head && !document.getElementById("sq-css")) {
    const st = document.createElement("style"); st.id = "sq-css"; st.textContent = css; document.head.appendChild(st);
  }
  return {proof, fish, season, far, land, permitName, gist, best, kind, row, set, Q, FULL};
})();
