// The trout calendar in the stream popups: when in the year a reach fishes best, by half-month, under the fish score
// (which stays as it is: the score says where, the calendar when). Fishing conditions only, no legal seasons. 06_map.py
// puts this file at the end of both area maps (stream_map.html, stream_map_3d.html), after map_score.js: it adds its
// line to the fish score's (fsRow), so the popups themselves are unchanged. troutcal.py says what the calendar is and
// does the same sum in Python (calendar()): water temperature x flow x light x ice x clarity x oxygen x hatches. This
// file works it out from the reach's fx (its summer water temperature, tree canopy, water term and flags, as
// map_score.js reads them), a (drainage, km2), el (m), x/y and cz (its horizon at the area's bearings, then its time
// zone where it isn't the map's), with the area's tables in LBL.cal (11b_calendar.py's calendar.json).
// A row of 24 half-months, darker = better; a tap on one gives its reasons. window.troutCal serves the maps' "When"
// choice in the fish score colours: the fish score scaled by how a half-month rates on each creek.
// From the trout-research report (2026-11-30, K1-K6; sources in troutcal.py): the aquatic hatches read at the reach's
// own timing (its water), the big stoneflies with them, the terrestrials beside them, the time of day's "evening often
// best" and "nymphs near the bottom", and a spawning note for the trout the reach names (sp), information only.
// What to fish with (the user, 2026-12-02; troutcal.py FLY_*, fly() below): in each half-month the hatches likely on
// the reach and a few flies, spin lures and baits for them and for the water; the card's "Usual for" line (map_shell.js)
// takes the short form, troutCal.fly().
(function () {
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const CH = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_";
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const LAST = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;
  const degf = c => Math.round(c * 9 / 5 + 32) + " °F";        // units.py's degf
  const tab = () => { const L = window.LBL || (window.MAP3D || {}).lbl || {}; return L.cal || null; };
  const lin = (pts, x) => {
    if (x <= pts[0][0]) return pts[0][1];
    for (let i = 1; i < pts.length; i++) {
      const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
      if (x <= x1) return y0 + (y1 - y0) * (x - x0) / (x1 - x0);
    }
    return pts[pts.length - 1][1];
  };
  const midDate = (h, y) => [y, Math.floor(h / 2), h % 2 ? 23 : 8];            // year, month (0-11), day
  const dst = (y, m, d) => {     // US daylight saving time: 2nd Sunday in March to 1st Sunday in November
    const t = Date.UTC(y, m, d), a = new Date(Date.UTC(y, 2, 1)), b = new Date(Date.UTC(y, 10, 1));
    const a2 = Date.UTC(y, 2, 1 + (7 - a.getUTCDay()) % 7 + 7), b1 = Date.UTC(y, 10, 1 + (7 - b.getUTCDay()) % 7);
    return a2 <= t && t < b1;
  };
  // dissolved oxygen at saturation (mg/L) at T C and el m: troutcal.do_sat()
  const doSat = (Tc, el) => { const K = Tc + 273.15;
    const ln = -139.34411 + 1.575701e5 / K - 6.642308e7 / K ** 2 + 1.2438e10 / K ** 3 - 8.621949e11 / K ** 4;
    return Math.exp(ln) * Math.exp(-Math.max(el, 0.0) / 8434.0); };
  // a curve of 24 half-months round the year, read at x (fractional): troutcal._at()
  const at = (cv, x) => { const i = Math.floor(x), f = x - i, a = cv[((i % 24) + 24) % 24], b = cv[(((i + 1) % 24) + 24) % 24];
    return a + (b - a) * f; };
  // what the half-month's own normal air moves the reach's water by, off its height and place: troutcal.air_part()
  const airPart = (ws, el, x, y, h) => { const a = ws.air; if (!a) return 0.0; const c = a.c[h];
    return c[0] * (el / 1000 - a.at[0]) + c[1] * (x - a.at[1]) + c[2] * (y - a.at[2]); };
  // how many half-months later (+) or earlier (-) the reach's aquatic hatches come than the area's: troutcal.hatch_shift()
  function hatchShift(T, ws, wt, h, air) {
    const r = (ws.d[(h + 1) % 24] - ws.d[(h + 23) % 24]) / 2;
    if (r <= 0) return 0.0;
    const [r0, cap] = T.hshift, s = -(ws.k[h] * (wt - ws.S) + air) * r / (r * r + r0 * r0);
    return Math.min(Math.max(s, -cap), cap);
  }

  // the sun on half-month h's middle day at a latitude rounded to 0.1 deg: troutcal.sun_path()
  const paths = {};
  function sunPath(T, h, lat) {
    const la = Math.floor(lat * 10 + 0.5) / 10, key = h + "|" + la;
    if (paths[key]) return paths[key];
    const [y, m, d] = midDate(h, T.year);
    const n = (Date.UTC(y, m, d) - Date.UTC(y, 0, 1)) / 864e5 + 1;
    const g = 2 * Math.PI / 365 * (n - 1);
    const eot = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g)
                          - 0.040849 * Math.sin(2 * g));
    const dec = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g)
                + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
    const phi = rad(la), st = T.step, steps = [];
    for (let i = 0; i < 24 * 60; i += st) {
      const t = i / 60 + st / 120, ha = rad((t - 12) * 15);
      const alt = deg(Math.asin(Math.sin(phi) * Math.sin(dec) + Math.cos(phi) * Math.cos(dec) * Math.cos(ha)));
      if (alt <= 0) continue;
      const az = ((deg(Math.atan2(Math.sin(ha), Math.cos(ha) * Math.sin(phi) - Math.tan(dec) * Math.cos(phi))) + 180) % 360 + 360) % 360;
      steps.push([i + st / 2, alt, az]);
    }
    return paths[key] = {steps, up: steps.length, eot, dst: dst(y, m, d)};
  }
  // hours of direct sun on the water, its first and last minute (local clock), the day's length: troutcal.sun_day()
  function sunDay(T, h, lat, lon, hz, tz, useDst) {
    const P = sunPath(T, h, lat), AZ = T.az, pts = AZ.map((a, i) => [a, hz[i]]);
    let lit = 0, first = null, last = null;
    for (const [mm, alt, az] of P.steps) {
      const hv = az <= AZ[0] ? hz[0] : az >= AZ[AZ.length - 1] ? hz[hz.length - 1] : lin(pts, az);
      if (alt > hv) { lit++; if (first === null) first = mm; last = mm; }
    }
    const clock = m2 => m2 === null ? null : m2 - P.eot - 4 * (lon - 15 * tz) + (useDst && P.dst ? 60 : 0);
    return [lit * T.step / 60, clock(first), clock(last), P.up * T.step / 60];
  }

  // what the sum reads off a reach (troutcal.prep()), or null; kept per reach
  const preps = new WeakMap();
  function prep(T, p) {
    if (preps.has(p)) return preps.get(p);
    let r = null;
    const n = T.az.length, t = String(p.fx || "").split(" ");
    const num = v => v === undefined || v === "" || v === "-" ? null : Number(v);
    if (typeof p.cz === "string" && p.cz.length >= n && t.length >= 8) {
      const flags = t.slice(8), tw = flags.includes("w"), wt = num(t[2]), cp = num(t[3]);
      if (wt !== null || tw) {
        const la = Math.log10(Math.max(p.a, 0.01));
        let wsum = 0, isum = 0;
        const acc = new Array(24).fill(0), iacc = new Array(24).fill(0);
        T.gauges.forEach(g => {
          const dkm = 111.2 * Math.hypot(p.y - g[1], (p.x - g[2]) * Math.cos(rad(p.y)));
          const w = Math.exp(-0.5 * ((la - g[0]) / T.sig[0]) ** 2 - 0.5 * (dkm / T.sig[1]) ** 2);
          wsum += w;
          for (let h = 0; h < 24; h++) acc[h] += w * Math.log10(g[3][h]);
          if (g[5] != null) { isum += w; for (let h = 0; h < 24; h++) iacc[h] += w * g[5][h]; }
        });
        r = {W: num(t[0]), wt, cp, tw, brook: flags.includes("b"), canopy: Math.min(Math.max((cp || 0) / 100, 0), 1),
             hz: [...p.cz.slice(0, n)].map(ch => CH.indexOf(ch)), tz: p.cz.length > n ? CH.indexOf(p.cz[n]) - 12 : T.tz,
             el: p.el || 0.0, lr: acc.map(a => wsum > 0 ? a / wsum : 0), ice: iacc.map(a => isum > 0 ? a / isum : 0)};
      }
    }
    preps.set(p, r);
    return r;
  }
  // one half-month (troutcal.half())
  function half(T, P, p, h) {
    const ws = T.water, base = P.wt === null ? ws.S : P.wt;
    const air = airPart(ws, P.el, p.x, p.y, h);
    let Tw = Math.max(0.5, ws.S + ws.d[h] + ws.k[h] * (base - ws.S) + air);
    const T0 = Tw;                    // the water as it would be without a dam above (fly(): the season's hatches)
    if (P.tw) Tw = Math.min(Math.max(Tw, T.tail[0]), T.tail[1]);
    const sT = lin(T.thermal[P.brook ? "brook" : "trout"], Tw);
    // a tailwater's flow is the dam's; a creek year-round by its own evidence takes no low-water mark (troutcal.half())
    const lr = P.lr[h], yr = P.W !== null && P.W >= T.year_round, sQ = P.tw || (lr < 0 && yr) ? 1.0 : lin(T.flow, lr);
    const dry = P.W !== null && h >= T.dry[0] && h < T.dry[1] ? Math.min(1.0, P.W / T.year_round) : 1.0;
    const [sun, first, last, day] = sunDay(T, h, p.y, p.x, P.hz, P.tz, T.dst);
    const e = (day > 0 ? sun / day : 0.0) * (1 - 0.8 * P.canopy);
    const warm = 1 - 0.30 * e, cold = 0.85 + 0.15 * e;
    const f = Math.min(Math.max((Tw - T.light[1]) / (T.light[0] - T.light[1]), 0), 1);
    const sL = cold + (warm - cold) * f;
    const ice = P.ice[h], sI = 1 - T.ice_k * ice;
    const ntu = T.clarity.ntu[h], sC = ntu === null ? 1.0 : lin(T.clar, ntu);
    const sat = T.oxygen.sat[h], dox = sat === null ? null : doSat(Tw, P.el) * sat, sO = dox === null ? 1.0 : lin(T.oxy, dox);
    // what there is to eat: the aquatic insects at the reach's own timing, the terrestrials, the larger (troutcal.half())
    const hc = T.hatch, sh = P.tw || P.wt === null || !T.hshift ? 0.0 : hatchShift(T, ws, P.wt, h, air);
    const relA = hc.rel[0] === null ? null : at(hc.rel, h - sh);
    const relS = hc.st && hc.st.rel[0] !== null ? at(hc.st.rel, h - sh) : null;
    const relT = hc.terr && hc.terr.rel[0] !== null ? hc.terr.rel[h] : null;
    const rel = relA === null ? relT : relT === null ? relA : Math.max(relA, relT);
    const sB = rel === null ? 1.0 : T.hatch_lo + (1 - T.hatch_lo) * Math.min(Math.max(rel, 0.0), 1.0);
    const x = 100 * sT * sQ * dry * sL * sI * sC * sO * sB;
    return {h, T: Tw, sT, ratio: 10 ** lr, sQ, dry, yr, sun, first, last, day, e, sL, ice, sI, ntu, sC, dox, sO, rel, relA,
            relS, relT, sh, sB, score: Math.floor(x + 0.5), brook: P.brook, tw: P.tw, cp: P.cp, T0};
  }
  // the 24 half-months of a reach (troutcal.calendar()), or null
  function calendar(p) {
    const T = tab(), P = T && p ? prep(T, p) : null;
    if (!P) return null;
    const out = [];
    for (let h = 0; h < 24; h++) out.push(half(T, P, p, h));
    return out;
  }
  // when (half-months from start's middle, fractional) the curve first crosses level, going down or up: troutcal._cross()
  function cross(Tc, start, level, down) {
    for (let i = start; i < start + 24; i++) {
      const a = Tc[i % 24], b = Tc[(i + 1) % 24];
      if (down ? a > level && level >= b : a < level && level <= b) return i + (a - level) / (a - b);
    }
    return null;
  }
  // the reach's spawning windows, information only: [[species, first, last, eggs' last half-month], ...] for the trout
  // its sp names and wild brook trout water (troutcal.spawn())
  // the trout the reach's "sp" names (recorded here or designated) and those reported nearby along like water ("spn":
  // 06_map.py, spread.py), as capital letters: the calendar's species read the same as before the two tiers (2026-12-02)
  function spLetters(p) {
    return String(p.sp || "").toUpperCase().replace(/[^A-Z]/g, "") +
      String(p.spn || "").split(",").map(t => t.split(":")[0]).join("");
  }
  function spawn(p, cal) {
    const T = tab(), P = T && p ? prep(T, p) : null, sw = T && T.spawn;
    if (!P || !sw) return [];
    const sp = new Set([...spLetters(p)].filter(c => sw.spp[c]).map(c => sw.spp[c]));
    if (P.brook) sp.add("brook");
    if (!sp.size) return [];
    cal = cal || calendar(p);
    const Tc = cal.map(c => c.T);
    let hot = 0, cold = 0;
    for (let h = 1; h < 24; h++) { if (Tc[h] > Tc[hot]) hot = h; if (Tc[h] < Tc[cold]) cold = h; }
    const hm = t => ((Math.floor(t + 0.5) % 24) + 24) % 24;
    const spring = () => {            // rainbows: from the winter low (or 5 C) to 10 C, warming; spring_min at the least
      const [lo, hi] = sw.spring;
      const t0 = Tc[cold] < lo ? cross(Tc, cold, lo, false) : null, a = t0 === null ? cold : hm(t0);
      const t1 = Tc[cold] >= hi ? null : cross(Tc, cold, hi, false), b = t1 === null ? a : hm(t1);
      return [a, ((b - a) % 24 + 24) % 24 + 1 >= sw.spring_min ? b : (a + sw.spring_min - 1) % 24];
    };
    const out = [], t9 = cross(Tc, hot, sw.fall[0], true), t7 = t9 === null ? null : cross(Tc, Math.floor(t9), sw.fall[1], true);
    for (const k of ["brook", "brown"]) if (sp.has(k)) {
      const [a, b] = t9 === null || P.tw ? sw.fall_months[k] : [hm(t9), t7 === null ? (hm(t9) + 1) % 24 : hm(t7)];
      out.push([k, a, b, sw.eggs]);
    }
    if (sp.has("rainbow")) { const [a, b] = spring(); out.push(["rainbow", a, b, (b + sw.eggs_spring) % 24]); }
    if (sp.has("cutthroat")) {
      let pk = 4;
      for (let h = 5; h < 16; h++) if (P.lr[h] > P.lr[pk]) pk = h;
      const [a, b] = cal[pk].ratio >= sw.cutt ? [(pk + 1) % 24, (pk + sw.cutt_len) % 24] : spring();
      out.push(["cutthroat", a, b, (b + sw.eggs_spring) % 24]);
    }
    return out;
  }
  // the low-oxygen notes on a reach: the sites of T.oxylow it takes (troutcal.oxy_notes()), a tailwater reach of the
  // site's river within T.oxy_low[3] km of it and not below it, with the distance (mi) to the site
  function oxyNotes(p) {
    const T = tab(), P = T && p ? prep(T, p) : null, S = T && T.oxylow;
    if (!P || !P.tw || !S || !S.length) return [];
    const out = [];
    S.forEach((s, i) => {
      if (p.n !== s[2] || (p.el || 0.0) < s[3]) return;
      const dkm = 111.2 * Math.hypot(p.y - s[1], (p.x - s[0]) * Math.cos(rad(p.y)));
      if (dkm <= T.oxy_low[3]) out.push(i);
    });
    return out;
  }
  // one half-month's score, for the map's colours (kept per reach); null where the reach has no calendar
  function score(p, h) {
    const T = tab(), P = T && p ? prep(T, p) : null;
    if (!P) return null;
    P.sc = P.sc || {};
    return h in P.sc ? P.sc[h] : P.sc[h] = half(T, P, p, h).score;
  }

  // ---- words ----
  const CLS = [[75, "best", "q4"], [55, "good", "q3"], [35, "fair", "q2"], [15, "poor", "q1"], [-1, "bad", "q0"]];
  const cls = c => CLS.find(k => c.score >= k[0]).slice(1);
  const hStart = h => `${MON[h >> 1]} ${h % 2 ? 16 : 1}`, hEnd = h => `${MON[h >> 1]} ${h % 2 ? LAST[h >> 1] : 15}`;
  const hName = h => `${hStart(h)}–${h % 2 ? LAST[h >> 1] : 15}`;
  // a run of half-months in words: whole months by name ("May", "Sep – Oct"), else its dates
  const span = (a, b) => a === b ? hName(a) : a % 2 === 0 && b % 2 === 1
    ? (a >> 1 === b >> 1 ? MON[a >> 1] : `${MON[a >> 1]} – ${MON[b >> 1]}`) : `${hStart(a)} – ${hEnd(b)}`;
  const clock = m => { if (m === null) return "";
    m = ((Math.round(m / 10) * 10) % 1440 + 1440) % 1440; const H = Math.floor(m / 60), M = m % 60;
    return `${(H + 11) % 12 + 1}:${String(M).padStart(2, "0")} ${H < 12 ? "am" : "pm"}`; };
  const now = () => { const d = new Date(); return d.getMonth() * 2 + (d.getDate() > 15 ? 1 : 0); };

  // what holds a half-month down: [key, words], the lowest part (none where every part is 0.97 or more)
  function why(c) {
    const q = c.sQ * c.dry, parts = [["water", c.sT], ["flow", q], ["light", c.sL], ["ice", c.sI], ["clarity", c.sC],
                                     ["oxygen", c.sO], ["hatch", c.sB]];
    const [k, m] = parts.reduce((a, b) => b[1] < a[1] ? b : a);
    if (m >= 0.97) return ["", ""];
    if (k === "water") return c.T < 10 ? (c.T <= 1.5 ? ["icecold", "near-freezing water"] : ["cold", "cold water"]) : ["warm", "warm water"];
    if (k === "flow") return c.dry < c.sQ ? ["dry", "may run dry"] : c.ratio > 1 ? ["runoff", "runoff"] : ["low", "very low water"];
    if (k === "light") return c.T >= 12 ? ["sun", "bright sun on open water"] : ["shade", "no sun on the water"];
    return {ice: ["ice", "ice"], clarity: ["murky", "murky water"], oxygen: ["oxygen", "low oxygen"], hatch: ["hatch", "few insects about"]}[k];
  }
  // runs of half-months (round the year) where test holds: [[first, last], ...] in calendar order
  function runs(cal, test) {
    const on = cal.map(test);
    if (on.every(Boolean)) return [[0, 23]];
    if (!on.some(Boolean)) return [];
    const out = [], s = on.findIndex(v => !v);
    for (let i = 1; i <= 24; i++) {
      const h = (s + i) % 24;
      if (on[h] && !on[(h + 23) % 24]) out.push([h, h]);
      if (on[h]) out[out.length - 1][1] = h;
    }
    return out.sort((a, b) => a[0] - b[0]);
  }
  const hsOf = ([a, b]) => { const hs = []; for (let h = a; ; h = (h + 1) % 24) { hs.push(h); if (h === b) break; } return hs; };
  const water = c => {
    const t = c.T, sp = c.brook ? "brook trout" : "trout", best = c.brook ? "50–61" : "50–64";
    const w = c.tw ? "a tailwater, held cool by the dam" : t <= 1.5 ? "near freezing: trout barely feed"
      : t < 7 ? "cold: trout sluggish" : t < 10 ? "cool, warming fish up" : c.sT >= 0.999 ? `ideal for ${sp}`
      : t > (c.brook ? 18 : 20) ? `too warm for ${sp} (best ${best} °F)` : `warm for ${sp} (best ${best} °F)`;
    return `Water about ${degf(t)}, ${w}` + (c.ice >= 0.05 ? `; ice on about ${Math.round(c.ice * 100)}% of days` : "");
  };
  const flowWords = c => {
    if (c.dry < 1) return "may run dry: it flows only in some summers";
    if (c.tw) return "flow set by the dam's releases";
    const r = c.ratio, x = r >= 2 ? `${r >= 10 ? Math.round(r) : r.toFixed(1)}×` : r <= 0.25 ? `${r.toFixed(r < 0.1 ? 2 : 1)}×` : "";
    return (r >= 3.5 ? "runoff, high water" : r >= 2 ? "high water" : r <= 0.25 && c.yr ? "summer low flow"
      : r <= 0.05 ? "very low water" : r <= 0.25 ? "low water" : "normal flow") + (x ? ` (about ${x} its typical day)` : "");
  };
  const clarWords = c => c.ntu === null ? "" : (c.ntu < 5 ? "clear" : c.ntu < 10 ? "slightly stained" : c.ntu < 25 ? "stained"
    : c.ntu < 50 ? "murky" : "muddy") + ` (typical ${c.ntu < 10 ? c.ntu.toFixed(1) : Math.round(c.ntu)} NTU)`;
  const oxyWords = c => c.dox === null ? "" : `oxygen about ${Math.round(c.dox)} mg/L${c.dox < 6 ? ", low for trout" : ""}`;
  // the aquatic insects (at the reach's own timing), the big stoneflies in their season where the area has records of
  // them, and the ants, beetles and grasshoppers where they lead
  const hatchWords = c => {
    if (c.rel === null) return "";
    const T = tab(), a = c.relA === null ? c.rel : c.relA, st = T.hatch.st, n = st ? st.n.reduce((x, y) => x + y, 0) : 0;
    const big = c.relS !== null && T.stone && n >= T.stone[1] && c.relS >= T.stone[0];
    const terr = c.relT !== null && c.relT >= T.terr_word[0] && (c.relA === null || c.relT >= c.relA);
    const aq = a >= 1.2 ? "many insects hatching" : a >= 0.8 ? "insects hatching" : a >= 0.4 ? "some insects hatching" : "few insects hatching";
    // the terrestrials that are then in their own season, by name (none named where none is)
    const g = terr ? Object.keys(TERR).filter(k => T.hatch.terr.g[k] && T.hatch.terr.g[k][c.h] >= T.terr_word[1]) : [];
    const tw = g.map(k => TERR[k]).join(g.length > 2 ? ", " : " and ").replace(/, (?=[^,]*$)/, " and ");
    return (big ? (a >= 0.4 ? aq + ", big stoneflies among them" : "big stoneflies hatching") : aq) + (g.length ? `; ${tw} about` : "");
  };
  const TERR = {ants: "ants", beetles: "beetles", hoppers: "hoppers"};
  const sunWords = c => (c.sun >= 0.5 ? `Sun on the water ${clock(c.first)}–${clock(c.last)}` : "No direct sun on the water (terrain)")
    + (c.cp >= 30 ? ` (${Math.round(c.cp)}% tree cover)` : "");
  // the time of day: warm water early and late; cold water when it is warmest, and low (winter trout feed near the
  // bottom: Cunjak & Power 1986-87, CJFAS; French et al. 2014); between, the evening rise (insects drift most from
  // dusk: Waters 1972, Annu. Rev. Entomol. 17:253-272)
  const todWords = c => c.T >= 18 ? "fish early morning and evening, when it is coolest"
    : c.T <= 9 ? "fish late morning into the afternoon, when it is warmest; nymphs near the bottom"
    : (c.e >= 0.45 ? "best in low light, early or late" : "good all day") + "; evening often best";
  // spawning in words: species with the same window together ("brook and brown trout"); in a half-month, what it
  // asks of the angler (the report's wording: watch for redds, clean pale gravel, and don't wade on them)
  const SPN = {brook: "brook", brown: "brown", rainbow: "rainbow", cutthroat: "cutthroat"};
  const inRun = (h, a, b) => a <= b ? h >= a && h <= b : h >= a || h <= b;
  // how the reach knows the species, in the words after its name: a record here (a capital in "sp") none; "reported
  // nearby" ("spn"); else "expected" (a designation, a brook trout patch: no fish on record here)
  const spKnown = (p, k) => { const l = Object.entries(tab().spawn.spp).filter(x => x[1] === k).map(x => x[0]);
    return l.some(c => String(p.sp || "").includes(c)) ? ""
      : l.some(c => String(p.spn || "").split(",").some(t => t.split(":")[0] === c)) ? "reported nearby" : "expected"; };
  const spawnGroups = sw => {
    const g = [];
    sw.forEach(([k, a, b, e, how]) => { const w = how || "", x = g.find(y => y.a === a && y.b === b && y.e === e && y.how === w);
      if (x) x.k.push(k); else g.push({k: [k], a, b, e, how: w}); });
    g.forEach(x => { x.name = x.k.map(k => SPN[k]).join(" and ") + " trout" + (x.how ? ` (${x.how})` : ""); });
    return g;
  };
  const spawnLine = sw => spawnGroups(sw).map(g => `${g.name} ${span(g.a, g.b)}`).join(" · ");
  // low oxygen below the dam (oxyNotes): where the readings are, and in a half-month what they showed
  const MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                 "November", "December"];
  const oxWhere = o => o.mi < 0.2 ? "here" : `${o.mi.toFixed(1)} mi downstream`;
  const oxSite = o => { const s = o.s[4], r = o.s[2] + " at "; return s.startsWith(r) ? s.slice(r.length) : s; };
  const oxLine = ox => ox.map(o => { const ms = o.s[7].map(x => x[0]), n = o.s[7].reduce((a, x) => a + x[1], 0),
      lo = o.s[7].reduce((a, x) => a + x[2], 0);
    const when = ms.every((m, i) => !i || m === ms[i - 1] + 1) ? span((ms[0] - 1) * 2, ms[ms.length - 1] * 2 - 1)
      : ms.map(m => MON[m - 1]).join(", ");
    return `under 6 mg/L in ${lo} of ${n} ${when} readings ${oxWhere(o)} (${oxSite(o)}, ` +
      `${o.s[5] === o.s[6] ? o.s[5] : o.s[5] + "–" + o.s[6]})`; }).join(" · ");
  const oxNow = (ox, h) => ox.map(o => { const x = o.s[7].find(v => v[0] === (h >> 1) + 1);
    return x ? `but ${x[2]} of ${x[1]} ${MONTH[x[0] - 1]} readings ${oxWhere(o)} were under 6 mg/L (lowest ${x[3].toFixed(1)})` : ""; })
    .filter(Boolean).join("; ");
  const spawnNow = (sw, h) => spawnGroups(sw).map(g => { const N = g.name[0].toUpperCase() + g.name.slice(1);
    // where no fish is on record here, the season and what to look for, not that they are spawning here
    return inRun(h, g.a, g.b) ? (g.how ? `${N}: this is their spawning season, so watch for redds (clean, pale gravel) and don't wade on them`
        : `${N} spawning: watch for redds (clean, pale gravel), don't wade on them`)
      : g.e !== g.b && inRun(h, (g.b + 1) % 24, g.e) ? (g.how ? `${N}: any eggs are in the gravel now, so step around redds`
        : `${N} eggs in the gravel: step around redds`) : ""; }).filter(Boolean);

  // ---- what to fish with (troutcal.py FLY_*: the hatch groups with the water they live in and the temperatures they
  // come off at, the flies, spin lures and baits; the user's "What to fish with", 2026-12-02). On reach p in
  // half-month h: the hatches likely on (each group's iNaturalist season round the area, read at the reach's own
  // timing as the aquatic curve is, else the water's temperature on the right side of the year; in water the group
  // lives in), a fly for each by the water's temperature (nymph, emerger, dry), then the flies, lures and baits for
  // the water and the season: terrestrials in their season, a scud on tailwaters and limestone water, an egg where the
  // reach's trout spawn or salmon run, a worm and streamers in high water, small streamers slow in cold water, a
  // sculpin streamer at dusk for big browns. {hatch: [{name, sz, fly}] all those on, show: those the card names, off:
  // {group: why it is not on this reach in any half-month} (tools/hatch_card.py), flies, str, short, spin, bait}; null
  // where the area's tables have no fly part (an older calendar.json)
  const cap = s => s && s[0].toUpperCase() + s.slice(1);
  // the stream-insect samples near a reach (benthic.py; troutcal FLY_SAMPLE): the sites within S.km of it on water of
  // about its size (drainage within S.dex decades; a site off the drawn streams by distance alone). For each group
  // (FLY_GROUPS' order): how many of the samples hold it (hit), of how many that could tell (all: the whole-community
  // ones, less those that name a family without its genera, and any that holds it), the distance to the nearest that holds it
  // (km) and whether that one is on the reach's own creek (at); the same counts on the creek itself (oh, oa): a site on
  // a reach of its name (S.names; benthic.py leaves out a name two creeks near each other have), or within S.near[0] km
  // on water of the same drainage (within S.near[1] decades). exact: the table says how many of a site's samples hold a
  // group (s[7]; older ones don't: then places are counted, ph of pn). Once a reach
  const nearMemo = new WeakMap();
  const nearby = (p, S, a, G) => {
    if (nearMemo.has(p)) return nearMemo.get(p);
    const zero = () => new Array(G).fill(0);
    const o = {n: 0, pn: 0, exact: true, hit: zero(), all: zero(), ph: zero(), km: new Array(G).fill(null), at: zero(), oh: zero(), oa: zero()};
    const [nk, nd] = S.near || [0, 0];
    for (const s of S.sites) {
      const dk = 111.2 * Math.hypot(p.y - s[1], (p.x - s[0]) * Math.cos(rad(p.y)));
      const dx = s[2] != null && a > 0 ? Math.abs(Math.log10(s[2] / a)) : null;
      if (dk > S.km || (dx !== null && dx > S.dex)) continue;
      const own = (s[8] != null && !!p.n && S.names[s[8]] === p.n) || (dx !== null && dk <= nk && dx <= nd);
      const n = s[4], full = s[5] == null ? n : s[5];
      o.n += n; o.pn++;
      let k = 0;
      for (let i = 0; i < G; i++) {
        const on = s[3] >> i & 1, h = !on ? 0 : s[7] ? s[7][k++] : n;
        const x = (s[6] || []).reduce((u, [m, c]) => u + (m >> i & 1 ? c : 0), 0), all = Math.max(h, full - x);
        if (on && n > 1 && !s[7]) o.exact = false;
        o.hit[i] += h; o.all[i] += all;
        if (own) { o.oh[i] += h; o.oa[i] += all; }
        if (on) { o.ph[i]++; if (o.km[i] === null || dk < o.km[i]) { o.km[i] = dk; o.at[i] = own ? 1 : 0; } }
      }
    }
    nearMemo.set(p, o);
    return o;
  };
  // the hatch chart of the river itself (F.charts): its name, inside its box, on water of a tenth of its drainage or more, below
  // or above the dam where the chart says which
  const riverChart = (p, F, tw) => (F.charts || []).find(c => c.n === p.n && p.x >= c.b[0] && p.y >= c.b[1] && p.x <= c.b[2] && p.y <= c.b[3]
    && +p.a >= c.a && (c.tw == null || !!c.tw === !!tw)) || null;
  function fly(p, h, cal, sw) {
    const T = tab(), F = T && T.fly;
    if (!F || !p) return null;
    cal = cal || calendar(p);
    if (!cal) return null;
    const c = cal[h], t = c.T, C = F.c, side = F.west ? "W" : "E", sp = spLetters(p);
    const a = +p.a || 0, gr = p.gr == null ? null : +p.gr;
    // the side of the reach's year: warming from its coldest half-month to its warmest, cooling back; within F.top C
    // of its warmest it is the summer top, where only summer-long hatches (*) come off
    let hot = 0, cold0 = 0;
    for (let i = 1; i < 24; i++) { if (cal[i].T > cal[hot].T) hot = i; if (cal[i].T < cal[cold0].T) cold0 = i; }
    const top = t > cal[hot].T - F.top, side2 = top ? "" : inRun(h, cold0, hot) ? "r" : "f";
    // the water the group lives in: drainage area (km2) and gradient (%) within its bounds
    const habOk = b => (b[0] == null || a >= b[0]) && (b[1] == null || a < b[1]) &&
      (gr == null || ((b[2] == null || a >= C.big || gr >= b[2]) && (b[3] == null || gr <= b[3])));
    const stage = f => t < C.nymph ? f[0] || f[1] || f[2] : t < C.dry ? f[1] || f[0] || f[2] : f[2] || f[1] || f[0];
    const S = F.smp, nb = S && S.sites ? nearby(p, S, a, F.groups.length) : null, hatch = [], off = {};
    // the river's own hatch chart, where one is on file (hatchcharts.py): its insects live here and keep its months
    const ch = riverChart(p, F, c.tw), sprW = [5, 6, 7, 8, 9].reduce((u, i) => u + cal[i].T, 0) / 5;
    // a hatch's season from the hatch charts of this side of the continent (F.win): its first and last half-month at F.s0 C
    // spring water, moved by this reach's own; seasons: [[first, last], ...] in whole half-months
    const dS = Math.max(-F.smax, Math.min(F.smax, sprW - F.s0));
    const seasons = w => w.map(x => { const b0 = Math.round(x[0] + x[1] * dS); return [b0, Math.max(b0, Math.round(x[2] + x[3] * dS))]; });
    const pos = (sp, h) => { let r = -1;            // -1 out of season; 1 in its middle, falling toward its ends
      for (const [x, y] of sp) { const n = ((y - x) % 24 + 24) % 24, d = ((h - x) % 24 + 24) % 24; if (d <= n) r = Math.max(r, 1 - Math.abs(d - n / 2) / (n / 2 + 1)); }
      return r; };
    for (const [i, g] of F.groups.entries()) {
      const d = F.g[g.k], names = g.v.filter(v => v[0] === "*" || v[0] === side);
      const charted = v => ch && ch.g[v[4]];
      // where it lives: found in insect samples on the creek itself, whatever the size and slope rule says; found in those
      // near the reach, on water the group lives in; not, where the samples on the creek itself, or all those near, would
      // hardly all have missed it (S.miss: how often a sample holds the insect where another on the creek, or near, does);
      // else the region's iNaturalist records
      const smp = g.s && nb, q = S && S.miss ? S.miss[g.k] || [0, 0] : [0.65, 0.65];
      const lucky = S && S.p == null ? 1 : S && S.p, all = smp ? nb.all[i] : 0, oa = smp ? nb.oa[i] : 0;
      // a stray: found in almost none of many samples on the creek, or near it (S.few: where so small a share of the samples near
      // hold it, the creek itself seldom does); not asked of the insects whose absence samples can't tell (S.miss null)
      const tells = !S || !S.miss || S.miss[g.k] !== null, own = !!smp && nb.oh[i] > 0 && !(tells && nb.oh[i] < (S.stray || 0) * q[0] * oa);
      const nh = smp ? nb.hit[i] - nb.oh[i] : 0, nn = all - oa, few = !!smp && tells && nh > 0 && nn >= (S.fewn || 1e9) && nh < S.few * (q[0] || 0.65) * nn;
      // missed by the creek's own samples: said of the creek only where few near it hold the insect, or its own are many (samples
      // of one creek are alike: where a third of those near hold it, 5 misses leave it 1 in 4 at the next place, 11 1 in 8)
      const gone = !!smp && !own && oa >= S.absent && Math.pow(1 - q[0], oa) < lucky && (S.p == null || oa >= S.sure || nh < S.near_p * nn);
      const sampled = !!smp && nb.hit[i] > 0 && !gone && (own || !few);
      let no = "";
      if (gone) no = `${nb.oh[i] ? `in only ${nb.oh[i]} of` : "not in"} ${oa} samples on this creek`;
      else if (few && !own) no = `in only ${nh} of ${nn} samples near`;
      else if (smp && !sampled && all >= S.absent && Math.pow(1 - q[0], oa) * Math.pow(1 - q[1], all - oa) < lucky) no = `not in ${all} samples near`;
      else if (smp && !sampled && S.miss && S.miss[g.k] === 0) no = "seldom found by samples, and by none near";
      else if (smp && !own && p.dr && S.lime && S.lime.includes(g.k)) no = "scarce in limestone water, and in no sample on this creek";
      else if (!sampled && (!d || d.n < F.pres)) no = "no sample or record near";
      else if (!own && !habOk(g.hab) && !(smp && nn >= S.fewn && nh >= S.many * nn)) no = "not its water by size and slope";
      else if (g.s && ch && ch.full && !own && !(ch.any && /caddis|sedge/.test(g.k + names.map(v => v[4]).join()))) no = "not on this river's hatch chart";
      // when: by the water, for the hatches without charts enough and those that hatch all year (below)
      const pu = S && S.pu && S.pu[i], x = Math.round(h - (c.sh || 0));
      const byPu = !!pu && pu.reduce((u, v) => u + v, 0) >= S.pupae && [-1, 0, 1].some(o => pu[((x + o) % 24 + 24) % 24] > 0);
      // the region's records where they have a clear season, else the water; the water always for the groups with g.t 1, and
      // with g.t a side ("E") for their spring and fall hatches on that side, whose records there are mostly summer adults at
      // lights (their summer-long hatches keep the records: those adults are their season; troutcal.py FLY_GROUPS)
      const pk = !d || d.rel[0] === null ? 0 : Math.max(...d.rel), rec = !byPu && !!d && d.n >= F.timed && pk >= F.peak;
      const r = rec ? at(d.rel, h - (c.sh || 0)) : 0, rOk = r >= Math.max(1, 0.5 * pk);
      const wtAll = g.t === 1 || g.t === true, wtSide = !wtAll && g.t === side;
      const byRec = v => rec && !wtAll && !(wtSide && v[3] !== "s");
      // a named hatch whose window holds the water (timed by the records: the nearest within F.slack, in a half-month the
      // records hold), on its side of the reach's year (warming, cooling; the summer top for summer-long hatches only); a
      // spring or fall hatch only where the water as it would be without a dam above (c.T0) reaches the hatch's lowest
      // temperature too: a tailwater's winter water, held at T.tail[0] by the dam, doesn't start spring hatches in January
      // or keep fall ones on all winter (the same test as the window's on a free-flowing reach)
      const dist = v => t < v[1] ? v[1] - t : t >= v[2] ? t - v[2] : 0, sl = v => byRec(v) || byPu ? F.slack : 0;
      const t0 = c.T0 == null ? t : c.T0;
      const win = v => F.win && F.win[v[4]];
      // (a hatch that follows another of its insects, as the Flavs the green drakes, not before that one's season has begun)
      const after = v => names.slice(0, names.indexOf(v)).every(u => !win(u) || seasons(win(u)).some(([b0]) => ((h - b0) % 24 + 24) % 24 < 12));
      const wet = names.filter(v => !win(v) && !charted(v) && after(v) && (v[3] === "*" || v[3] === side2 || v[3] === "s" && side2 !== "f")
        && (v[3] === "*" || v[3] === "s" || t0 >= v[1] - sl(v)) && dist(v) <= sl(v) && (!byRec(v) || rOk))
        .sort((x, y) => dist(x) - dist(y))[0];
      let any = false, dam = "";
      for (const v of names) {
        const lst = charted(v);
        let s = -1, tb = "";
        if (lst) { any = true; s = pos(lst, h); tb = "c"; }
        else if (no || v[9] === "c") continue;
        else if (smp && !own && c.tw && S.dam && S.dam.includes(v[4])) { dam = "scarce below dams, and in no sample on this creek"; continue; }
        else if (win(v)) { any = true; const z = seasons(win(v)); s = pos(z, h); tb = "a"; if (s < 0 && byPu && (pos(z, h + 1) >= 0 || pos(z, h + 23) >= 0)) { s = 0; tb = "p"; } }
        else if (v === wet) { any = true; s = byPu ? 1 : byRec(v) ? r / pk : 0.8; tb = byPu ? "p" : byRec(v) ? "i" : "w"; }
        if (s < 0) continue;
        const w = g.wc && t < C.dry ? g.wc : F.pw && g.s !== 0 ? F.pw[v[4]] || 0.4 : g.w;
        hatch.push({k: g.k, name: v[4], sz: v[5], fly: stage(v.slice(6, 9)), s: w * (tb === "c" || tb === "a" ? F.end + (1 - F.end) * s : s),
                    b: sampled ? "s" : lst ? "c" : "r", smp: sampled ? sampleWords(nb, i) : "", tb});
      }
      if (!any && (no || dam)) off[g.k] = no || dam;
    }
    hatch.sort((x, y) => y.s - x.s);
    // the ones the card names: F.show at most, the midges (they hatch all year) only while fewer than F.show - 1 others are on
    const others = hatch.filter(x => x.k !== "midges"), N = F.show || 4;
    const show = (others.length >= N - 1 ? others : hatch).slice(0, N);
    // the terrestrials then in their own season (hatchWords' groups), from the water's warm half on
    const tw = T.terr_word, tg = T.hatch && T.hatch.terr, terr = [];
    if (tg && c.relT !== null && c.relT >= tw[0] && t >= C.dry)
      Object.keys(F.terr).forEach(k => { if (tg.g[k] && tg.g[k][h] >= tw[1]) terr.push(F.terr[k]); });
    const high = c.ratio >= C.high, cold = t < C.cold, big = a >= C.big, brown = /n/i.test(sp);
    // eggs drift while the reach's trout spawn and the half-month after (spawn()); salmon spawn in the fall
    // (Sep-Nov), steelhead in the spring (Mar-May)
    const sws = (sw || spawn(p, cal)).some(x => inRun(h, x[1], (x[2] + 1) % 24));
    const eggs = sws || (/[koypua]/i.test(sp.replace(/\d/g, "")) && h >= 16 && h <= 21) || (/s/i.test(sp) && h >= 4 && h <= 9);
    // the named hatches' flies first, then the terrestrials, the water's own (scud, egg, worm), the lesser hatches'
    const flies = [], add = f => { if (f && !flies.includes(f)) flies.push(f); };
    show.slice(0, 3).filter(x => x.s >= C.name).forEach(x => add(x.fly));
    terr.forEach(add);
    if ((c.tw || p.dr) && t >= 4) add(F.more.scud);
    if (eggs) add(F.more.egg);
    if (high) add(F.more.worm);
    show.slice(0, 3).forEach(x => add(x.fly));
    if (!hatch.length && !cold && t >= C.dry)
      add(gr != null && gr >= 3 ? F.more.attractor[1] : /[bc]/i.test(sp) || c.brook ? F.more.attractor[2] : F.more.attractor[0]);
    if (flies.length < 3) add(side === "W" && gr != null && gr >= 1 && a >= 30 ? F.more.nymph[1] : F.more.nymph[0]);
    const sm = big ? F.more.streamer[1] : F.more.streamer[0];
    const str = cold ? [sm + " slow in deep runs", "small streamers in deep runs"]
      : high ? [sm + " along the banks", "streamers along the banks"]
      : big && brown && t < C.warm ? [F.more.streamer[1] + " at dusk", "a sculpin streamer at dusk"] : null;
    const names = show.filter(x => x.s >= C.name).slice(0, 2).map(x => x.name);
    const pick = flies.slice(0, str ? 2 : 3).concat(str ? [str[1]] : []);
    const short = (names.length ? cap(names.join(" and ")) + " hatching · try " : "Try ") + pick.join(", ");
    const sz = F.spin.find(x => x[0] == null || a < x[0])[1];
    const how = [high ? "a size up and bright" : "", cold ? "slow near the bottom" : ""].filter(Boolean).join(", ");
    const spin = sz + (how ? ", " + how : "") + (big && brown && !cold ? " · a 3-in minnow plug at dusk" : "");
    const bait = ["worms", eggs || h >= 18 || h <= 5 ? "salmon eggs" : "", terr.includes(F.terr.hoppers) ? "crickets or hoppers" : "",
                  p.ss != null ? "dough bait for stocked trout" : ""].filter(Boolean).join(", ");
    return {hatch, show, words: show.length ? timeWords(show, ch, F.west) : "", off, flies, str, short, spin, bait};
  }
  // an insect's tick: in how many of the samples near the reach that could tell it was found (nearby()), and how far the
  // nearest of those that hold it is; with an older table, which doesn't say how many of a place's samples hold it, the places
  // a line an insect on a phone: short words, the rest under the list
  const miles = km => km < 0.8 ? "<1 mi" : `${Math.round(km / 1.609344)} mi`;
  const sampleWords = (b, i) => { const [h, n, one] = b.exact ? [b.hit[i], b.all[i], "sample"] : [b.ph[i], b.pn, "sampled place"];
    return (n === 1 ? `in the only ${one}, ` : `in ${h} of ${n} ${one}s, ${b.at[i] ? "" : "nearest "}`) + (b.at[i] ? "this creek " : "") + miles(b.km[i]); };
  // what the hatches' times come from, in a line or two (tb): c, the river's own hatch chart, named; a, the hatch charts of this
  // side of the continent moved by the reach's spring water; w, the water's temperature as the maps estimate it; i, dated records
  // in the region at that timing; p, samples that held pupae
  const listed = xs => xs.join(", ").replace(/, (?=[^,]*$)/, " and ");
  const timeWords = (show, ch, west) => {
    const by = t => show.some(x => x.tb === t), c = show.filter(x => x.tb === "c").map(x => x.name);
    const of = listed([by("a") ? `charts of ${west ? "western" : "eastern"} trout rivers` : "", by("i") ? "dated sightings in the region" : "",
      by("p") ? "pupae in samples" : "", by("a") || by("i") || by("w") ? "our estimated water temperature" : ""].filter(Boolean));
    const own = c.length ? `${ch.n}'s own chart${ch.src.length > 1 ? "s" : ""} (${ch.src.join("; ")})` : "";
    return !c.length ? `Hatch times worked out from ${of}.` : !of ? `Hatch times from ${own}.`
      : `Times of ${listed(c)} from ${own}; the rest worked out from ${of}.`; };
  const flyLines = k => !k ? "" : `<div class="calfk">` +
    (k.show.length ? `<div><span class="calt">Hatching</span></div>` + k.show.map(x => `<div class="calhx">${esc(`${x.name} ${x.sz}`)}` +
      (x.smp ? ` <span class="cdm calk">✓ ${esc(x.smp)}</span>` : "") + "</div>").join("") +
      `<div class="cdm calk">${k.show.some(x => x.smp) ? `✓ found in insect samples within ${Math.round(tab().fly.smp.km / 1.609344)} mi on water of like size; the nearest that holds it. ` : ""}${esc(k.words)}</div>` : "") +
    `<div><span class="calt">Flies</span> ${esc(k.flies.concat(k.str ? [k.str[0]] : []).join(", "))}</div>` +
    `<div><span class="calt">Spin</span> ${esc(k.spin)}</div>` +
    `<div><span class="calt">Bait, where allowed</span> ${esc(k.bait)}</div></div>`;

  // g: the USGS gauge on the reach's creek (06_map.py: p.g); under "now" its latest reading, beside the flow's note
  // (map_gauges.js fills the line when the popup opens); p: the reach, for what to fish with
  function detail(cal, h, nowH, g, sw, ox, p) {
    const c = cal[h], [, w] = why(c), [lab] = cls(c);
    const line = xs => { const s = xs.filter(Boolean).map(esc).join(" · "); return s && s[0].toUpperCase() + s.slice(1); };
    return `<b>${h === nowH ? "Usual for " : ""}${hName(h)}</b>: ${lab} (${c.score})` + (w ? ` · ${w}` : "") +
      `<div>${line([water(c), flowWords(c)])}</div>` +
      (h === nowH && g && window.gaugeLive ? `<div class="glc" data-gauge-now="${esc(g)}"></div>` : "") +
      `<div>${line([clarWords(c), [oxyWords(c), ox ? oxNow(ox, h) : ""].filter(Boolean).join(", "), hatchWords(c)])}</div>` +
      `<div>${esc(sunWords(c))} · <i>${esc(todWords(c))}</i></div>` +
      (sw ? spawnNow(sw, h).map(s => `<div>${esc(s)}</div>`).join("") : "") +
      (p ? flyLines(fly(p, h, cal, sw)) : "") +
      `<div class="cdm calk">Darker = better · tap a half-month · conditions only, not legal seasons</div>`;
  }

  // the "Best" line and the worst stretches, with their reason
  function summary(cal) {
    const top = Math.max(...cal.map(c => c.score)), cut = Math.max(top - 10, 15);
    const best = runs(cal, c => c.score >= cut).map(([a, b]) => span(a, b)).join(", ");
    const at = top >= 55 ? "" : top >= 35 ? " (fair at best)" : " (poor all year)";
    const word = {icecold: "near-freezing water", cold: "cold water", warm: "warm water", runoff: "runoff", low: "very low water",
                  dry: "may run dry", sun: "bright open water", shade: "no sun on the water", ice: "ice", murky: "murky water",
                  oxygen: "low oxygen", hatch: "few insects about", "": "several reasons"};
    const say = r => {
      const hs = hsOf(r), n = {};
      hs.forEach(h => { const k = why(cal[h])[0]; n[k] = (n[k] || 0) + 1; });
      const key = Object.keys(n).sort((x, y) => n[y] - n[x])[0], ts = hs.map(h => cal[h].T), ice = Math.max(...hs.map(h => cal[h].ice));
      const val = key === "warm" ? `, up to ${degf(Math.max(...ts))}` : key === "cold" || key === "icecold"
        ? `, ${degf(Math.min(...ts))}` + (ice >= 0.1 ? `, ice on up to ${Math.round(ice * 100)}% of days` : "")
        : key === "runoff" ? `, ${Math.round(Math.max(...hs.map(h => cal[h].ratio)) * 10) / 10}× its typical day`
        : key === "ice" ? `, ${Math.round(Math.max(...hs.map(h => cal[h].ice)) * 100)}% of days` : "";
      return [hs.length, `${span(...r)}: ${word[key]}${val}`];
    };
    // the stretches under 35 (two at most, the longest); with none, the lowest
    let worst = runs(cal, c => c.score < 35).map(say).sort((a, b) => b[0] - a[0]).slice(0, 2).map(x => x[1]);
    if (!worst.length) {
      const bot = Math.min(...cal.map(c => c.score));
      worst = runs(cal, c => c.score <= bot + 5).map(say).sort((a, b) => b[0] - a[0]).slice(0, 1).map(x => x[1]);
    }
    return [best + at, worst.join(" · ")];
  }

  let seq = 0;
  const kept = {};
  window.calRow = function (p) {
    const cal = calendar(p);
    if (!cal) return "";
    const key = ++seq, nowH = now(), T = tab(),
      sw = spawn(p, cal).map(x => [...x, spKnown(p, x[0])]);
    const ox = oxyNotes(p).map(i => { const s = T.oxylow[i];
      return {s, mi: 111.2 * Math.hypot(p.y - s[1], (p.x - s[0]) * Math.cos(rad(p.y))) / 1.609344}; });
    // on land closed to entry (closedwaters.py) nothing of when to go or what to fish with: only what lives there and the water,
    // as rows of their own (map_shell.js puts them under Trout and Water)
    if (p.shut != null)
      return (sw.length ? `<tr><td>Spawning</td><td>${esc(spawnLine(sw))}</td></tr>` : "") +
        (ox.length ? `<tr><td>Oxygen</td><td>${esc(oxLine(ox))}</td></tr>` : "");
    kept[key] = {cal, nowH, g: p.g, sw, ox, p};
    const cells = cal.map(c => { const [lab, q] = cls(c);
      return `<i class="${q}${c.h === nowH ? " now sel" : ""}" title="${hName(c.h)}: ${lab} ${c.score}"></i>`; }).join("");
    const [best, worst] = summary(cal);
    // a delayed-harvest section: its catch-and-release window under the half-months (the one legal season the maps
    // show, the user's "DH windows only", 2026-12-01), from the stocked score's season (map_score.js ssParts, stocked.py)
    const sr = window.ssParts ? window.ssParts(p) : null, dhw = sr && sr.dh && sr.how === "d" ? sr.hs : null;
    const dhBand = dhw ? `<div class="caldh" title="Delayed harvest">${Array.from({length: 24}, (_, h) =>
      `<i${dhw.has(h) ? ' class="on"' : ""}></i>`).join("")}</div>` : "";
    return `<tr class="calr"><td colspan="2" class="calc"><div class="calh"><span class="calt">Best time</span> ${best}</div>` +
      `<div class="cal" data-k="${key}" onclick="calTap(event,this)"><div class="cals">${cells}</div>${dhBand}` +
      `<div class="calm">${MON.map(m => `<span>${m[0]}</span>`).join("")}</div></div>` +
      (worst ? `<div class="calw"><span class="calt">Worst</span> ${worst}</div>` : "") +
      (p.dh ? `<div class="calw"><span class="calt">${dhBand ? '<i class="caldk"></i>' : ""}Delayed harvest</span> ${esc(p.dh.replace(/^Delayed harvest /, ""))}</div>` : "") +
      (sw.length ? `<div class="calw"><span class="calt">Spawning</span> ${esc(spawnLine(sw))}</div>` : "") +
      (ox.length ? `<div class="calw"><span class="calt">Oxygen</span> ${esc(oxLine(ox))}</div>` : "") +
      `<div class="cald">${detail(cal, nowH, nowH, p.g, sw, ox, p)}</div></td></tr>`;
  };
  // a tap on the row: the half-month under the finger, its reasons below. The calendar is marked as tapped and the
  // pages re-place the popup ("fs-toggle"): on a phone they keep it in view whole, as they do the fish score's open
  // breakdown, the legend folded while it is in the way (map_phone.js, map3d.html)
  window.calTap = (ev, el) => {
    const k = kept[el.dataset.k], strip = el.querySelector(".cals");
    if (!k || !strip) return;
    const r = strip.getBoundingClientRect(), h = Math.min(23, Math.max(0, Math.floor((ev.clientX - r.left) / r.width * 24)));
    strip.querySelectorAll("i").forEach((c, i) => c.classList.toggle("sel", i === h));
    const box = el.parentNode.querySelector(".cald");
    if (box) { box.innerHTML = detail(k.cal, h, k.nowH, k.g, k.sw, k.ox, k.p); if (window.gaugeLive) gaugeLive.fill(box); }
    el.parentNode.classList.add("tapped");
    ev.stopPropagation();
    document.dispatchEvent(new CustomEvent("fs-toggle", {detail: el}));
  };
  // the calendar's line follows the fish score's in every stream popup (map_score.js's fsRow), on any page that has
  // the area's tables
  if (typeof window.fsRow === "function" && !window.fsRow.cal) {
    const fs0 = window.fsRow;
    window.fsRow = p => fs0(p) + (tab() ? window.calRow(p) : "");
    window.fsRow.cal = true;
  }
  // what the "Today" sum shares with the calendar (map_today.js): the insects' part of a half-month (half()'s sB) from a
  // reach's summer water and what the half-month's own air moves it by (airPart()), and the sun's height (declination, deg) on a day
  const food = (T, wt, tw, h, air = 0.0) => {
    const hc = T.hatch, sh = tw || wt === null || !T.hshift ? 0.0 : hatchShift(T, T.water, wt, h, air);
    const a = hc.rel[0] === null ? null : at(hc.rel, h - sh), t = hc.terr && hc.terr.rel[0] !== null ? hc.terr.rel[h] : null;
    const rel = a === null ? t : t === null ? a : Math.max(a, t);
    return rel === null ? 1.0 : T.hatch_lo + (1 - T.hatch_lo) * Math.min(Math.max(rel, 0.0), 1.0);
  };
  const decl = day => 23.45 * Math.sin(rad(360 * (284 + (Date.parse(day) - Date.parse(day.slice(0, 4) + "-01-01")) / 864e5 + 1) / 365));
  // the maps' "When" choice: the fish score scaled by how half-month h rates on the creek (null: no calendar here)
  window.troutCal = {calendar, score, spawn, oxyNotes, name: hName, now, fly: (p, h) => fly(p, h == null ? now() : h),
                     fishIn: (p, h) => { const s = score(p, h); return s === null ? null : Math.round(p.fs * s / 100); },
                     ready: () => !!tab(), core: {lin, at, doSat, food, decl, airPart}};

  if (typeof document !== "undefined" && !document.getElementById("cal-style")) {
    const st = document.createElement("style");
    st.id = "cal-style";
    // 5 ordinal steps of one blue ramp (light = worse)
    st.textContent = ".pp td.calc.calc{white-space:normal;color:#1d1d1f;padding:5px 0 3px;border-top:1px solid #e3e7ec;" +
      "border-bottom:1px solid #e3e7ec}.calt{color:#6b7280;margin-right:3px}.calh,.calw{line-height:1.35}.calw{margin-top:2px}" +
      ".cal{margin:4px 0 1px;cursor:pointer;-webkit-tap-highlight-color:transparent}" +
      ".cals{display:grid;grid-template-columns:repeat(24,1fr);gap:1px}.cals i{height:16px;border-radius:2px;position:relative}" +
      ".cals i.sel{box-shadow:0 0 0 1.5px #fff,0 0 0 3px #1d1d1f;z-index:1}" +
      ".cals i.now::after{content:'';position:absolute;left:50%;bottom:2px;width:4px;height:4px;margin-left:-2px;border-radius:50%;background:#fff}" +
      ".caldh{display:grid;grid-template-columns:repeat(24,1fr);gap:1px;margin-top:2px}.caldh i{height:4px;border-radius:1px}" +
      ".caldh i.on,.caldk{background:#e8590c}.caldk{display:inline-block;width:10px;height:4px;border-radius:1px;margin:0 4px 2px 0}" +
      ".calm{display:grid;grid-template-columns:repeat(12,1fr);font-size:10px;color:#6b7280;text-align:center;margin-top:1px}" +
      ".q4{background:#104281}.q3{background:#1c5cab}.q2{background:#2a78d6}.q1{background:#5598e7}.q0{background:#86b6ef}" +
      ".cald{margin-top:4px;padding:4px 6px;background:#f4f6f8;border-radius:6px;line-height:1.35}" +
      ".pp .cald b{font-size:12px}.cdm{color:#6b7280}.calk{font-size:10.5px;margin-top:1px}.calhx{padding-left:8px;text-indent:-4px}" +
      ".calfk{margin-top:4px;padding-top:3px;border-top:1px solid #dde2e8}" +
      // the "When" choice under the fish score's colour key (map_drainages.js, map3d.html)
      ".calwhen{display:flex;align-items:center;gap:6px;margin:5px 0 3px;font-size:12px;color:#1d1d1f}" +
      ".calwhen select{font:inherit;font-size:12px;flex:1;min-width:0;border:1px solid #c9ced6;border-radius:5px;" +
      "background:#fff;color:#1d1d1f;padding:2px 3px}";
    document.head.appendChild(st);
  }
})();
