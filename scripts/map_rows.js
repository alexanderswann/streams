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
  const FULL = 62;            // letters that two lines of a row hold on a phone, beside "Can I fish it?" (looked at in the browser)
  const up = s => s.replace(/^./, m => m.toUpperCase()), low = s => /^[A-Z][a-z']*(?=[ ,;:]|$)(?! [A-Z])/.test(s) ? s[0].toLowerCase() + s.slice(1) : s;      // ("National Forest Permit" stays)
  const mins = m => m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`;

  // a sentence's beginning that says a whole thing in at most n letters: to its full stop, else to a comma or a colon; "" where none does.
  // What it leaves out is never an exception to it: that is said
  function gist(t, n) {
    t = String(t || "").replace(/\s*\([^)]*\)/g, "").replace(/^(?:⚠\s*)+/, "").trim();
    const s = (/^(.+?[.!?])(?=\s+[A-Z“"]|$)/.exec(t) || [0, t])[1].replace(/\.$/, "");
    if (s.length <= n) return s;
    const cut = [...s.matchAll(/[,;:] /g)].map(m => m.index).filter(i => i > 8 && i <= n).pop();
    if (!cut) return "";
    const left = /\b(?:except|unless|but)\b/.test(s.slice(cut)) ? "; with exceptions" : "";
    return s.slice(0, cut).length + left.length <= n + 6 ? s.slice(0, cut) + left : "";
  }

  // a permit, pass or fee by its name, from the agency's own sentence (data/access_rules.csv). [what the sentence holds, its short name]
  const PERMIT = [[/from other states need an? (National Forest stamp)/, m => `${m[1]} for anglers from other states`], [/\blicense\b.*\bor an? (access permit|lands pass) is needed/i, m => `Fishing license or ${m[1].toLowerCase()} needed`],
    [/needs a (lands pass)/i, () => "Lands pass or fishing license needed"], [/\btribal permit\b/i, () => "Tribal permit needed"], [/park's own fishing permit/, () => "The park's fishing permit needed"],
    [/\blandowner permit\b/i, m => "Landowner permit needed"], [/\b((?:[A-Z][a-z]+ )+(?:Permit|Pass))\b/, m => `${m[1]} needed`], [/\b(ParkPass)\b/, m => `${m[1]} needed to park`],
    [/\bparking tag\b/i, () => "Parking tag needed"], [/\bparking permit\b/i, () => "Parking permit needed"], [/\bentrance (pass|fee)\b/i, m => `Entrance ${m[1].toLowerCase()}`],
    [/\bparking fee\b|\bday parking\b|\bpay to park\b/i, () => "Parking fee"], [/\bcharge[sd]?\b|\bfee\b/i, () => "Entrance fee"]];
  const permitName = t => { for (const [re, f] of PERMIT) { const m = re.exec(t); if (m) return f(m); } return "Permit or pass needed"; };

  // the parts that fit beside the word, the first ones first; what doesn't fit isn't dropped in silence
  function fit(word, parts) {
    parts = parts.filter(Boolean);
    let t = "", k = 0;
    for (; k < parts.length; k++) { const n = t ? t + "; " + low(parts[k]) : word.endsWith(".") ? up(parts[k]) : parts[k]; if (word.length + 1 + n.length + (k < parts.length - 1 ? 10 : 0) > FULL) break; t = n; }
    return k < parts.length ? (t ? t + "; more" : "Read more") : t;
  }

  // ---- Trout? ----
  // proof: map_shell.js proofWords(p) with its short form; kinds: map_kinds.js answer(p, the score chosen) where that is about some kinds alone;
  // likely: the kinds that map_kinds.js holds likely there, in words ("wild brook trout", "": none)
  function trout(proof, kinds, likely) {
    if (kinds) return kinds;
    const s = proof.s;
    if (s[0] !== "unknown" || !likely || proof.less) return s;
    return ["maybe", "Likely.", proof.near ? `${up(likely)}; ${proof.near}` : `${up(likely)} by its water; no survey here`];
  }

  // ---- Can I fish it? ----
  // the land's words (map_shell.js landWords) in short: [its dot, the word, what to do about it]
  const LAND = [[/^Listed as open to the public, but the banks/, ["maybe", "Listed as public, private banks.", "Fish only where signs allow it"]], [/^Listed as open to the public\.$/, ["yes", "Listed as public.", ""]],
    [/^Open with limits/, ["maybe", "Open with limits.", "Read them first"]], [/^Part is closed/, ["no", "Part is closed.", "Read which part first"]], [/^Closed to the public/, ["no", "Closed", "to the public"]],
    [/^Public land\.$/, ["yes", "Public land.", ""]], [/^Partly public land\.$/, ["maybe", "Partly public land.", "Stay on the public side"]], [/^Partly public land \((.*?)\)/, ["maybe", "Partly public land", "($1); ask on the rest"]],
    [/^Private land/, ["maybe", "Private land.", "Ask the owner first, unless posted open"]], [/^Limited or closed land/, ["no", "Limited or closed land.", "Check its rules first"]],
    [/^Not known who may fish/, ["unknown", "Not known", "who may fish here. Check first"]], [/^Landowner not known/, ["unknown", "Owner not known.", "Check before you walk in"]]];
  function land(line) {
    for (const [re, a] of LAND) { const m = re.exec(line); if (m) return a.map(x => x.replace("$1", m[1] || "")); }
    return ["unknown", "Not known.", "Check before you walk in"];
  }
  // o: {shut: the sentence of land closed to entry, orders: [{t, k, now}] the closed areas and rules it lies in, fr: a fishing closure or permit,
  //     line: landWords()'s first, permits: [[words, whose, ...]], name: the creek's, flags: its notes}
  function fish(o) {
    const now = (o.orders || []).filter(x => x.now), stop = o.shut || (now.find(x => x.k === "in") || {}).t;
    if (stop) { const g = gist(stop.replace(/^Listed as closed to the public: /, ""), FULL - 8); return ["no", "Closed.", g ? up(g) : "Nobody may go in"]; }
    let [d, b, t] = land(o.line);
    const more = now.map(x => /\b(?:permit|pass) is needed|\bneeds? (?:an?|the) .*\b(?:permit|pass)\b/i.test(x.t) ? permitName(x.t) : gist(x.t, 52) || "Read the rule here")
      .concat((o.permits || []).map(x => permitName(x[0]) + (o.name && x[0].includes(o.name) && !gist(x[0], 999).includes(o.name) ? ", not on all of it" : ""))).filter((x, i, a) => a.indexOf(x) === i);
    if (d === "yes" && /⚠ No Public Access/.test(o.flags || "")) { d = "maybe"; more.unshift("but on a list as closed to the public"); }
    if (o.fr) {
      const g = gist(o.fr, 34), shut = /\bclosed\b|\bno fishing\b/i.test(o.fr);
      if (shut) return ["no", "Closed to fishing.", "Read the rule and its dates"];
      return ["maybe", (g || (/permit/i.test(o.fr) ? "Permit needed" : "A rule of its own")) + ".", fit(g || "Permit needed.", [b.replace(/\.$/, "")].concat(more))];
    }
    if (now.length && d === "yes") d = "maybe";
    // a permit goes before the advice, but where the word goes on in it ("Partly public land (about 30%); ask on the rest") or is a stop
    return [d, b, fit(b, d === "no" || !b.endsWith(".") ? [t, ...more] : [...more, t])];
  }

  // ---- This season? ----
  // o: {line: the calendar's "Usual for Dec 16–31: poor (23) · cold water", score, tod: its best hours, high: the water is high today, away: nobody may go in}
  const HOURS = [[/^fish early morning and evening/, "early morning and evening are best"], [/^fish late morning into the afternoon/, "late morning into the afternoon is best"],
    [/^best in low light/, "best early or late"], [/^good all day/, "good all day, often best in the evening"]];
  function season(o) {
    if (o.away) return ["unknown", "Not shown", "where nobody may go in"];
    const m = /: (\w+)(?:\s*\(\d+\))?(?: · (.+))?$/.exec(o.line || "");
    if (!m) return ["unknown", "Not known", "for this creek"];
    const d = o.score >= 55 ? "yes" : o.score >= 35 ? "maybe" : "no", w = m[1] === "best" ? "Best time" : up(m[1]);
    if (o.high && d !== "no") return ["unknown", `Usually ${m[1]},`, "but the water is high today"];
    const h = (HOURS.find(x => x[0].test(o.tod || "")) || [])[1] || "";
    return [d, w + ".", fit(w + ".", [m[2], h])];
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
    const then = one ? `then a ${mins(+one[2])} ${one[1] === "bike" ? "bike ride" : one[1]}` : legs.length ? "then " + legs.map(l => `${l[1]} ${mins(+l[2])}`).join(", ") : "";
    const tail = acc.split(" · ").slice(1), now = (o.ways || []).filter(x => x.now).map(x => x.t);
    if (now.some(t => /^On the way by car: .*is closed|is open to cars .* only/.test(t))) return ["no", "Road closed now.", [`Else ${drive}`, then].filter(Boolean).join(", ")];
    // what to check, the weightiest first
    const len = t => (/([\d.,]+ (?:mi|ft)) of the/.exec(t) || [])[1], priv = tail.find(t => /\bprivate\b/.test(t) && len(t));
    const check = [o.start ? "its start is closed" : "", now.some(t => /through a closed area/.test(t)) ? "part of it crosses a closed area" : now.length ? gist(now[0], 40) || "read what is closed on the way" : "",
      o.walk ? "check the walk in" : "", priv ? `${len(priv)} on a private road` : "", /double-check bike access/.test(acc) ? "check if bikes may go" : "",
      tail.some(t => /^⚠ .*(?:closed|open to cars|open in summer)/.test(t)) && !now.length && !(o.ways || []).length ? "check if its road is open" : "",
      tail.some(t => /of the drive is (?!rough)/.test(t) && !/\bprivate\b/.test(t)) ? "check the road in" : "", tail.some(t => /rough dirt/.test(t)) ? "rough dirt road" : ""].filter(Boolean);
    const b = drive + (then ? "," : "."), t = then || "The road passes it";
    const room = FULL - b.length - 1 - t.length;
    let c = "";
    for (const x of check) { if (c.length + x.length + 2 > room) break; c += "; " + x; }
    return [check.length ? "maybe" : "yes", b, t + (check.length && !c ? "; read more first" : c)];
  }

  // ---- on the card ----
  const Q = {trout: "Trout?", fish: "Can I fish it?", season: "This season?", far: "How far?"}, DOTS = ["yes", "maybe", "no", "unknown"];
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const say = a => `<i class="sq-d ${DOTS.includes(a[0]) ? a[0] : "unknown"}" aria-hidden="true"></i><b>${esc(a[1])}</b>${a[2] ? " " + esc(a[2]) : ""}`;
  // a row, closed: its question, its answer, and in .sq-b (map_shell.js fills it) what the card says of it in full
  function row(k, a) {
    const d = document.createElement("details");
    d.className = "sq"; d.dataset.q = k;
    d.innerHTML = `<summary><span class="sq-q">${Q[k]}</span><span class="sq-a"></span></summary><div class="sq-b"></div>`;
    set(d, a);
    return d;
  }
  function set(d, a) {
    d.querySelector(".sq-a").innerHTML = say(a) + `<span class="sq-m" aria-hidden="true"> ›</span>`;
    d.classList.toggle("stop", a[0] === "no" && d.dataset.q === "fish");
  }
  // (sizes in em: with iPhone's larger text the answer goes under its question, and nothing is cut off)
  const css = `.sq-rows{margin-top:10px;border-top:1px solid #e9ecef}.sq{border-bottom:1px solid #e9ecef;font-size:14px;line-height:1.36}
.sq>summary{display:flex;flex-wrap:wrap;gap:0 .6em;padding:.54em 0;list-style:none;cursor:pointer;color:#212529}.sq>summary::-webkit-details-marker{display:none}
.sq-q{flex:0 0 6.35em;font-weight:600;color:#495057}.sq-a{flex:1 1 13em;min-width:0;overflow-wrap:break-word}
.sq-d{display:inline-block;box-sizing:border-box;width:.66em;height:.66em;border-radius:50%;margin-right:.38em;background:#2b8a3e}
.sq-d.maybe{background:#e67700}.sq-d.no{background:#c92a2a}.sq-d.unknown{background:none;border:.16em solid #868e96}
.sq-m{color:#1864ab;font-weight:600;white-space:nowrap}.sq[open] .sq-m{display:inline-block;transform:rotate(90deg)}
.sq.stop{background:#fff0f0;margin:0 -8px;padding:0 8px}.sq.stop .sq-a b{color:#a51111}
.sq-b{padding:0 0 11px}.sq-b>:first-child{margin-top:0!important}
.sq-note{margin-top:8px;color:#495057;font-size:13px}.sh-card .sh-hurt{margin:8px 0 0;font-size:13px}
.sq-go{display:block;border:0;background:none;padding:9px 0 3px;margin:0;font:600 14px/1.3 system-ui,-apple-system,sans-serif;color:#1864ab;text-align:left;cursor:pointer}`;
  if (typeof document !== "undefined" && document.head && !document.getElementById("sq-css")) {
    const st = document.createElement("style"); st.id = "sq-css"; st.textContent = css; document.head.appendChild(st);
  }
  return {trout, fish, season, far, land, permitName, gist, row, set, Q, FULL};
})();
