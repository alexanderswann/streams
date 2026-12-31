// "Today" in the fish score colours and on the creek cards: the fish score x how the creek fishes today (the user,
// 2026-12-28: "like our calendar but live"). todaylive.py says what it is and makes today_data.js (window.TODAY), which
// loads only once Today is picked. This file reads the live numbers in the visitor's own browser and does the sum:
//   flow     USGS's latest readings (map_gauges.js latest(); yesterday's daily means say rising or falling), each judged
//            against that gauge's own usual for the date; a creek with no gauge takes the nearby gauges' standing
//            (kriging by distance and size); below a dam only the creek's own gauge
//   water    the calendar's usual temperature for the date, moved by how far the nearby USGS thermometers are from their
//            own usual (yesterday's highs, then the change in the air); the creek's own thermometer where it has one
//   weather  Open-Meteo at a few fixed points of the map: rain (muddy, rising water; the days ahead), sun, air, pressure
//            (shown, never scored)
//   springs  on a map that has them (todaylive.springs): a creek that springs feed takes its neighbours' news in part only,
//            for flow and water alike, and a creek where a thermometer once stood starts from its own usual year
// The rest is the calendar's own (map_calendar.js): light, oxygen, ice, insects. No key and no place of the visitor's
// goes out. With no live data a creek reads as usual for the date, and says so.
// window.troutToday: init(map, redraw), set(on, past day), card(reach, its number, stocked), key(), expr(...) the map's
// colours; core: the parts the tests use (tools/today_test).
(function () {
  "use strict";
  const API = "https://api.waterdata.usgs.gov/ogcapi/v0/collections/daily/items";
  const LATEST = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/latest-continuous/items";
  const FORECAST = "https://api.open-meteo.com/v1/forecast", ARCHIVE = "https://archive-api.open-meteo.com/v1/archive";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const LBLX = () => window.LBL || (window.MAP3D || {}).lbl || {};
  const cal = () => LBLX().cal || null, K = () => window.troutCal.core;
  const clip = (v, a, b) => Math.min(Math.max(v, a), b), l10 = Math.log10, rad = d => d * Math.PI / 180;
  const miles = (y0, x0, y1, x1) => 69.05 * Math.hypot(y0 - y1, (x0 - x1) * Math.cos(rad((y0 + y1) / 2)));
  // a standard normal's share below z, in per cent
  const pct = z => { const t = 1 / (1 + 0.2316419 * Math.abs(z)), d = 0.3989423 * Math.exp(-z * z / 2);
    const p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274)))); return 100 * (z > 0 ? 1 - p : p); };
  const ZPC = {5: -1.645, 10: -1.282, 25: -0.674, 50: 0, 75: 0.674, 90: 1.282, 95: 1.645};

  // ---- the day: at the map's place, not the visitor's (a visitor out West looks at the East's creeks) ----
  let asof = null;                 // "2026-05-20": a past day (the address's when=...; for checks), else null: today
  const iso = t => new Date(t).toISOString().slice(0, 10);
  const day0 = () => asof || iso(Date.now() + ((cal() || {}).tz || -5) * 3600e3 + 3600e3 * ((cal() || {}).dst ? 0.5 : 0));
  const plus = (d, n) => iso(Date.parse(d + "T12:00:00Z") + n * 864e5);
  // a day as a place in the 24 half-months, whose middles are the 8th and the 23rd
  const place = d => { const [, m, a] = d.split("-").map(Number); return 2 * (m - 1) + (a - 8) / 15; };
  const halfOf = d => { const [, m, a] = d.split("-").map(Number); return 2 * (m - 1) + (a > 15 ? 1 : 0); };

  // ---- today_data.js, unpacked ----
  let X = null;
  const dig = c => { const v = c - 35; return c > 92 ? v - 1 : v; };         // todaylive.ALPHA
  function unpack() {
    const D = window.TODAY;
    if (X || !D) return X;
    const n = D.n, C = D.cols, one = s => { const a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = dig(s.charCodeAt(i)); return a; };
    const two = s => { const a = new Uint16Array(s.length / 2); for (let i = 0; i < a.length; i++) a[i] = dig(s.charCodeAt(2 * i)) * 90 + dig(s.charCodeAt(2 * i + 1)); return a; };
    X = {D, n, P: D.par, cell: two(C.c), la: one(C.a), wt: two(C.t), e: one(C.e), W: one(C.w), f: one(C.f), el: one(C.l), dr: two(C.d),
         own: new Map(Object.entries(D.own).map(([i, s]) => [+i, s])), g: D.g.map(([s, y, x, a, reg, yr, q]) => ({s, y, x, a, reg, yr, q})),
         w: D.w.map(([s, y, x, reg, u]) => ({s, y, x, reg, u}))};
    X.gi = new Map(X.g.map((g, i) => [g.s, i]));
    X.hd = new Map(); (D.hd || []).forEach(([d, many, q]) => { let v = 0; q.split(",").forEach(s => X.hd.set(v += parseInt(s, 36), [d, many])); });      // days of water behind the dams above (todaylive.held_days)
    X.ov = new Map();                   // a map without flows in cfs: from 1 + the digit / 10 times its usual on, a creek is over the line of danger (overLine())
    if (D.ov) { let v = 0; D.ov[0].split(",").forEach((d, k) => X.ov.set(v += parseInt(d, 36), D.ov[1].slice(24 * k, 24 * k + 24))); }
    X.arm = new Set(D.arm || []);        // the side arms of dammed rivers: the river's gauge stands beside them (todaylive.river_arms)
    const byRiver = l => { const o = new Map(); (l || []).forEach(([s, q, m, w]) => { let v = 0; q.split(",").forEach((d, n) => o.set(v += parseInt(d, 36), [s, parseInt(m[n], 36), w || 0])); }); return o; };
    X.rv = byRiver(D.rv); X.rv2 = byRiver(D.rv2);      // the river's gauge, and the one that may speak for it when it is silent
    if (D.sp) {                      // what we hold on springs (todaylive.springs)
      const c = one(D.cv);
      X.S = one(D.sp); X.part = D.part; X.cs = D.cs || {}; X.rs = D.rs || {}; X.odds = D.odds || []; X.u = D.u; X.slow = D.slow;
      X.cv = i => Array.from(c.subarray(24 * i, 24 * i + 24), v => 31 + 0.6 * v);
      X.g.forEach((g, i) => { g.k = D.gk[i]; g.slow = D.slow[1][i]; });
    }
    if (D.ql) { X.ql = two(D.ql); X.qs = one(D.qs); X.qk = one(D.qk); X.fl = D.fl; X.qf = D.qf || {}; X.qc = D.qc ? one(D.qc) : null; }      // the usual flow in cfs (todaylive.flows)
    X.cl = new Set(); if (D.cl) { let v = 0; D.cl.split(",").forEach(d => X.cl.add(v += parseInt(d, 36))); }      // on clay, not measured: no figure
    return X;
  }
  // a reach's kind by its springs (todaylive.SPRING_CODES): the names of par.heat's and par.sure's rows
  const kindOf = i => { const s = X.S ? X.S[i] : 0; return (s >= 4 && s <= 6) || s === 13 ? "spring" : s === 7 ? "partly" : (s >= 8 && s <= 12) || s === 16 ? "ordinary" : "unknown"; };
  const where = c => { const [y0, x0, s, nx] = X.D.cell; return [y0 + (Math.floor(c / nx) + 0.5) * s, x0 + (c % nx + 0.5) * s]; };

  // ---- a gauge against its own usual for the date ----
  // its percentiles on a day (log10 cfs), between the half-months' values
  function usualQ(g, x) {
    const m = X.D.pc.length, i = Math.floor(x), f = x - i, a = ((i % 24) + 24) % 24, b = (a + 1) % 24;
    return X.D.pc.map((_, k) => g.yr + (g.q[a * m + k] * (1 - f) + g.q[b * m + k] * f) / 100);
  }
  // a flow's standing: z (a normal's, 0 the usual, held to 3), r (log10 of flow over the usual)
  function stand(g, cfs, x) {
    const v = l10(Math.max(cfs, 0.01)), q = usualQ(g, x).map((c, k) => c + k * 1e-5), z = X.D.pc.map(p => ZPC[p]), n = q.length;
    const lo = (z[2] - z[0]) / Math.max(q[2] - q[0], 0.05), hi = (z[n - 1] - z[n - 3]) / Math.max(q[n - 1] - q[n - 3], 0.05);
    let s = v <= q[0] ? z[0] + (v - q[0]) * lo : v >= q[n - 1] ? z[n - 1] + (v - q[n - 1]) * hi : 0;
    if (v > q[0] && v < q[n - 1]) for (let k = 1; k < n; k++) if (v <= q[k]) { s = z[k - 1] + (z[k] - z[k - 1]) * (v - q[k - 1]) / (q[k] - q[k - 1]); break; }
    return {z: clip(s, -3, 3), r: v - q[X.D.pc.indexOf(50)], usual: 10 ** q[X.D.pc.indexOf(50)]};
  }

  // a reach's usual flow on a day, cfs: its gauge's own, else the estimate (null: none, as below a dam)
  function usualCfs(i, x) {
    const g = X.g[X.gi.get(X.own.get(i))];
    if (g) return 10 ** usualQ(g, x)[X.D.pc.indexOf(50)];
    if (!X.ql || !X.ql[i]) return null;
    const a = Math.floor(x), f = x - a, c = X.fl.shapes[X.qs[i]], k = ((a % 24) + 24) % 24;
    return Math.exp((X.ql[i] - 1000 + c[k] * (1 - f) + c[(k + 1) % 24] * f) / 100);
  }

  // ---- the nearby gauges' standing, anywhere: simple kriging (par.gp: miles, decades of drainage, noise, mean) ----
  const cov = (d, a) => { const [L, S, , m] = X.P.gp; return Math.exp(-d / L) * Math.exp(-Math.abs(a) / S) + m; };
  function solve(A, B) {          // A (n x n, symmetric) \ B (n x k), by elimination with pivots
    const n = A.length, k = B[0].length;
    A = A.map((r, i) => Float64Array.from([...r, ...B[i]]));
    for (let c = 0; c < n; c++) {
      let p = c;
      for (let r = c + 1; r < n; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]];
      for (let r = c + 1; r < n; r++) { const f = A[r][c] / A[c][c]; if (f) for (let j = c; j < n + k; j++) A[r][j] -= f * A[c][j]; }
    }
    const out = Array.from({length: n}, () => new Float64Array(k));
    for (let c = n - 1; c >= 0; c--) for (let j = 0; j < k; j++) {
      let v = A[c][n + j];
      for (let r = c + 1; r < n; r++) v -= A[c][r] * out[r][j];
      out[c][j] = v / A[c][c];
    }
    return out;
  }
  // rows: [{y, x, a, v: [values]}] -> each row's weights: a place's value is the sum of its covariance with a row x them
  function krige(rows) {
    if (rows.length < 3) return null;
    const M = rows.map((p, i) => rows.map((q, j) => i === j ? 1 + X.P.gp[3] + X.P.gp[2] : cov(miles(p.y, p.x, q.y, q.x), p.a - q.a)));
    return solve(M, rows.map(r => r.v));
  }

  // ---- the live numbers -> what the sum reads. S: {day, t (ms), flow: {site: [cfs, ms, ice 0/1, cfs yesterday]},
  // temp: {site: yesterday's high, deg F}, now: {site: [deg F, ms]}, wx: {t: [days], p: [{a, ax, r, sun, cl, pr, pp}]}, err} ----
  let L = null;
  function digest(S) {
    unpack();
    const x = place(S.day), rows = [], more = [], late = [], own = new Map(), iced = [], sl = X.slow, n = sl ? (Date.parse(S.day) - Date.parse(sl[0])) / 864e5 : -1;
    // each gauge's last month and last year, from the day they were worked out on to today: the days between count as halfway
    // from its standing then to today's (up to 60 days on it tests the same). A day before that has neither
    const roll = (g, r) => { if (!g.slow || n < 0) return [r, r]; const m = (g.slow[0] / 1000 + r) / 2, [a, b] = X.P.spring.half.map(h => 0.5 ** (n / h)); return [a * g.slow[1] / 1000 + (1 - a) * m, b * g.slow[2] / 1000 + (1 - b) * m]; };
    // a reading counts for par.oldq hours: from there on the gauges near are as good on a day the creeks rise, and they see the high water
    // (tools/today_test/gaps/oldread.py). Where fewer than three are that fresh (no signal since the morning, USGS silent) nothing is better
    // than the old ones: par.old. An older one still warns (L.all)
    const age = v => asof || !(v[1] > 0) ? 0 : (Date.now() - v[1]) / 3600e3, lim = X.g.filter(g => { const v = S.flow[g.s]; return v && !v[2] && v[0] != null && g.reg !== 1 && age(v) <= X.P.oldq; }).length < 3 ? X.P.old : X.P.oldq;
    X.g.forEach(g => {
      const v = S.flow[g.s];
      if (!v) return;
      if (v[2]) { iced.push([g, 1]); return; }
      if (v[0] == null) return;
      iced.push([g, 0]);
      const s = stand(g, v[0], x), b = v[3] == null ? null : stand(g, v[3], place(plus(S.day, -1)));
      s.rise = b ? s.r - b.r : 0; s.cfs = v[0]; s.t = v[1]; s.corps = !!v[4]; s.aged = age(v) > lim;
      own.set(g.s, s);
      if (g.reg !== 1) (s.aged ? late : g.reg ? more : rows).push({y: g.y, x: g.x, a: g.a, s: g.s, k: g.k, v: [s.z, s.r, s.rise, ...(sl ? roll(g, s.r) : [])]});
    });
    // (with fewer than three open there is no estimate at all: in deep frost such a gauge is the third in Vermont and speaks in full)
    if (rows.length < 3) rows.push(...more.splice(0));
    const wrows = X.w.filter(w => !w.reg && S.temp[w.s] != null).map(w => ({w, d: S.temp[w.s] - K().at(w.u, place(plus(S.day, -1)))}));
    L = {S, x, h: halfOf(S.day), rows, own, iced, wrows, f: krige(rows), memo: new Map(), wmemo: new Map(), cells: new Map(), sizes: new Map(), slow: n >= 0};
    // the air against its usual at the weather's points, by day from 9 days back
    const W = S.wx;
    L.wx = !W ? null : W.p.map((p, i) => ({y: X.D.wx[i][0], x: X.D.wx[i][1], an: W.t.map((d, j) => p.a[j] == null ? null : p.a[j] - K().at(X.D.wx[i][2], place(d))), ...p}));
    L.d0 = W ? W.t.indexOf(S.day) : -1;
    more.push(...late);
    L.all = more.length || [...own.values()].some(o => o.aged) ? {...L, rows: rows.concat(more), f: krige(rows.concat(more)), memo: new Map(), cells: new Map(), sizes: new Map(), late: 1, all: null} : null;
    return L;
  }
  // the weather at a cell: the points by distance (20 miles)
  function weather(c) {
    if (!L.wx || L.d0 < 0) return null;
    if (L.wmemo.has(c)) return L.wmemo.get(c);
    const [y, x] = where(c), W = L.wx, w = W.map(p => Math.exp(-miles(y, x, p.y, p.x) / 20)), n = L.S.wx.t.length, o = {};
    for (const k of ["an", "ax", "r", "sn", "sun", "cl", "pr", "pp"]) {
      const q = o[k] = new Array(n);
      for (let j = 0; j < n; j++) {
        let a = 0, b = 0;
        for (let i = 0; i < W.length; i++) { const v = W[i][k] && W[i][k][j]; if (v != null) { a += w[i] * v; b += w[i]; } }
        q[j] = b ? a / b : null;
      }
    }
    // what the last days' air does to the water (par.air: today, yesterday, 2-4 and 5-9 days back)
    const A = X.P.air, m = (j, a, b) => { let s = 0, k = 0; for (let i = j - b; i <= j - a; i++) if (o.an[i] != null) { s += o.an[i]; k++; } return k ? s / k : 0; };
    o.air = j => A[0] * m(j, 0, 0) + A[1] * m(j, 1, 1) + A[2] * m(j, 2, 4) + A[3] * m(j, 5, 9);
    L.wmemo.set(c, o);
    return o;
  }
  // the nearby gauges and thermometers at a cell and drainage class. The weights are a part by distance x a part by size,
  // so each is worked out once: thousands of cells and classes are asked for when the map is coloured
  function near(c, a) {
    const k = c * 100 + a, R = L.rows, m0 = X.P.gp[3];
    if (L.memo.has(k)) return L.memo.get(k);
    let C = L.cells.get(c), Z = L.sizes.get(a);
    if (!C) {
      const [y, x] = where(c), ds = R.map(g => miles(y, x, g.y, g.x)), three = ds.slice().sort((p, q) => p - q);
      C = {e: ds.map(d => Math.exp(-d / X.P.gp[0])), live: !!L.f && three[2] <= X.P.reach, n: ds.filter(d => d <= 30).length || 3, mi: three[0], far: three[2], dt: null,
           on: k => R.filter((g, i) => ds[i] <= Math.max(30, three[2]) && g.k === k).length,
           ice: L.iced.map(([g]) => Math.exp(-0.5 * (miles(y, x, g.y, g.x) / 37) ** 2))};
      let s = 0, t = 0, m = Infinity;
      L.wrows.forEach(q => { const d = miles(y, x, q.w.y, q.w.x), w = Math.exp(-d / 40); s += w * q.d; t += w; m = Math.min(m, d); });
      if (t && m <= X.P.reach) Object.assign(C, {dt: s / t, tmi: m});
      L.cells.set(c, C);
    }
    if (!Z) {
      const la = a * 0.08 - 2;
      L.sizes.set(a, Z = {e: R.map(g => Math.exp(-Math.abs(la - g.a) / X.P.gp[1])), ice: L.iced.map(([g]) => Math.exp(-0.5 * ((la - g.a) / 0.5) ** 2))});
    }
    const o = {z: 0, r: 0, rise: 0, live: C.live, dt: C.dt, ice: null};
    if (C.live) {
      let z = 0, r = 0, u = 0, p = 0, q = 0;
      for (let i = 0; i < R.length; i++) { const w = C.e[i] * Z.e[i] + m0, v = L.f[i]; z += w * v[0]; r += w * v[1]; u += w * v[2]; if (X.S) { p += w * v[3]; q += w * v[4]; } }
      Object.assign(o, {z: clip(z, -3, 3), r, rise: u, month: p, year: q, n: C.n, mi: C.mi, far: C.far, on: C.on});
    }
    if (C.dt !== null) { o.tn = L.wrows.length; o.tmi = C.tmi; }
    let s = 0, t = 0;
    for (let i = 0; i < L.iced.length; i++) { const w = C.ice[i] * Z.ice[i]; s += w * L.iced[i][1]; t += w; }
    if (t > 1e-6) o.ice = s / t;
    L.memo.set(k, o);
    return o;
  }
  // the days ahead: the flow's standing a day on (par.step: the map's own numbers or the common ones), from the rain that is forecast
  function ahead(r, w, k, warm) {
    const b = X.P.step;
    for (let i = 1; i <= k; i++) {
      const p1 = Math.min(w.r[L.d0 + i] || 0, 3), p0 = Math.min(w.r[L.d0 + i - 1] || 0, 3);
      r = b[0] * r + b[1] * Math.max(r, 0) + b[2] * p1 + b[3] * Math.max(p1 - 0.5, 0) + b[4] * p1 * r + b[5] * p1 * warm + b[6] * p0 + b[7] * p0 * r + b[8];
    }
    return r;
  }

  // (below a dam: the gauge on the river a stretch goes by; where that one, or the stretch's own, says nothing, the second)
  const gaugeOf = i => { const q = X.rv.get(i), b = X.rv2.get(i); return b && !fresh_(X.own.get(i) || q && q[0]) && fresh_(b[0]) ? b : q || null; };
  // (there a reading counts for par.olddam hours, not for par.old: a dam can turn a river within the hour. A past day has none)
  const tooOld = o => !asof && o.t > 0 && Date.now() - o.t > X.P.olddam * 3600e3;
  const fresh_ = s => { const o = L.own.get(s); return o && !tooOld(o) ? o : null; };
  // (an ordinary creek's own gauge: a reading that is over its hours gives way to the gauges near, where there are any)
  const ownNow = (s, N) => { const o = L.own.get(s); return o && !(o.aged && N.live && !L.late) ? o : null; };
  // ---- one reach on a day (k days on from today): the calendar's sum with today's flow, water, sun and clearness ----
  // (as: the sum if its springs were of another kind than we think, for what-if below; alone: without the river's gauge)
  function rate(i, k, as, alone) {
    k = k || 0;
    const T = cal(), C = K(), t0 = X.wt[i];
    if (!t0 || !L) return null;
    const day = plus(L.S.day, k), x = place(day), h = halfOf(day), f = X.f[i] % 8, brook = !!(f & 1), tw = !!(f & 2), held = !!(f & 4);
    const c = X.cell[i], N = near(c, X.la[i]), w = weather(c), j = L.d0 + k, el = X.el[i] * 40, site = X.own.get(i), mine = site && (held ? fresh_(site) : ownNow(site, N));
    const at = (cv, y) => C.at(cv, y);
    // flow
    // (below a dam: the live gauge on the same river stands for the stretch, as todaylive.river_gauges lets it; else not known)
    const rv = !mine && held && !alone ? gaugeOf(i) : null, rg = rv && !rv[2] ? fresh_(rv[0]) : null, by = mine || rg;
    const src = mine ? "here" : rg ? "river" : !held && N.live ? "near" : "usual";
    let z = by ? by.z : src === "near" ? N.z : 0, r = by ? by.r : src === "near" ? N.r : 0, rise = by ? by.rise : src === "near" ? N.rise : 0;
    // the season's part: the gauge's own month against its own whole year. Below a dam that says how the dam is run and not how a creek
    // stands (the Snake at exactly its usual flow of June had no score on 59 miles, 2026-12-30): there the calendar's own part, on a
    // tailwater none. The words on wading go on by the gauge's own (hw): as much water is as deep in June as in any other month
    const bg = by ? X.g[X.gi.get(mine ? site : rv[0])] : null, own_ = bg ? usualQ(bg, x)[X.D.pc.indexOf(50)] - bg.yr : null;
    let lyr = bg && !bg.reg ? own_ : bg && tw ? 0 : lrAt(T, c, X.la[i], x);
    // a spring creek without a gauge: the neighbours' news in part, the last weeks' least (par.spring; not where its own
    // flow was measured as an ordinary creek's: springs there hold the water's temperature only)
    const kind = X.S ? as || kindOf(i) : null, damp = kind === "spring" && X.S[i] !== 13 && !mine && !held ? X.P.spring : null, all = r;
    if (damp) {
      const [a, b, d] = damp.flow;
      if (src === "near") { r = L.slow ? a * (N.r - N.month) + b * (N.month - N.year) + d * N.year : damp.one * N.r; rise *= a; }
      lyr *= damp.season;
    }
    if (k && w && src !== "usual" && src !== "river") {
      const s = damp ? damp.flow[0] : 1, to = ahead(all, w, k, h >= 10 && h <= 19 ? 1 : 0);
      r += s * (to - all); z = clip(z + s * (to - all) * 2.7, -3, 3); rise = s * (to - (k > 1 ? ahead(all, w, k - 1, 0) : all));
    }
    // (low for the date counts half the season's surplus over the typical day: a creek at half its March usual isn't low)
    const pc = pct(z), P = X.P, low = C.lin(P.low, 10 ** (r + Math.max(lyr, 0) / 2 * (r < 0 ? 1 : 0))), hi = Math.min(C.lin(P.high, 10 ** r), C.lin(P.big, 10 ** (r + lyr)));
    const sQ = low * hi, hw = own_ === null ? hi : Math.min(hi, C.lin(P.big, 10 ** (r + own_)));
    // water: the usual for the date, then today's difference
    const ws = T.water, wt = t0 === 8000 ? ws.S : (t0 - 1) / 100, d = at(ws.d, x), kk = at(ws.k, x);
    // (and what each half-month's own air moves this reach's water by, off its height and place, as the calendar has it)
    const xa = Math.floor(x), airAt = q => airOf(ws, i, ((q % 24) + 24) % 24), air = airAt(xa) * (1 - x + xa) + airAt(xa + 1) * (x - xa);
    let Tw = Math.max(0.5, ws.S + d + kk * (wt - ws.S) + air), dT = 0, tsrc = "usual";
    const own = site && X.w.find(q => q.s === site), ot = own ? L.S.temp[site] : null;
    // where a thermometer has stood on the creek (or, on a spring creek, by its kind): its own usual year, and its own share
    // of the news (par.heat)
    const u = X.u && ot == null && !held ? X.u[i] : null, from = u ? ["own", "mile", "kind"][u[1] - 1] : "today", kT = u ? (X.P.heat.k[kind][from] || X.P.heat.k[kind].own) / P.near[0] : 1;
    if (u) Tw = Math.max(0.5, (at(X.cv(u[0]), x) - 32) * 5 / 9);
    const airTo = (a, b) => w ? w.air(b) - w.air(a) : 0;
    if (ot != null) { Tw = (ot - 32) * 5 / 9; tsrc = "here"; dT = L.d0 >= 0 ? airTo(L.d0 - 1, j) : 0; }
    else if (!held && N.dt != null) {
      // yesterday's difference at the thermometers near, today by the air's change; further on it fades to what the air says
      const y = P.near[0] * N.dt; tsrc = "near";
      dT = k ? (w ? w.air(j) + Math.pow(0.9, k) * (y - w.air(L.d0 - 1)) : y * Math.pow(0.9, k))
             : y + (w && L.d0 > 1 ? P.near[1] * ((w.an[j] || 0) - (w.an[j - 1] || 0)) + P.near[2] * ((w.an[j - 1] || 0) - (w.an[j - 2] || 0)) : 0);
    } else if (!held && w) { dT = w.air(j); tsrc = "air"; }
    if (u) dT *= kT;
    const usT = tw ? clip(Tw, T.tail[0], T.tail[1]) : ot != null ? (at(own.u, x) - 32) * 5 / 9 : Tw;
    Tw = tw && ot == null ? usT : Math.max(0.3, Tw + dT * 5 / 9);
    const sT = C.lin(T.thermal[brook ? "brook" : "trout"], Tw);
    // light: the sun that is really out (its share of the day's length), warm water the worse for it, cold the better
    const de = P.decl, e5 = [0, 1, 2, 3, 4].map(q => [de[q], X.e[5 * i + q] / 89]), e0 = C.lin(e5, C.decl(day)), sf = w && w.sun[j] != null ? clip(w.sun[j], 0, 1) : 1;
    const e = e0 * sf, warm = 1 - 0.30 * e, cold = 0.85 + 0.15 * e, m = clip((Tw - T.light[1]) / (T.light[0] - T.light[1]), 0, 1), sL = cold + (warm - cold) * m;
    // clearness: the season's, muddied by high or rising water (par.mud: measured)
    const n0 = T.clarity.ntu[h], ntu = n0 === null ? null : n0 * 10 ** (P.mud[r < 0 ? 0 : 1] * r + (r > 0 ? P.mud[2] * Math.max(rise, 0) : 0));
    const sC = ntu === null ? 1 : C.lin(T.clar, ntu);
    const ice = Tw > 4 ? 0 : k === 0 && N.ice !== null ? N.ice : iceAt(T, c, X.la[i], h), sI = 1 - T.ice_k * ice;
    const sat = T.oxygen.sat[h], ox = sat === null ? null : C.doSat(Tw, el) * sat, sO = ox === null ? 1 : C.lin(T.oxy, ox);
    // a creek that may run dry in late summer (its own evidence): less so when the water is up
    const W = X.W[i] === 89 ? null : X.W[i] / 88, yr = W === null || W >= T.year_round;
    const dry0 = !yr && h >= T.dry[0] && h < T.dry[1] ? Math.min(1, W / T.year_round) : 1, dry = dry0 + (1 - dry0) * clip((pc - 50) / 40, 0, 1);
    const sB = C.food(T, t0 === 8000 ? null : wt, tw, h, airAt(h));
    const v = 100 * sT * sQ * sL * sI * sC * sO * sB * dry;
    // nothing is known of today (the overview, 2026-12-30: a river below a dam was blue as at its usual flow while its gauge was silent):
    // 1 below a dam without a reading: the dam sets the water, its usual says nothing of today; 2 the last reading, which no newer one
    // followed, showed the river high. No number, no colour, no place in the list (alone: what it would be at its usual flow)
    const unk = alone ? 0 : held && src === "usual" ? 1 : by && L.S.kept && !by.corps && (hw < 0.92 || rise > 0.15 && pc > 60) ? 2 : 0;
    // how sure: the flow's ratio 8 days in 10, the water's warmest (deg F below and above; par.sure, par.heat.sure)
    const Fq = Tw * 9 / 5 + 32, wk = N.z <= -0.674 ? 0 : N.z >= 0.674 ? 2 : 1, hs = kind && !held && ot == null ? X.P.heat.sure[kind + "_" + from] : null;
    // the flow in cfs, shown and never scored: the usual x the ratio, and 8 days in 10 the real one lies in cfr (by limestone, size,
    // season and the neighbours' water; each river hidden)
    const sq = (X.D.sq || {})[i] || 10 ** (X.la[i] * 0.08 - 2) * 0.386102, ucfs = usualCfs(i, x), least = ucfs != null && !site && X.qf && X.qf[i] || 0, fq = X.ql && X.ql[i] ? X.fl.range[X.qk[i]][X.fl.sq_mi.filter(v => sq >= v).length][h >= 12 && h < 20 ? 1 : 0] : null;
    // (no figure without a tested range: a creek whose own gauge is iced over, on a map without the flow files, has only its gauge's usual)
    const cfs = ucfs != null && fq && src === "near" ? Math.max(least, ucfs * 10 ** r) : null;
    // (the springs measured above it give at least this much on every day they were visited: least)
    // (what the words on wading go by, never shown: the wider of two tops, the range's own and that of the table before it (fl.wade). A narrower
    // range may be the truer one, but on creeks under 15 sq mi it found fewer of the days that were dangerous to wade: 85 of 100, not 88)
    const wd = X.fl && X.fl.wade, top = cfs != null ? Math.max(fq[wk][1], wd && X.qc ? wd.top[X.qc[i]][wd.sq_mi.filter(v => sq >= v).length][h >= 12 && h < 20 ? 1 : 0][wk] : 0) : 0, cfw = cfs != null ? Math.max(least, top * cfs) : null;
    const cfr = cfs != null ? fq[wk].map(q => Math.max(least, q * cfs)) : null, ucfr = ucfs != null && !site && fq ? fq[1].map(q => Math.max(least, q * ucfs)) : null;
    const sure = {flow: kind && src === "near" ? X.P.sure[damp || kind !== "spring" ? kind : "ordinary"][wk].map(q => q * 10 ** r) : null, t: hs ? hs[Fq < 58 ? 0 : 1] : null};
    return {i, k, unk, kind, damp, from, u, sure, rating: v, day, h, z, pc, r, ratio: 10 ** r, big: 10 ** (r + lyr), rise, src, site, mine, N, w, j, held, tw, brook, T: Tw, usT, tsrc, sT, sQ, low, hi, hw, sL, sun: sf, cfs, ucfs, cfr, cfw, ucfr,
            ntu, sC, ice, sI, ox, sO, sB, dry, yr, sq};
  }
  // the season's flow over the year's typical day, and the ice, as the calendar blends its gauges
  const bl = new Map(), blC = new Map(), blA = new Map();
  let blG = null;
  function blend(T, c, a) {
    const key = c * 100 + a;
    if (bl.has(key)) return bl.get(key);
    const G = blG || (blG = T.gauges.map(g => ({la: g[0], y: g[1], x: g[2], l: Float64Array.from(g[3], l10), i: g[5] == null ? null : Float64Array.from(g[5])})));
    let C = blC.get(c), A = blA.get(a);
    if (!C) { const [y, x] = where(c), k = Math.cos(rad(y)); blC.set(c, C = G.map(g => Math.exp(-0.5 * (111.2 * Math.hypot(y - g.y, (x - g.x) * k) / T.sig[1]) ** 2))); }
    if (!A) { const la = a * 0.08 - 2; blA.set(a, A = G.map(g => Math.exp(-0.5 * ((la - g.la) / T.sig[0]) ** 2))); }
    const lr = new Float64Array(24), ic = new Float64Array(24);
    let s = 0, t = 0;
    for (let i = 0; i < G.length; i++) {
      const w = C[i] * A[i], g = G[i];
      s += w;
      for (let h = 0; h < 24; h++) lr[h] += w * g.l[h];
      if (g.i) { t += w; for (let h = 0; h < 24; h++) ic[h] += w * g.i[h]; }
    }
    const o = {lr: lr.map(v => s ? v / s : 0), ice: ic.map(v => t ? v / t : 0)};
    bl.set(key, o);
    return o;
  }
  // map_calendar.js airPart() on the packed numbers: the reach's height and its cell's middle
  const airOf = (ws, i, h) => { const [y, x] = where(X.cell[i]); return K().airPart(ws, X.el[i] * 40, x, y, h); };
  const lrAt = (T, c, a, x) => K().at(blend(T, c, a).lr, x), iceAt = (T, c, a, h) => blend(T, c, a).ice[h];

  // ---- the live readings ----
  // today_data.js, once: the look at the gauges and the tap on "How is it today?" may both want it
  let coming = null;
  const numbers = () => window.TODAY ? Promise.resolve() : coming || (coming = StreamsLoad.script("today_data.js").finally(() => { coming = null; }));
  // (map_gauges.js keeps away from a service that turned us away, for this file's requests too)
  const json = (url, wait) => gaugeLive.getJSON(url, null, wait || 20000, "default");
  const noLive = () => gaugeLive.noLive().trim();
  // no reading is no good news: the card says so where the warning of high water would stand (the overview, 2026-12-30)
  // (gauges answer, but none near enough to say anything here: then no warning isn't a good sign, and the card says so)
  const far = R => !asof && R.src === "usual" && !R.unk && L.rows.length > 0;
  const unseen = () => `<div class="td-quiet td-none">${noLive()} We can't say whether the water is high: look before you wade.</div>`;
  const chunks = (xs, n) => { const o = []; for (let i = 0; i < xs.length; i += n) o.push(xs.slice(i, i + n)); return o; };
  // the daily values of the days a..b: flow's means, water's highs -> {site: {day: v}}
  async function daily(sites, code, stat, a, b) {
    const out = {};
    await Promise.all(chunks(sites, 40).map(async ids => {
      const js = await json(API + "?" + new URLSearchParams({f: "json", skipGeometry: "true", limit: "1000", parameter_code: code, statistic_id: stat,
        monitoring_location_id: ids.map(s => "USGS-" + s).join(","), datetime: `${a}/${b}`, properties: "monitoring_location_id,time,value"}));
      (js.features || []).forEach(({properties: p}) => { if (p.value != null) (out[p.monitoring_location_id.slice(5)] ||= {})[p.time.slice(0, 10)] = Number(p.value); });
    }));
    return out;
  }
  // the US Army Corps of Engineers in USGS's place (the overview, 2026-12-30): it publishes many of the same gauges' flow (Gathright Dam's among
  // them) and answers any web site. Only when USGS sends nothing; only gauges that read as USGS does (todaylive.corps_gauges); one request for
  // all of them, to the office with most of a map's gauges (it must be named: without it nothing came in 40 seconds, Dec 31); and whatever comes
  // of it, an answer, "busy" or an error, no other for par.again minutes (a day where it turns us away), whatever is tapped, reloaded or opened
  // beside it. -> {gauge: [cfs, ms]}
  // (the glance and the box of today's numbers may both want it at once: they wait for the same answer)
  let corpsBusy = null;
  const corps = () => corpsBusy || (corpsBusy = corpsAsk().finally(() => { corpsBusy = null; }));
  const CORPS = "https://cwms-data.usace.army.mil/cwms-data/timeseries/recent", CKEY = () => "streams.corps.v1." + (LBLX().area || ""), CWAIT = "streams.corpswait.v1";
  // (under ice a gauge reads far too high. USGS says so with its number, the Corps doesn't: no gauge of theirs where creeks of its size near it
  // stand iced over in a fifth of the years at this time)
  const mayIce = g => { const [y0, x0, st, nx] = X.D.cell; return iceAt(cal(), Math.floor((g.y - y0) / st) * nx + Math.floor((g.x - x0) / st), Math.round((g.a + 2) / 0.08), halfOf(day0())) >= 0.2; };
  let corpsHeld = null, corpsWait = 0;
  async function corpsAsk() {
    const W = X.D.cw || {}, C = W.s || {}, ids = Object.keys(C).filter(s => !mayIce(X.g[X.gi.get(s)])), now = Date.now();
    if (asof || !ids.length) return {};
    try { corpsHeld = JSON.parse(localStorage.getItem(CKEY()) || "null") || corpsHeld; } catch (e) { /* private */ }
    if (corpsHeld && now >= corpsHeld.t && now < corpsHeld.next) return corpsHeld.flow;
    // (a refusal or an error holds for every map; a clock set back since must not lock the page out)
    try { corpsWait = +localStorage.getItem(CWAIT) || corpsWait; } catch (e) { /* private */ }
    if (now < corpsWait && corpsWait - now <= 864e5) return {};
    const hold = min => { corpsWait = min && now + min * 60e3; try { localStorage.setItem(CWAIT, String(corpsWait)); } catch (e) { /* full, or private */ } return {}; };
    const keep = (flow, min) => { corpsHeld = {t: now, next: now + min * 60e3, flow}; try { localStorage.setItem(CKEY(), JSON.stringify(corpsHeld)); } catch (e) { /* full, or private */ } return flow; };
    hold(X.P.again);                      // (said before it is asked: another tab or map doesn't ask too)
    try {
      const js = await json(CORPS + "?" + new URLSearchParams({office: W.o, "ts-ids": ids.map(s => C[s]).join(","), "unit-system": "EN"})), of = new Map(ids.map(s => [C[s], s])), flow = {};
      // (its quality code: bit 2 missing, bit 4 rejected)
      js.forEach(({id, dqu: q}) => { const s = of.get(id), t = q && q["date-time"]; if (s && q["unit-id"] === "cfs" && q.value != null && q.value >= 0 && !((q["quality-code"] || 0) & 20) && t <= now + 36e5 && now - t <= X.P.old * 3600e3) flow[s] = [q.value, t]; });
      hold(0);
      return keep(flow, X.P.again);
    } catch (e) { console.warn("Today: the Corps' gauges: " + e.message); return hold(e.status === 401 || e.status === 403 ? 24 * 60 : X.P.again); }
  }
  async function wxAsk(day) {
    const p = X.D.wx, q = {latitude: p.map(a => a[0]).join(","), longitude: p.map(a => a[1]).join(","), temperature_unit: "fahrenheit", precipitation_unit: "inch",
      timezone: "America/New_York", daily: `temperature_2m_mean,temperature_2m_max,rain_sum,${asof ? "" : "showers_sum,"}snowfall_sum,sunshine_duration,daylight_duration,cloud_cover_mean,pressure_msl_mean`};
    q.timezone = {"-5": "America/New_York", "-6": "America/Chicago", "-7": "America/Denver", "-8": "America/Los_Angeles", "-9": "America/Anchorage"}[(cal() || {}).tz] || "auto";
    if (asof) Object.assign(q, {start_date: plus(day, -10), end_date: plus(day, 6)}); else { q.past_days = "10"; q.forecast_days = "7"; q.daily += ",precipitation_probability_max"; }
    let js = await json((asof ? ARCHIVE : FORECAST) + "?" + new URLSearchParams(q));
    if (!Array.isArray(js)) js = [js];
    const D = js.map(x => x.daily);
    // (r: rain alone, in inches, which is what lifts a creek; sn: snow, as it lies)
    return {t: D[0].time, p: D.map(d => ({a: d.temperature_2m_mean, ax: d.temperature_2m_max, r: d.rain_sum.map((v, i) => v == null ? null : v + (d.showers_sum && d.showers_sum[i] || 0)), sn: d.snowfall_sum, cl: d.cloud_cover_mean, pr: d.pressure_msl_mean, pp: d.precipitation_probability_max || null,
      sun: d.sunshine_duration.map((v, i) => v == null || !d.daylight_duration[i] ? null : v / d.daylight_duration[i])}))};
  }
  async function ask() {
    const day = day0(), y = plus(day, -1), gs = X.g.map(g => g.s), ws = X.w.map(w => w.s), S = {day, t: Date.now(), flow: {}, temp: {}, now: {}, wx: null, err: []};
    const ok = (p, what) => p.catch(e => { S.err.push(what); console.warn("Today: " + what + ": " + e.message); return null; });
    const [lat, dq, dt, wx] = await Promise.all([asof ? {} : ok(gaugeLive.latest([...new Set([...gs, ...ws])]), "USGS readings"),
      ok(daily(gs, "00060", "00003", asof ? y : plus(day, -2), asof ? day : y), "USGS daily flows"), ok(daily(ws, "00010", "00001", plus(day, -2), y), "USGS water temperatures"), ok(wxAsk(day), "the weather")]);
    const cw = asof || lat ? {} : await corps();
    if (Object.keys(cw).length) S.corps = 1;
    gs.forEach(s => {
      const d = (dq || {})[s] || {}, was = d[y] ?? d[plus(day, -2)] ?? null;
      if (asof) { if (d[day] != null) S.flow[s] = [d[day], Date.parse(day + "T17:00:00Z"), 0, d[y] ?? null]; return; }
      if (cw[s]) { S.flow[s] = [cw[s][0], cw[s][1], 0, was, 1]; return; }
      const q = ((lat || {})[s] || {}).q;
      if (!q || Date.now() - q[1] > X.P.old * 3600e3) return;
      const ice = (q[2] || []).some(k => /ice/i.test(k));
      if (q[0] != null || ice) S.flow[s] = [q[0], q[1], ice ? 1 : 0, was];
    });
    ws.forEach(s => { const d = (dt || {})[s] || {}, v = d[y] ?? d[plus(day, -2)]; if (v != null) S.temp[s] = v * 9 / 5 + 32;
      const w = ((lat || {})[s] || {}).w; if (w && w[0] != null && Date.now() - w[1] < X.P.old * 3600e3) S.now[s] = [w[0], w[1]]; });
    S.wx = wx;
    return S;
  }

  // ---- on and off ----
  const KEY = () => "streams.today.v1." + (LBLX().area || "");
  let busy = null, map = null, done = () => {}, applied = 0, tried = 0;      // tried: when the live numbers were last asked for
  const NONE = () => ({day: day0(), t: Date.now(), flow: {}, temp: {}, now: {}, wx: null, err: ["everything"]});
  const flows = S => !!S && Object.keys(S.flow).length > 0;
  function load(force) {
    if (busy) return busy;
    // (a try that brought no gauges, or only kept ones, may be made again after two minutes; by itself never sooner than par.again)
    if (L && !force && L.S.day === day0() && Date.now() - tried < (flows(L.S) && !L.S.kept && !L.S.corps ? X.P.again : 2) * 60e3) return Promise.resolve(L);
    // (nor does a tap on "Update" ask again within 5 minutes of a whole answer, or of the weather's where USGS is left alone: gauges report every 15 to 60)
    if (L && force && !L.S.kept && (!L.S.err.length || L.S.wx && gaugeLive.rest()) && L.S.day === day0() && Date.now() - tried < 5 * 60e3) return Promise.resolve(L);
    return busy = (async () => {
      await numbers();
      unpack();
      tried = Date.now();
      let S = null;
      try { S = navigator.onLine === false ? null : await ask(); } catch (e) { console.warn("Today: " + e.message); }
      // no answer, or none from the gauges: the last whole one this phone had, for the same day only
      if (!asof) try {
        const o = flows(S) && !S.corps ? null : JSON.parse(localStorage.getItem(KEY()) || "null");
        // (a reading over par.old hours is no reading, kept or not)
        if (o && o.day === day0()) { for (const s in o.flow) if (Date.now() - o.flow[s][1] > X.P.old * 3600e3) delete o.flow[s];
          // (the Corps' gauges read now, the others stay as USGS last sent them)
          if (S && S.corps) for (const s in S.flow) if (!o.flow[s] || o.flow[s][1] < S.flow[s][1]) o.flow[s] = [...S.flow[s].slice(0, 3), S.flow[s][3] ?? (o.flow[s] || [])[3] ?? null, 1];
          S = Object.assign(o, {kept: 1}, S && S.corps ? {corps: 1, wx: S.wx || o.wx} : {}); } else if (flows(S) && !S.corps) localStorage.setItem(KEY(), JSON.stringify(S));
      } catch (e) { /* full, or private */ }
      digest(S || NONE());
      return L;
    })().finally(() => { busy = null; });
  }
  // every reach's rating onto the map: a feature state the colours read (map3d.html), and each drainage's mean against
  // the calendar's for the small zoomed-out lines, which carry no number of their own. In slices of a few hundredths of a
  // second, so the map can be moved meanwhile; newer numbers stop it (their own call paints)
  async function paint() {
    const sum = new Map(), h = L.h, mine = L, none = new Set(), high = new Set();
    let t = performance.now();
    for (let i = 0; i < X.n; i++) {
      if (i % 200 === 0 && performance.now() - t > 25) { await new Promise(f => setTimeout(f)); if (L !== mine || !on) return; t = performance.now(); }
      const R = rate(i);
      if (!R) continue;
      if (R.unk) { none.add(i); map.setFeatureState({source: "streams", id: i}, {td: -1, tr: -1, hi: 0}); continue; }
      const hi = tooHigh(R), u = usualRate(i, h), v = Math.round(fishes(R) * 10) / 10;
      if (hi) high.add(i);
      map.setFeatureState({source: "streams", id: i}, {td: v / 100, tr: u > 0 ? v / u : 1, hi: hi ? 1 : 0});
      if (i < X.D.n0) { const s = sum.get(X.dr[i]) || [0, 0]; s[0] += R.rating; s[1] += u; sum.set(X.dr[i], s); }
    }
    L.byDrain = [...sum].map(([d, [a, b]]) => [X.D.d[d], b > 0 ? Math.round(1000 * a / b) / 1000 : 1]);
    L.none = none; L.high = high;
    applied = L.S.t;
    document.dispatchEvent(new Event("today-scores"));          // the creek list ranks again (map_list.js)
  }
  // before today's numbers are in, the water below dams has no colour: which stretches those are is known without them
  function dams() { for (let i = 0; i < X.n; i++) if (X.f[i] % 8 & 4 && X.wt[i]) map.setFeatureState({source: "streams", id: i}, {td: -1, tr: -1, hi: 0}); }
  // the calendar's rating of this half-month on the packed numbers (troutcal.half)
  function usualRate(i, h) {
    const T = cal(), C = K(), t0 = X.wt[i], f = X.f[i] % 8, tw = !!(f & 2), ws = T.water, wt = t0 === 8000 ? ws.S : (t0 - 1) / 100, b = blend(T, X.cell[i], X.la[i]);
    const air = airOf(ws, i, h);
    let Tw = Math.max(0.5, ws.S + ws.d[h] + ws.k[h] * (wt - ws.S) + air); if (tw) Tw = clip(Tw, T.tail[0], T.tail[1]);
    const W = X.W[i] === 89 ? null : X.W[i] / 88, yr = W !== null && W >= T.year_round, lr = b.lr[h], sQ = tw || (lr < 0 && yr) ? 1 : C.lin(T.flow, lr);
    const dry = W !== null && h >= T.dry[0] && h < T.dry[1] ? Math.min(1, W / T.year_round) : 1, e = C.lin([0, 1, 2, 3, 4].map(q => [X.P.decl[q], X.e[5 * i + q] / 89]), C.decl(L.S.day));
    const m = clip((Tw - T.light[1]) / (T.light[0] - T.light[1]), 0, 1), cold = 0.85 + 0.15 * e, ntu = T.clarity.ntu[h], sat = T.oxygen.sat[h];
    return 100 * C.lin(T.thermal[f & 1 ? "brook" : "trout"], Tw) * sQ * dry * (cold + (1 - 0.3 * e - cold) * m) * (1 - T.ice_k * b.ice[h]) * (ntu === null ? 1 : C.lin(T.clar, ntu)) *
      (sat === null ? 1 : C.lin(T.oxy, C.doSat(Tw, X.el[i] * 40) * sat)) * C.food(T, t0 === 8000 ? null : wt, tw, h, air);
  }
  let on = false, state = "";                 // state: "" (off or ready), "busy", "failed"
  async function set(v, day) {
    if (day !== undefined && day !== asof) { asof = day; L = null; applied = 0; }
    const was = on;
    on = !!v;
    if (was && !on) document.dispatchEvent(new Event("today-scores"));
    if (!on) return say();
    state = "busy"; tell();
    try { if (!L) { await numbers(); unpack(); if (on) { dams(); done(); } } await load(); if (on && applied !== L.S.t) await paint(); state = ""; }
    catch (e) { console.warn("Today: " + e.message); state = "failed"; }
    if (on) { tell(); refill(); }
  }
  const again = async () => { state = "busy"; tell(); try { await load(true); await paint(); state = ""; } catch (e) { state = "failed"; } tell(); refill(); };
  setInterval(() => { if (on && !asof && L && document.visibilityState === "visible" && Date.now() - tried > X.P.again * 60e3) again(); }, 60e3);

  // ---- where nothing is known of today (the overview, 2026-12-30): the same words on the map, in its key, over the list and on the card ----
  const DAM = "No live reading: the dam sets this water, we don't know how much there is today.";
  // ... and on the card of a creek without a gauge why there is no number: the dam holds the water back, and nobody reads what it lets down (the
  // overview, 2026-12-31: a good creek mustn't look like missing data). Where a gauge stands on it, or on its river, and is silent, DAM says it
  const daysHeld = d => d < 45 ? `about ${d} days` : d < 330 ? `about ${Math.round(d / 30.4)} months` : d < 550 ? "about a year" : `about ${Math.round(d / 365)} years`;
  const whyDam = (R, p) => { if (silent(R) || riverOf(R)) return DAM;
    const h = X.hd.get(R.i), w = water(p), s = h && h[1], end = ` lets down ${asof ? "that day" : "today"}.`;
    return h ? `The dam${s ? "s" : ""} above hold${s ? "" : "s"} ${daysHeld(h[0])} of this ${w}'s water, and no gauge on ${ungauged(p)} says how much ${s ? "they let" + end.slice(5) : "it" + end}`
      : `A dam above holds back this ${w}'s water, and no gauge on ${ungauged(p)} says how much it${end}`; };
  const usualFor = one => `${one ? "This is its usual score" : "These are the usual scores"} for ${part(day0())}, not ${asof ? "that day's" : "today's"}.`;
  // no reading at all, or too few to say anything of a creek without a gauge
  const bare = () => !flows(L.S) ? (asof ? "No readings for that day." : "No live readings right now.") : !L.f ? `Too few ${asof ? "" : "live "}readings${asof ? "" : " right now"}.` : "";
  // while the colours aren't today's, or not a newer hour's, the map says so itself, always in sight and not only in the key: "" when they are
  function note() {
    if (!on) return "";
    if (state === "busy" && (!L || applied !== L.S.t)) return `Getting ${asof ? "that day's" : "today's"} water and weather. ${usualFor()}`;
    if (!L) return `${asof ? "That day's" : "Today's"} numbers couldn't be loaded, so no creek has a score for ${asof ? "it" : "today"}.`;
    if (bare()) return `${bare()} ${flows(L.S) ? "Except on creeks with a gauge, " + usualFor().replace("These", "these") : usualFor()}`;
    return L.S.kept ? `No new readings since ${clock(L.S.t)}: the scores are from then.` : "";
  }
  // (among the notes under the search bar, map_shell.js; they are built after the first call)
  function say() {
    const home = document.getElementById("shell-notes"), t = note();
    let el = document.getElementById("td-note");
    if (!home) { if (t && !say.n) { say.n = setTimeout(() => { say.n = 0; say(); }, 300); } return; }
    if (!el) { if (!t) return; el = document.createElement("div"); el.id = "td-note"; el.setAttribute("role", "status"); }
    if (el.parentNode !== home) home.prepend(el);
    if (el.textContent !== t) el.textContent = t;
  }
  const tell = () => { done(); say(); };
  // the gauge a stretch goes by, where it says nothing today
  const silent = R => { const s = X.own.get(R.i) || (X.rv && X.rv.get(R.i) || [])[0]; if (!s || !X.gi.has(s) || (R.held ? fresh_(s) : R.mine)) return "";
    const o = L.own.get(s); if (o) return `has sent no reading since ${when(o.t)}`;
    return L.iced.some(([g, v]) => g.s === s && v) ? "is frozen" : asof ? "has no reading for that day" : "sends no reading right now"; };

  // ---- words ----
  const degf = c => Math.round(c * 9 / 5 + 32) + " °F", CLS = [[75, "best", "q4"], [55, "good", "q3"], [35, "fair", "q2"], [15, "poor", "q1"], [-1, "bad", "q0"]];
  // high water never reads "good" or "best": the word stops at "fair", the number stays
  // (a gauge below a store of a size nobody states has no part in an ordinary creek's score, but its say in the warning: L.all. So has a
  // reading that is over its hours, on its own creek and for those around it)
  const withDam = R => R.more !== undefined ? R.more : (R.more = L.all && R.src === "near" ? withL(L.all, () => rate(R.i, R.k)) : null);
  const maybeHigh = R => wade(R) || (M => !!M && wade(M))(withDam(R));
  // below a dam without a reading, while the creeks near run high (by a creek of its size there): no number, but a red line
  const nearHigh = R => { if (!R.held || !R.unk || R.k) return false; const T = cal(), P = X.P, lin = K().lin, c = X.cell[R.i], a = X.la[R.i], N = near(c, a);
    return N.live && (Math.min(lin(P.high, 10 ** N.r), lin(P.big, 10 ** (N.r + lrAt(T, c, a, place(R.day))))) < 0.92 || (N.rise > 0.15 && pct(N.z) > 60) || R.ucfs != null && wadeMore({mine: {cfs: R.ucfs * 10 ** N.r}, ucfs: R.ucfs, sq: R.sq, hw: 1, rise: 0, pc: 50}) > 0); };
  const wade = R => R.hw < 0.92 || (R.rise > 0.15 && R.pc > 60);
  // ... high as it always is at this time of year (snowmelt), not high for the date: the same warning, and it says so
  const asEver = R => R.ratio <= 1.3 && R.rise <= 0.08, ever = R => asEver(R) ? `, as usual for ${part(R.day)}` : "";
  // a spring answer that one temperature station gives, or two that disagree: the same day if springs fed it only in part, or fully.
  // On a day of high water that one label can decide the rating, and hide that the creek is dangerous
  const whatIf = R => X.rs && X.rs[R.i] && X.rs[R.i][5] && !R.mine && (R.kind === "spring" || R.kind === "partly") ? rate(R.i, R.k, R.kind === "spring" ? "partly" : "spring") : null;
  const mayBeHigh = R => { if (R.kind !== "spring" || wade(R)) return false; const A = whatIf(R); return !!A && wade(A); };
  const cls = R => CLS.find((k, i) => R.rating >= k[0] && (i > 1 || !(maybeHigh(R) || mayBeHigh(R) || riverHigh(R))));
  // high water against the creek's size (todaylive.py PAR.wade), by the high end of what it may carry, with the rise going on for as
  // long again: 0 high for this creek, 1 to wade with care, 2 dangerous. Without a flow in cfs it isn't known, so the card warns
  const wadeRisk = R => { const q = R.mine ? R.mine.cfs : R.cfw, W = X.P.wade;
    if (q == null || !(q >= 0) || !(R.sq > 0)) return 2;
    const v = q * 10 ** Math.max(R.rise || 0, 0) / R.sq ** W[2];
    return v >= W[1] ? 2 : v >= W[0] ? 1 : 0; };
  // a brook too small for its high water to be dangerous, on a map that knows no flow in cfs there: under SMALL[0] sq mi, and SMALL[1] times
  // its mean flow (the map's own, at least SMALL[2] cfs a sq mi) by today's standing at the gauges near stays under the second line.
  // At 31 gauges under 1 sq mi, each by its neighbours alone, that held on 20 of 100 high days; the day's mean was then never over the second
  // line, and none of the 93 yearly peaks over it fell on such a day (tools/today_test/small_brooks.py; 26 of the 31 in the West, one in
  // Vermont). In doubt no: another day than today, a gauge or dam on the creek, a side arm, a lake, water taken out or led in, springs or
  // limestone (they carry more than their land gives), clay land on a map with flows in cfs (it rises far more after rain than its neighbours tell), a flood (SMALL[3] times the typical day's water at the gauges near), June to September
  // (SMALL[4], [5]): a cloudburst on one slope isn't seen by the gauges near it (Englesby Brook, VT, July 18, 2000: 158 cfs from 0.9 sq mi)
  const SMALL = [1, 10, 1.2, 10, 10, 18];
  const tiny = (R, p) => !!p && !X.ql && !R.mine && R.k === 0 && R.src === "near" && !R.held && R.kind !== "spring" && R.kind !== "partly" && !/limestone|dolomite/.test(p.dr || "") && !/\b(River|Canal|Ditch|Springs?)\b/i.test(p.n || "") && R.i < X.D.n0 &&
    p.a * 0.386102 < SMALL[0] && R.sq < SMALL[0] * 1.1 && +p.q > 0 && !/^a (side channel|second outlet)/.test(p.dq || "") && !quietAt(R.i, halfOf(R.day)) && R.big < SMALL[3] && !(R.h >= SMALL[4] && R.h < SMALL[5]) &&
    SMALL[1] * Math.max(+p.q, SMALL[2] * R.sq) * R.big * 10 ** Math.max(R.rise || 0, 0) < X.P.wade[1] * R.sq ** X.P.wade[2];
  // ... and water that isn't high for the date (wade(R) is false) but takes the creek over the first line, which its usual flow stays
  // under: 1 with care, 2 where the range or the rise reaches the second line. Not asked of a creek that is always over it (a big
  // river). At Lexington's gauges on 3 days in 100; on USGS's visits on such days the first line was passed in 73 of 100 (wading.py)
  const wadeMore = R => { const m = R.mine ? R.mine.cfs : R.cfs, u = R.ucfs, W = X.P.wade, c = W[0] * R.sq ** W[2];
    return !wade(R) && m != null && u != null && R.sq > 0 && m >= c && u < c && m > 1.05 * u ? wadeRisk(R) || 1 : 0; };
  // ... or over the second line, from which wading is dangerous, though it isn't high for the date (that begins at about 2.4 times the usual):
  // a river whose usual is just under the line, at twice its usual, had no word. By the reading, else the estimate; a
  // spring's run that carries far more than its land gives has no such line (todaylive.big_water)
  const overLine = R => { if (R.src === "usual" || !(R.ratio >= 1.1) || !(R.sq > 0)) return false;
    const m = R.mine ? R.mine.cfs : R.cfs, P = X.P;
    if (m != null) return m >= P.wade[1] * R.sq ** P.wade[2] && !(P.care && R.ucfs > P.care * R.sq && R.sq < P.run);
    const d = X.ov.has(R.i) ? parseInt(X.ov.get(R.i)[halfOf(R.day)], 36) : 0;
    return d > 0 && R.ratio >= 1 + d / 10; };
  // below a dam, where today's flow isn't known: the gauge on the same river, if one reads (todaylive.river_gauges; no store of
  // water between them). Its reading warns here, stands in the flow's row and is the stretch's own in the sum (rate()). Where a
  // river's gauges aren't high on the same days (Back Creek, between two pumped-storage lakes) it only warns (warn: 1)
  const riverOf = R => { const q = !R.mine && R.held ? gaugeOf(R.i) : null;
    if (!q || !L || !fresh_(q[0])) return null;
    for (const [i, s] of X.own) if (s === q[0]) { const G = rate(i, R.k); if (G && G.mine) return {R: G, mi: q[1], warn: q[2], s}; }
    return null; };
  const away = m => m < 1 ? "under a mile away" : m < 2 ? "1 mile away" : `${Math.round(m)} miles away`;
  const riverHigh = R => { const V = riverOf(R); return !!V && wade(V.R); };
  // too high to fish (the user, 2026-12-30, "Yes, both red": a red line on the map, on the card a low number in a red box): a gauge on this river,
  // the stretch's own or the one its score goes by, says that the water is high for the date (from about 2.4 times its usual on), and over the line
  // from which wading is dangerous (wadeRisk; big water always). What is only estimated, high as usual for the date (snowmelt) or rising
  // but not high yet warns in words and keeps its number
  const HIGHCOL = "#d00000";
  const tooHigh = R => { if (!R || R.unk) return false; const V = R.mine ? null : riverOf(R), G = R.mine ? R : V && !V.warn ? V.R : null;
    return !!G && K().lin(X.P.high, G.ratio) < 0.92 && (!!bigAt(R.i, halfOf(R.day), null, R) || wadeRisk(G) === 2); };
  // ... and such a river fishes at most CAP % (the overview, 2026-12-30), so that its score today is always under 15, where the map's colours and
  // the word "poor" begin. The sum itself counts fish, water and mud, not the danger: over that line USGS's own crews waded on 32 of 100 visits,
  // under it on 93 and more (tools/today_test/wading.py). One place: the card, the map and the list all ask for it here
  const CAP = 14, fishes = R => tooHigh(R) ? Math.min(R.rating, CAP) : R.rating;
  // big water: a reach whose usual flow for the date is itself over the second line (todaylive.big_water; window.TODAY_BIG, in the
  // page itself). It is said on the card before today's numbers are asked for, without them, and on a day of low water too:
  // 0 no, 1 by an estimated flow, 2 by a gauge on the river. Where the answer is not no but not known, a quiet line says so:
  // silence must not read as safe (codes 2 to 6 of the list)
  let BG = null, QT = null;
  const listed = (M, i, h) => {
    if (!BG) { BG = new Map(); QT = new Map(); (window.TODAY_BIG || []).forEach(([m, s, q]) => { let v = 0; q.split(",").forEach(d => (s < 2 ? BG : QT).set(v += parseInt(d, 36), [m, s])); }); }
    const b = (M ? QT : BG).get(+i); return b && b[0] >> h & 1 ? 1 + b[1] : 0; };
  // a map without that list (no flow files yet): a rule that needs no calculation, on the safe side, and never a milder word. Big, over
  // the second line by the reach's own gauge, at its usual flow or today; without a gauge from ROUGH[0] sq mi on; from ROUGH[1] on
  // always. Of the half-months over the line at the natural gauges of Jackson, Central Vermont and Lexington 86 to 91 in 100 are on
  // rivers of 100 sq mi and more, only 22 to 48 on those of 500 and more (2026-12-30)
  const ROUGH = [100, 500];
  function rough(i, p, R) {
    if (window.TODAY_BIG || (X ? i >= X.D.n0 : /reservoir|lake/.test((p || {}).fl || ""))) return 0;
    const sq = p && p.a != null ? p.a * 0.386102 : X ? 10 ** (X.la[i] * 0.08 - 2) * 0.386102 : 0;
    if (sq >= ROUGH[1]) return 3;
    if (X && X.own.has(i)) {
      const line = X.P.wade[1] * sq ** X.P.wade[2], u = usualCfs(i, place(R ? R.day : day0())), m = R && R.mine ? R.mine.cfs : null;
      if (u != null || m != null) return Math.max(u || 0, m || 0) >= line ? 3 : 0;
    }
    return sq >= ROUGH[0] ? 3 : 0;
  }
  // such a map's side arms, and a lake's second outlets, of a river of that size: the routing sends all the water down the other arm,
  // so an arm's own drainage says nothing of its water. The river's size stands in the arm's flow line (06_map.side_text)
  function sideArm(p) {
    const q = (p || {}).dq || "", a = /^a side channel of .*?, which drains ([\d,.]+) sq mi beside it/.exec(q), b = !a && /^a second outlet of [^·]*?; it is scored on the size[^·]*?\(([\d,.]+) sq mi\)/.exec(q);
    if (window.TODAY_BIG || !(a || b) || +(a || b)[1].replace(/,/g, "") < ROUGH[0]) return "";
    return `${a ? "Side arm of a big river" : "Second outlet of a lake on a big river"}: how deep it runs isn't known. Look before you wade.`;
  }
  const bigAt = (i, h, p, R) => listed(0, i, h) || rough(i, p, R), quietAt = (i, h) => Math.max(0, listed(1, i, h) - 1);
  const bigWords = (k, more, p) => k > 2 ? `Big ${water(p)}${more ? ", and more than usual" : ""}: often too deep or too fast to wade.` : `Big water${more ? ", and more than usual" : ""}: often too deep or too fast to wade, even at its usual flow.${k < 2 ? " This flow is a rough estimate." : ""}`;
  // where no gauge stands: "this creek", but only this stretch of a river, or of a creek with a gauge elsewhere on it (the Snake has several)
  const ungauged = p => { const w = water(p), n = ((p || {}).n || "").toLowerCase(); return w === "river" || n && (LBLX().gauge_list || []).some(g => String(g[1]).toLowerCase().startsWith(n)) ? "this stretch of " + w : "this " + w; };
  const water = p => /\bRiver\b/.test((p || {}).n || "") ? "river" : "creek";
  const quietWords = (k, p, V) => { const w = water(p);
    return (V ? "Below a dam: the water can rise without warning." : k === 2 ? `We don't know how much water this ${w} carries: it runs below a dam, with no gauge.` : k === 3 ? "Below a dam: we don't know how much water comes down today." :
      k === 4 ? "A side arm: we don't know how much of the water runs here." : k === 5 ? `We don't know how much water this ${w} carries: some is taken out above, with no gauge.` :
      k === 7 ? `A canal may bring more water into this ${w}, and no gauge says how much.` :
      `This may be big water: by our rough estimate, its usual flow is almost too much to wade.`) + " Look before you wade."; };
  const quietBox = (i, p, h, V) => { const k = quietAt(i, h), t = k ? quietWords(k, p, V) : sideArm(p); return t ? `<div class="td-quiet">${t}</div>` : ""; };
  const bigBox = (i, p) => { const h = halfOf(day0()), k = bigAt(i, h, p); return k ? `<div class="td-warn">${bigWords(k, 0, p)}</div>` : quietBox(i, p, h); };
  // whose numbers: USGS's, or the Corps' in their place (corps())
  const byCorps = o => o && o.corps ? ", by the Army Corps of Engineers, provisional" : "";
  const whose = () => L.S.corps ? (L.S.kept ? "USGS, Army" : "Army") + " Corps of Engineers (provisional)" : "USGS (provisional)";
  const clock = t => new Date(t).toLocaleTimeString("en-US", {hour: "numeric", minute: "2-digit"});
  // (a reading of another day says which)
  const when = t => (new Date(t).toDateString() === new Date().toDateString() ? "" : new Date(t).toLocaleDateString("en-US", {weekday: "long"}) + ", ") + clock(t);
  // below a dam: a reading too old to count, but high: when it was. The number goes, the warning stays
  const oldHigh = R => { if (!R.held || R.k) return 0;
    const x = place(R.day), P = X.P, lin = K().lin, W = P.wade;
    for (const s of [X.own.get(R.i) || (X.rv.get(R.i) || [])[0], (X.rv2.get(R.i) || [])[0]]) {
      const o = s && L.own.get(s), g = o && tooOld(o) && X.g[X.gi.get(s)];
      if (!g) continue;
      const q = usualQ(g, x)[X.D.pc.indexOf(50)], u = 10 ** q, c = W[0] * (10 ** g.a * 0.386102) ** W[2];      // (or over the wading line, as wadeMore() has it)
      if (Math.min(lin(P.high, 10 ** o.r), lin(P.big, 10 ** (o.r + q - g.yr))) < 0.92 || (o.rise > 0.15 && pct(o.z) > 60) || (o.cfs >= c && u < c && o.cfs > 1.05 * u)) return o.t;
    }
    return 0; };
  const times = r => r >= 10 ? `${Math.round(r)}×` : `${r.toFixed(1)}×`;
  const MON = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const part = d => { const [, m, a] = d.split("-").map(Number); return `${a <= 10 ? "early" : a <= 20 ? "mid" : "late"}-${MON[m - 1]}`.replace(/^(early|late)-/, "$1 "); };
  // measured or estimated, the first words of a row (measured.py's words for the card's other facts: measured here, measured on this
  // creek, estimated from ...)
  const SRC = {here: ["Measured on this creek", "m"], river: ["Measured on this river", "m"], near: ["Estimated from other gauges", "e"], usual: ["Estimated: the usual for the date", "e"], air: ["Estimated from the weather", "e"], none: ["Not known", "u"]};
  const HERE = 0.25;        // miles: a gauge or thermometer this near stands on the stretch
  const chip = (s, txt) => `<span class="td-src ${SRC[s][1]}">${txt || SRC[s][0]}</span>`;
  // the flow in words, against the creek's own usual; never "dry"
  // cfs as said: two digits at most, more would sound surer than it is
  const flo = v => v < 0.095 ? "under 0.1" : v < 9.5 ? v.toFixed(1).replace(/\.0$/, "") : v < 99.5 ? String(Math.round(v)) : (p => (Math.round(v / p) * p).toLocaleString("en-US"))(10 ** (Math.floor(l10(v)) - 1));
  // a range over four times from end to end is said alone: a middle number would sound surer than it is
  const wideR = q => q[1] > 4 * q[0];
  // ... and on a brook under fl.alone sq mi always, where too few gauges stood to vouch for a number (Central Vermont: 15)
  const alone = R => wideR(R.cfr || R.ucfr) || R.sq < (X.fl.alone || 0);
  // a range whose top is over VAGUE times its bottom helps nobody: no figure, and it is said why (the words on high water still reckon with it)
  const VAGUE = 20, vague = R => !R.mine && !!R.cfr && R.cfr[1] > VAGUE * R.cfr[0];
  // on clay land, where the map's own hidden places on clay were said far too high: no figure, and why
  const onClay = R => X.cl.has(R.i) && !R.site;
  const CLAY = "Clay land: a creek like this can nearly run dry in late summer, and rise fast after rain.";
  const cfsWords = R => { const [a, b] = R.cfr, m = flo(R.cfs), u = "under 0.1";
    if (flo(b) === u) return `<b>${u} cfs</b>`;
    return alone(R) || m === u ? `<b>likely ${flo(a)} to ${flo(b)} cfs</b>` : `about <b>${m} cfs</b> (likely ${flo(a)} to ${flo(b)})`; };
  // where today stands among the days of its date, 0 to 100; a spring creek without a gauge is named by its ratio: how its days rank isn't known
  const rank = R => R.damp && !R.mine ? (q => q < 0.5 ? 5 : q < 0.72 ? 15 : q < 0.9 ? 30 : q <= 1.1 ? 50 : q <= 1.3 ? 65 : 80)(R.ratio) : R.pc;
  function flowWords(R, who) {
    const V = R.src === "usual" || R.src === "river" ? riverOf(R) : null, vq = V && V.R.ratio;
    if (V) return `Below a dam: the dam sets its water, and it can rise without warning. ${R.src === "river" ? "That gauge" : `The gauge on this ${water(who)}, ${away(V.mi)},`} reads <b>${V.R.mine.cfs >= 10 ? Math.round(V.R.mine.cfs).toLocaleString("en-US") : V.R.mine.cfs.toFixed(1)} cfs</b>, ` +
      (vq >= 1.5 ? `about ${times(vq)} its usual for ${part(R.day)}.` : vq >= 1.05 || vq < 0.95 ? `about ${Math.round(vq * 20) * 5}% of its usual for ${part(R.day)}.` : `its usual for ${part(R.day)}.`);
    if (R.src === "usual") return R.held ? `Below a dam: the dam sets its water, it can rise without warning, and ${silent(R) ? `the gauge on this ${water(who)} ${silent(R)}` : `no gauge on ${ungauged(who)} says how much there is today`}.` :
      (L.rows.length ? (asof ? "No gauge near enough to say." : "No live gauge near enough to say whether the water is high.") : asof ? "The gauges' readings didn't come." : noLive() + " We can't say whether the water is high.") + (R.ucfs != null && !(R.ucfr && alone({...R, cfr: null})) ? ` The usual for ${part(R.day)} is about ${flo(R.ucfs)} cfs${R.site ? "" : " (estimated)"}.` : "") + (onClay(R) ? ` ${CLAY}` : "");
    const D_ = R.damp && !R.mine, p = rank(R), lab = R.hi < 0.6 ? "Blown out" : R.hi < 0.92 ? "High" : p < 10 ? "Very low" : p < 25 ? "Low" : p < 40 ? "A little low" : p <= 60 ? "About its usual" : p <= 75 ? "A little above usual" : "Nicely above usual";
    const dp = Math.round(100 * (R.ratio ** X.P.depth - 1)), tr = R.rise > 0.08 ? ", rising" : R.rise < -0.06 ? ", falling" : "", q = R.ratio;
    const n = q >= 1.5 ? `about ${times(q)} the usual for ${part(R.day)}` : q >= 1.05 || q < 0.95 ? `about ${Math.round(q * 20) * 5}% of the usual for ${part(R.day)}` : `the usual for ${part(R.day)}`;
    const own = D_ ? "" : p >= 60 ? `, more water than on ${p > 98 ? "nearly all" : Math.round(p) + "% of"} days then` : p <= 40 ? `, less than on ${p < 2 ? "nearly all" : Math.round(100 - p) + "% of"} days then` : "";
    // (the sum's fit is low for floods, where high water itself marks the day down: the words go by the readings' middle at
    // 3-5, 5-8 and over 8 times the usual: 17, 50 and 92 NTU)
    const m = Math.max(R.ntu || 0, q >= 8 ? 92 : q >= 5 ? 49 : q >= 3 ? 17 : 0);
    const mud = m < 10 ? "" : m < 25 ? " Likely a little cloudy." : m < 50 ? " Likely murky." : " Likely muddy.";
    const [a, b] = R.sure.flow || [], n1 = v => v >= 9.5 ? Math.round(v) : v.toFixed(1), rg = R.cfr && !vague(R) ? "" : R.sure.flow ? ` <span class="cdm">Likely ${b >= 2 ? `${n1(a)} to ${n1(b)} times` : `${Math.round(a * 20) * 5} to ${Math.round(b * 20) * 5}% of`} the usual (8 days in 10).</span>` : "";
    return `<b>${lab}</b>${tr}: ${R.mine ? `${R.mine.cfs >= 10 ? Math.round(R.mine.cfs).toLocaleString("en-US") : R.mine.cfs.toFixed(1)} cfs, ` : R.cfs != null && !vague(R) ? `${cfsWords(R)}, ` : ""}${n}${own}.` +
      (Math.abs(dp) >= 5 ? ` Roughly ${Math.abs(dp)}% ${dp > 0 ? "deeper" : "shallower"} than usual.` : "") + mud + rg + (onClay(R) ? ` <span class="cdm">${CLAY} We can't say how much water it carries.</span>` :
        vague(R) ? ` <span class="cdm">We can't say how much water it carries: on creeks like this our estimates are too far off.</span>` : "");
  }
  // a map whose estimates missed the warm readings of its own test (D.heat: the lowest estimate, deg F, at which water of 68 was
  // read; tools/today_test/hand_temps.py) never calls an estimated creek cool enough
  const blind = R => !!X.D.heat && R.tsrc !== "here" && !R.tw;
  const mayBeHot = R => blind(R) && R.T * 9 / 5 + 32 >= X.D.heat;
  function waterWords(R) {
    const d = Math.round((R.T - R.usT) * 9 / 5), f = R.T * 9 / 5 + 32, nw = R.site && L.S.now[R.site];
    const w = R.T < 4 ? "cold, trout barely feed" : R.T < 7 ? "cold, trout are slow" : R.T < 10 ? "cool, trout are waking up" : R.sT < 0.95 ? "warm for trout" : blind(R) ? 0 : "good for trout";
    return `About <b>${Math.round(f)} °F</b> at the day's warmest${w ? ": " + w : ", but we can't tell here if it gets too warm for trout"}.` + (Math.abs(d) >= 2 ? ` ${Math.abs(d)}° ${d > 0 ? "warmer" : "colder"} than usual.` : "") +
      (R.sure.t && (R.tsrc === "near" || R.tsrc === "air") ? ` <span class="cdm">Likely ${Math.max(32, Math.round(f + R.sure.t[0]))} to ${Math.round(f + R.sure.t[1])} °F (${R.kind === "spring" ? 9 : 8} days in 10).</span>` : "") +
      (nw ? ` It was ${Math.round(nw[0])} °F ${when(nw[1]).replace(/^\d/, "at $&")}.` : "");
  }
  // the water's own warning, one line, the strongest that holds: [1 today's water, 0 big water at its usual flow, the words]; null: none.
  // glance: before today's numbers are on the card, so no line may point at them
  function waterWarn(R, p, glance) {
    const a = warnBy(R, p, glance), red = !!a && a[0] === 1, was = !R.mine && !R.held && !R.k && (L.own.get(X.own.get(R.i)) || {}).aged, M = red && !was ? null : withDam(R), b = M && withL(L.all, () => warnBy(M, p, glance));
    if (!b || b[0] !== 1) return a;
    if (!was) return b;
    // (its own gauge was high and has fallen silent: the card says when. The gauges near speak where they warn as strongly themselves)
    const big = bigAt(R.i, halfOf(R.day), p, R), bad = Q => wade(Q) && (!!big || wadeRisk(Q) === 2);
    if (red && (!bad(M) || bad(R))) return a;
    return [1, `${big ? bigWords(big, 0, p) + " And the" : "The"} gauge on this ${water(p)} ${wade(M) ? "stood high" : "showed more water than usual"} at its last reading (${when(M.mine.t)})${bad(M) ? ", and wading was dangerous then" : ""}. It has sent none since. Look before you wade.`];
  }
  function warnBy(R, p, glance) {
    const big = bigAt(R.i, halfOf(R.day), p, R), V = riverOf(R), vk = !V ? -1 : wade(V.R) ? big ? 2 : wadeRisk(V.R) : big ? -1 : overLine(V.R) ? 2 : wadeMore(V.R) ? 1 : -1;
    if (vk >= 0) return [1, `${!wade(V.R) ? "More water than usual" : V.R.hw < 0.6 ? "Very high water" : "High water"}${V.R.rise > 0.08 ? ", and rising," : wade(V.R) && ever(V.R) ? ever(V.R) + "," : ""} at the gauge on this ${water(p)}, ${away(V.mi)}: ${["look before you wade", "wade only with care, and keep children out", "wading is dangerous"][vk]}.`];
    const was = oldHigh(R);
    if (was) return [1, `The gauge on this ${water(p)} stood high at its last reading (${when(was)}), and we don't know how much water the dam lets down now. Look before you wade.`];
    // (the river's nearer gauge is silent and the next one isn't high: on 2 to 20 of 100 stretch-days with a red line by the nearer one the
    // next one shows none, mostly at 1.05 to 1.35 times the usual)
    if (V && !big && silent(R)) return [0, `The gauge nearer by ${silent(R)}. The next one on this ${water(p)}, ${away(V.mi)}, isn't high, but here the water can differ, and the dam can raise it without warning. Look before you wade.`];
    if (!V && nearHigh(R)) return [1, `${big ? bigWords(big, 0, p) + " And the" : "The"} creeks near here run high today, and we don't know how much water the dam lets down: wading may be dangerous. Look before you wade.`];
    if (!V && wade(R)) { const k = big ? 2 : wadeRisk(R), up = R.rise > 0.08;
      if (!big && tiny(R, p)) return [1, `${R.hi < 0.6 ? "Very high" : "High"} water${glance ? " today" : ""} for this brook${up ? ", and rising" : ""}: likely cloudy and hard to fish. Stay out of fast water.`];
      return [1, `${R.hw < 0.6 ? "Very high" : "High"} water${glance ? " today" : ""}${ever(R)}${k ? up ? " and rising" : "" : ` for this creek${up ? ", and rising" : ""}`}${["", ": wade only with care, and keep children out", ": wading is dangerous"][k]}.`]; }
    if (big) { const more = R.src !== "usual" && R.ratio >= 1.1 && rank(R) > 60; return [more ? 1 : 0, bigWords(big, more, p)]; }
    if (overLine(R)) return [1, R.mine ? "More water than usual: wading is dangerous." : "More water than usual, and it may be too high to wade: this flow is a rough estimate."];
    if (mayBeHigh(R)) return [1, `The water may be ${glance ? "high today" : "much higher than this"}: that springs feed this creek rests on ${X.rs[R.i][0] > 1 ? "two stations that disagree" : "one station"}. Look before you wade.`];
    const m = wadeMore(R);
    return !m ? null : [1, m < 2 ? "More water than usual: wade only with care, and keep children out."
      : R.mine ? "More water than usual, and rising: it may get too high to wade." : "More water than usual, and it may be too high to wade: this flow is a rough estimate."];
  }
  // the quietest line: a stretch whose usual flow for the date is over the first line of par.wade, under the second. By its gauge, else
  // the estimate; not a lake's water, nor a spring's run that carries far more than its land gives (as todaylive.big_water). R: today
  // is known and under the first line: nothing to say
  // From WIDE sq mi on it is never silent: a river that size can be low and still have deep, fast places
  const WIDE = 300;
  function careLine(i, R, p) {
    const sq = p && p.a != null ? p.a * 0.386102 : X ? 10 ** (X.la[i] * 0.08 - 2) * 0.386102 : 0, lake = X ? i >= X.D.n0 : /reservoir|lake/.test((p || {}).fl || "");
    const least = !lake && sq >= WIDE ? `<div class="td-quiet">A big ${water(p)}, even when it is low: wade only with care.</div>` : "";
    if (!X || !X.P.care || lake) return least;
    const W = X.P.wade, u = usualCfs(i, place(day0())), m = R && (R.mine ? R.mine.cfs : R.cfs);
    if (u == null || u < W[0] * sq ** W[2] || u > X.P.care * sq && sq < X.P.run || m != null && m < W[0] * sq ** W[2]) return least;
    return `<div class="td-quiet">At its usual flow, wade only with care.${X.own.has(i) ? "" : " This flow is a rough estimate."}</div>`;
  }
  function warnings(R, p) {
    const o = [], f = R.T * 9 / 5 + 32, stop = R.brook ? X.P.stop[0] : X.P.stop[1], m = R.tsrc === "here" ? 0 : R.sure.t ? R.sure.t[1] : X.P.margin;
    // 68 deg F and more: rainbows, browns and brook trout alike (deaths after release measured from there up); brook trout
    // water from 65: the agencies' advice, without a study of deaths behind it, so it says less. An estimate warns when the
    // warm end of its range reaches the limit: a missed warning costs fish, a false one a trip
    const all = X.P.stop[1], near = `water near ${Math.round(f)} °F at its warmest`;
    if (f >= all) o.push(`Too warm to fish for trout ${f >= all + 4 ? "today" : "this afternoon"}: ${near}. Trout played in water this warm can die after you let them go.`);
    else if (f >= all - m) o.push(`This creek may pass ${all} °F this afternoon, too warm to fish for trout. Take its temperature before you fish.`);
    else if (f >= stop) o.push(`Warm for brook trout: ${near}. Fish early, land them fast, or pick a colder creek.`);
    else if (mayBeHot(R)) o.push("We can't tell whether this creek gets too warm for trout today: our estimates on this map run too cool. Take its temperature before you fish.");
    else if (R.sure.t && f >= stop - m) o.push(`This creek may pass ${stop} °F this afternoon, warm for brook trout. Take its temperature before you fish.`);
    const ww = waterWarn(R, p);
    if (ww) o.push(ww[1]);
    o.wade = !!ww;
    const w = R.w, rn = w ? Math.max(w.r[R.j] || 0, w.r[R.j + 1] || 0) : 0;
    if (rn >= 1) o.push(`About ${rn.toFixed(1)} in of rain ${w.r[R.j] >= 1 ? "today" : "tomorrow"}: creeks can rise fast.`);
    return o;
  }
  function why(R) {
    const parts = [[R.sT, R.T < 7 ? "cold water" : R.T < 10 ? "cool water" : "warm water"], [R.ratio < 0.95 ? R.low : 1, "low water"], [R.hi, R.hi < 0.6 ? "blown out" : "high water"], [R.sL, R.T >= 12 ? (R.sun > 0.7 ? "bright sun" : "sun on the water") : R.sun > 0.35 ? "little sun reaches it" : "cloudy"], [R.sI, "ice"], [R.sC, "muddy water"],
      [R.sO, "low oxygen"], [R.sB, "few insects about"], [R.dry, "it runs dry some summers"]].filter(a => a[0] < 0.9).sort((a, b) => a[0] - b[0]);
    return parts.slice(0, 2).map(a => a[1]);
  }
  const inch = v => v < 0.05 ? "" : `${v.toFixed(1)} in`;
  const falls = (r, s, of) => [[r, "rain"], [s, "snow"]].filter(a => inch(a[0] || 0)).map(a => `${inch(a[0])} ${of}${a[1]}`).join(" and ");      // "0.3 in of rain and 2.0 in of snow"
  function wxWords(R) {
    const w = R.w, j = R.j;
    if (!w) return "";
    const sum3 = v => [0, 1, 2].reduce((a, q) => a + (v[j - 1 - q] || 0), 0), past = falls(sum3(w.r), sum3(w.sn), "of "), now = falls(w.r[j], w.sn[j], "of "), dp = w.pr[j] != null && w.pr[j - 1] != null ? w.pr[j] - w.pr[j - 1] : null;
    const sky = w.sun[j] == null ? "" : w.sun[j] > 0.7 ? "mostly sunny" : w.sun[j] > 0.35 ? "some sun" : "cloudy";
    const a = [sky, w.ax[j] != null ? `high ${Math.round(w.ax[j])} °F` : "", now ? now + " today" : "no rain", past ? `${past} over the 3 days before` : ""].filter(Boolean).join(", ");
    return a[0].toUpperCase() + a.slice(1) + "." + (w.pr[j] != null ? ` <span class="cdm">Air pressure ${(w.pr[j] / 33.8639).toFixed(1)} in${dp == null || Math.abs(dp) < 2 ? ", steady" : dp > 0 ? ", rising" : ", falling"} (not scored).</span>` : "");
  }
  // what the flow rests on where no gauge is on the creek: how many gauges, how near, and what creeks they are on
  function flowFrom(R) {
    const N = R.N, n = N.n, mi = v => Math.max(1, Math.round(v));
    // (the range, with each gauge's river hidden: about.inside, 0.76 to 0.79)
    const rng = R.cfs == null || vague(R) ? "" : " The usual flow is an estimate too. " + (R.sq < (X.fl.untested || 0) ? "The range is untested on a creek this small: no gauge stands on one here." : "The real flow is in the range about 3 days in 4.");
    if (!R.kind) return `<span class="cdm">${n} gauge${n > 1 ? "s" : ""} within 30 mi, nearest ${mi(N.mi)} mi${rng && "." + rng}</span>`;
    const o = N.on("o"), s = N.on("s") + N.on("p"), u = n - o - s, a = (k, one, many) => k ? `${k} on ${k > 1 ? many : one}` : "";
    const on = [a(o, "an ordinary creek", "ordinary creeks"), s ? `${s} with springs` : "", u > 0 ? `${u} not known` : ""].filter(Boolean);
    const all = on.length === 1 && o ? ` on ${n > 1 ? "ordinary creeks" : "an ordinary creek"}` : "";
    return `<span class="cdm">From ${n} gauge${n > 1 ? "s" : ""}${all} within ${Math.max(30, Math.ceil(N.far))} mi, nearest ${mi(N.mi)} mi${all ? "" : ` (${on.join(", ")})`}.${R.damp ? " Spring creeks swing less, and that is counted." : ""}${rng}</span>`;
  }
  function waterFrom(R) {
    if (!R.kind || (R.tsrc !== "near" && R.tsrc !== "air")) return null;
    const by = R.tsrc === "near" ? "how warm or cold thermometers nearby read now" : "the weather", n = R.u && R.u[2];
    const t = {own: `No thermometer here now: from ${n ? n + " readings" : "a thermometer that stood here"}, and ${by}.`, mile: `No thermometer here: from a past one within a mile on this creek, and ${by}.`,
      kind: `No reading here: from how limestone spring creeks run at this time of year, and ${by}.`, today: `No thermometer here: from the usual for a creek of this size and elevation, and ${by}.`}[R.from];
    return `<span class="cdm">${t}</span>`;
  }
  // what we hold on springs here, and what it rests on. Only what was measured is said as a fact
  function springWords(R) {
    if (!X.S) return "";
    const s = X.S[R.i], pt = X.part[R.i], m = t => `<div>${chip("here", "Measured")} <span class="cdm">${t}</span></div>`, e = t => `<div>${chip("near", "Not measured here")} <span class="cdm">${t}</span></div>`;
    const it = pt ? `the ${pt[1] ? "lower" : "upper"} ${pt[0] >= 40 && pt[0] <= 60 ? "half" : "part"} of this stretch` : "this creek";
    // (what it rests on, where that is little: how many stations, readings and years; and what today would be if they mislead)
    const b = X.rs[R.i], at1 = b ? ` ${b[0] > 1 ? "Two stations" + (b[5] === 1 ? " that disagree" : "") : "One station"}: ${b[1]} readings, ${b[2]}${b[3] > b[2] ? ` to ${b[3]}` : ""}.` : "", A = whatIf(R);
    const doubt = A && !R.unk && Math.abs(A.rating - R.rating) >= 20 ? `<div class="cdm">${b[5] > 1 ? "All on this one station" : "Not certain"}: if springs feed it ${R.kind === "spring" ? "only in part" : "fully"}, today would be ${Math.round(A.rating)}%, not ${Math.round(R.rating)}%.</div>` : "";
    const T = "By its water temperature: cool in summer, mild in winter." + at1, rest = pt ? " We don't know about the rest." : "";
    const odd = v => v ? ` Of 100 such creeks measured here, ${v} ${v > 1 ? "were" : "was"} steady all the same, as spring creeks are.` : "";
    // (a fact beside the answer, not a part of it: springs near a creek don't always feed it much)
    const c = X.cs[R.i], cold = c ? m(`A ${c[0] <= 57 ? "cold " : ""}spring, ${c[0]} °F, rises ${c[1] ? (c[1] / 10).toFixed(1) + " mi upstream" : "beside this stretch"}.`) : "";
    return ({4: `<b>Springs feed ${it}.</b>${rest}` + m(T), 5: `<b>Springs feed ${it}.</b>${rest}` + m("By its flow: it holds up when other creeks drop."), 13: `<b>Springs feed ${it}</b> and hold its temperature steady; its flow rises and falls like an ordinary creek's.` + m("By its water temperature and its flow."),
      6: `Springs likely feed ${it}.` + e(b && b[4] ? `Measured ${(b[4] / 10).toFixed(1)} mi along the same creek.${at1}` : "Measured further along the same creek."), 7: `<b>Springs feed part of its water.</b>` + m(b ? "By its water temperature." + at1 : "By its water temperature or its flow."),
      8: `An ordinary creek here, not spring-fed.` + m("By its water temperature: it follows the air."), 9: `An ordinary creek here, not spring-fed.` + m("By its flow: it drops like other creeks."),
      10: `Counted as an ordinary creek.` + e("Measured further along the same creek: not spring-fed there."), 11: `We know of no springs here. Counted as an ordinary creek.` + e("No limestone near, and no measured spring above." + odd(X.odds[0])),
      16: `Counted as an ordinary creek.` + e("A spring is listed beside it, but we hold nothing that shows it feeds much of this creek. No limestone near." + odd(X.odds[0])),
      12: `Counted as an ordinary creek.` + e("Limestone is near, but this creek is unlike the measured spring creeks." + odd(X.odds[1])),
      14: `<b>Its water holds steadier than most creeks' here</b>: cooler in summer, milder in winter. We don't know why.` + m("By its water temperature. No rock known for springs is near."),
      15: pt ? `<b>Springs feed ${it}</b>, and the rest at least in part; nobody has measured that.` + m(T) : `<b>Springs feed this creek, at least in part; nobody has measured it.</b>` +
        e(`Measured springs within about 3 miles above give half or more of its late-summer flow, in limestone.${X.odds[2] ? ` Of ${X.odds[2][1]} such creeks that were measured, ${X.odds[2][0]} were fed by springs at least in part.` : ""}`),
      1: `<b>We don't know if springs feed this creek.</b> <span class="cdm">We hold no reading, and the rock doesn't settle it. Counted as an ordinary creek, with a wider range.</span>`,
      2: `<b>We don't know if springs feed this creek.</b> <span class="cdm">Water measured on it holds steady, but no rock known for springs is near.</span>`,
      3: `<b>We don't know if springs feed this creek.</b> <span class="cdm">Below a dam steady water proves nothing.</span>`}[s] || "") + (s >= 7 && s < 13 && pt ? ` <span class="cdm">Springs feed ${it}.</span>` : "") + doubt + cold;
  }
  // what the days ahead rest on. Where a map's own gauges say "same as today" is nearer than any sum (par.step 1, 0, 0 ...: data/today/days_ahead.json)
  // the flow isn't forecast at all, and the card says so
  const nextNote = () => X.P.step[0] === 1 && !X.P.step.slice(1).some(Boolean) ? "The flow is taken as it is today: rain or melting snow can change it. The rest is from the weather forecast: rough." : "From the forecast: rough.";
  // tomorrow and the weekend (the next Saturday and Sunday within the forecast)
  function days() {
    const wd = k => new Date(plus(L.S.day, k) + "T12:00:00Z").getUTCDay(), o = [[1, "Tomorrow"]];
    for (let k = 1; k <= 6; k++) if (wd(k) === 6 || wd(k) === 0) { const n = wd(k) === 6 ? "Saturday" : "Sunday"; if (k === 1) o[0][1] = "Tomorrow"; else o.push([k, n]); }
    return o;
  }
  // today's score in the card's words: the badge's own (all trout, native or bigger trout, or the stocked one, less outside its season, as the
  // map's colours count it: stocked.when_values)
  function sumWords(p, R, stocked) {
    const ss = stocked && window.ssParts ? ssParts(p) : null, off = ss && !ss.hs.has(R.h) ? X.P.out : 1;
    const kb = !ss && window.troutKinds && window.streamFilter ? troutKinds.badge(p, streamFilter.score()) : null;      // (Native or Bigger chosen: that score)
    const v = ss ? +p.ss : kb ? kb[0] : +p.fs || 0;
    return `${ss ? "Stocked" : kb ? kb[1][0] + kb[1].slice(1).toLowerCase() : "Fish"} score ${Math.round(v)} × ${Math.round(fishes(R))}%${off < 1 ? ` × ${Math.round(100 * off)}% (not stocked lately)` : ""} = <b>${Math.round(v * fishes(R) * off / 100)}</b> today`;
  }
  const gaugeName = s => ((LBLX().gauge_list || []).find(z => String(z[0]) === s) || [])[1] || "";
  // "Measured here" where the gauge or thermometer stands on the stretch, else how far off on the creek
  const onCreek = (p, g) => { const d = g && p.x != null && p.y != null ? miles(+p.y, +p.x, g.y, g.x) : null;
    return d === null ? chip("here") : d <= HERE ? chip("here", "Measured here") : chip("here", `Measured on this creek, ${d < 0.95 ? d.toFixed(1) : d.toFixed(1).replace(/\.0$/, "")} mi from here`); };
  function html(p, id, stocked) {
    // (while there is no box of today's numbers, what is said of the water stands at the card's head: headBox())
    if (state === "busy" && !L) return `<div class="td-load">Getting today's water and weather…</div>`;
    if (!L) return `<div class="td-load">Today's numbers couldn't be loaded.</div>`;
    const R = rate(id);
    if (!R) return `<div class="td-load">No rating here: this creek has no temperature estimate.</div>`;
    const [, lab, q] = cls(R), w = why(R), g = X.g[X.gi.get(R.site)], rows = [];
    const V = riverOf(R), gone = silent(R), high = tooHigh(R) ? (V ? V.R : R).hw < 0.6 ? "very high" : "high" : "";
    const est = R.unk ? (V && V.warn ? `<span class="cdm">That gauge only warns: on this ${water(p)} two gauges can read far apart on the same day.</span>` : "") : R.src === "near" ? (gone ? `<span class="cdm">The gauge on this creek ${gone}.</span> ` : "") + flowFrom(R) : R.src === "here" ? `<span class="cdm">${esc(g ? gaugeName(g.s) : "")}, ${asof ? "daily mean" : when(R.mine.t) + byCorps(R.mine)}</span>`
      : R.src === "river" ? `<span class="cdm">${esc(gaugeName(V.s))}, ${asof ? "daily mean" : when(V.R.mine.t) + byCorps(V.R.mine)}. ${asof ? "The" : "Today's"} score goes by it.${gone ? ` The gauge nearer by ${gone}.` : ""}</span>`
      : `<span class="cdm">${V && V.warn ? "That gauge only warns: on this " + water(p) + " two gauges can read far apart on the same day. " : ""}Scored as if usual for the date.</span>`;
    rows.push(["Flow", `<div>${R.src === "here" ? onCreek(p, g) : R.src === "river" ? chip("river", `Measured on ${X.arm.has(R.i) ? "the river beside it" : "this " + water(p)}, ${away(V.mi)}`) : chip(R.src === "near" ? "near" : "none")}</div>${flowWords(R, p)}<div>${est}</div>`]);
    const wq = X.w.find(q => q.s === R.site), wc = R.tsrc === "here" ? onCreek(p, wq) : R.tw && R.tsrc === "usual" ? chip("usual", "Estimated: held cool by the dam") : chip(R.tsrc, R.tsrc !== "near" ? "" : R.from === "own" ? "Estimated from this creek's past readings" : "Estimated from other thermometers");
    const wn = waterFrom(R) || (R.tsrc === "here" ? `<span class="cdm">Yesterday's high there, moved by the air's change.</span>` : R.tsrc === "near" || R.tsrc === "air" ? `<span class="cdm">About ${(X.D.off || [3, 4])[R.sq < 1 ? 1 : 0]} °F off on average.</span>` : "");
    rows.push(["Water", `<div>${wc}</div>${R.tw && R.tsrc === "usual" ? `About <b>${degf(R.T)}</b>.` : waterWords(R)}${wn ? `<div>${wn}</div>` : ""}`]);
    const sp = springWords(R);
    if (sp) rows.push(["Springs", sp]);
    const wx = wxWords(R);
    if (wx) rows.push(["Weather", wx]);
    // (the days ahead are worked out from the rain that is forecast: below a dam that says nothing)
    if (R.held && (R.src !== "usual" || R.unk) || R.unk) rows.push(["Next", `<span class="cdm">Not known${R.held ? ": the dam sets its water" : ""}.</span>`]);
    else if (R.w && R.src !== "usual") rows.push(["Next", days().map(([k, n]) => { const F = rate(id, k), rn = falls(F.w.r[F.j], F.w.sn[F.j], ""), c = cls(F); if (F.w.r[F.j] == null) return "";
      return `<div><b>${n}</b> <i class="${c[2]} td-dot"></i>${c[1]} (${Math.round(F.rating)}%)${rn ? ` · ${rn}` : ""}${maybeHigh(F) ? ` · ${F.hi < 0.6 ? "blown out" : "high water"}` : ""}</div>`; }).join("") + `<div class="cdm">${nextNote()}</div>`]);
    // (a gauge that stands here says today's flow: then only what is said for want of one goes)
    const warn = warnings(R, p), quiet_ = warn.wade ? "" : R.mine && quietAt(R.i, halfOf(R.day)) === 3 ? careLine(R.i, R, p) : quietBox(R.i, p, halfOf(R.day), V) || careLine(R.i, R, p), quiet = quiet_ || ((R.unk || far(R)) && !warn.wade ? `<div class="td-quiet">We can't say whether the water is high: look before you wade.</div>` : ""), small = R.src === "near" && R.sq < 5;
    // (no reading: no number at all; an ordinary creek keeps its usual score, and the card says whose it is)
    const unk = R.unk === 1 ? whyDam(R, p) : R.unk ? `No new reading: at ${when((R.mine || V.R.mine).t)} this ${water(p)} was high, and we don't know how much water there is now.` : "", plain = !unk && R.src === "usual";
    const noRead = plain ? bare() || `No ${asof ? "" : "live "}reading near enough${asof ? "" : " right now"}.` : "";
    return `<div class="td-h"><i class="${unk ? "qn" : high ? "qh" : q}">${unk ? "–" : Math.round(fishes(R)) + "%"}</i><div><b>${plain ? `Usual for ${part(R.day)}` : asof ? new Date(asof + "T12:00:00Z").toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric", timeZone: "UTC"}) : "Today"}: ${unk ? "not known" : high ? "too high to fish" : lab + (mayBeHot(R) && R.rating >= 35 ? ", if it isn't too warm" : "")}</b>` +
      `${unk ? "" : high ? ` · ${high} water by the gauge on this ${water(p)}` : w.length ? " · " + esc(w.join(", ")) : ""}<div class="cdm">${unk ? unk : plain ? `${noRead} ${usualFor(1)} ${sumWords(p, R, stocked).replace(/ today$/, "")}` : sumWords(p, R, stocked)}</div></div></div>` +
      (warn.length ? `<div class="td-warn">${warn.map(x => `<div>${esc(x)}</div>`).join("")}</div>` : "") + quiet +
      `<table class="td-t">${rows.map(([a, b]) => `<tr><td>${a}</td><td>${b}</td></tr>`).join("")}</table>` +
      `<div class="cdm td-f">${small ? "No gauge is on a creek this small, so this is a rough guess. " : ""}Nobody has looked at this creek today: look before you wade.` +
      `${L.S.kept ? ` From ${clock(L.S.t)}: ${L.S.corps ? "newer numbers only from the Army Corps of Engineers" : "no newer numbers came"}.` : ""} ${whose()} · <a href="https://open-meteo.com/" target="_blank" rel="noopener">Weather: Open-Meteo</a>, CC BY 4.0</div>`;
  }
  // ---- the day's gauges before anything is tapped (the overview, 2026-12-29: a green line beside a flooded river, and the warning only
  // behind the button). When a card opens, one request for the flow at all of the map's gauges, kept for GL.keep minutes and never
  // one a card. No answer within GL.wait seconds: the card stays as it is, and it isn't asked again for GL.again minutes.
  // These numbers are for the warning only (yesterday's flow isn't among them, so a rise shows after the tap); the box of today's
  // numbers asks for its own
  const GL = {keep: 30, wait: 5, again: 2}, GKEY = () => "streams.glance.v1." + (LBLX().area || "");
  let PK = null, looking = null, missed = 0;
  const withL = (l, f) => { const was = L; L = l; try { return f(); } finally { L = was; } };
  const fresh = l => !!l && l.S.day === day0() && Date.now() - l.S.t < GL.keep * 60e3 && flows(l.S);
  const glanceOf = () => asof ? null : fresh(L) ? L : fresh(PK) ? PK : null;
  function look() {
    if (glanceOf()) return Promise.resolve(true);
    if (looking) return looking;
    if (asof || navigator.onLine === false || Date.now() - missed < GL.again * 60e3) return Promise.resolve(false);
    return looking = (async () => {
      try {
        await numbers();
        unpack();
        let S = null;
        try { S = JSON.parse(localStorage.getItem(GKEY()) || "null"); } catch (e) { /* private */ }
        if (!S || !fresh({S})) {
          S = {day: day0(), t: Date.now(), flow: {}, temp: {}, now: {}, wx: null, err: []};
          let no = null;
          await Promise.all(chunks(X.g.map(g => g.s), 150).map(async ids => {
            const js = await json(LATEST + "?" + new URLSearchParams({f: "json", skipGeometry: "true", limit: "1000", parameter_code: "00060",
              monitoring_location_id: ids.map(s => "USGS-" + s).join(","), properties: "monitoring_location_id,time,value,qualifier"}), GL.wait * 1000);
            (js.features || []).forEach(({properties: q}) => { const s = q.monitoring_location_id.slice(5), t = Date.parse(q.time), was = S.flow[s], ice = [].concat(q.qualifier || []).some(k => /ice/i.test(k));
              if (Date.now() - t <= X.P.old * 3600e3 && (q.value != null || ice) && !(was && was[1] >= t)) S.flow[s] = [q.value == null ? null : Number(q.value), t, ice ? 1 : 0, null]; });
          })).catch(e => { no = e; S = {...S, flow: {}}; });       // (part of an answer is none)
          // (USGS sends nothing: the Corps' gauges, by the one request the box of today's numbers shares)
          if (!flows(S)) { const cw = await corps(); for (const s in cw) S.flow[s] = [cw[s][0], cw[s][1], 0, null, S.corps = 1]; }
          if (!flows(S)) throw no || new Error("no gauge answered");
          if (!S.corps) try { localStorage.setItem(GKEY(), JSON.stringify(S)); } catch (e) { /* full, or private */ }
        }
        const was = L;
        try { PK = digest(S); } finally { L = was; }
        return true;
      } catch (e) { missed = Date.now(); console.warn("Today: a look at the gauges: " + e.message); return false; }
    })().finally(() => { looking = null; });
  }
  // what is said of the water at the card's head, while the box of today's numbers isn't open: the warning by the day's gauges, else
  // big water, else the quiet line, else the care line -> [the lines, 1: today's water is high]
  function headBox(id, p) {
    const l = glanceOf(), h0 = halfOf(day0()), clay = X && X.cl.has(+id) && h0 >= 12 && h0 < 20 ? `<div class="td-quiet">${CLAY}</div>` : "";
    if (l) try {
      const r = withL(l, () => { const R = rate(id); if (!R) return null; const w = waterWarn(R, p, true), h = halfOf(R.day), no = far(R) && !(w && w[0] === 1) ? `<div class="td-quiet td-none">No live gauge near enough: we can't say whether the water is high. Look before you wade.</div>` : "";
        return w ? [`<div class="td-warn">${esc(w[1])}${l.S.corps ? `<div class="cdm">Gauges read by the Army Corps of Engineers, provisional.</div>` : ""}</div>${no}`, w[0]] : [((R.mine && quietAt(id, h) === 3 ? "" : quietBox(id, p, h, riverOf(R))) || careLine(id, R, p) || clay) + no, 0]; });
      if (r) return r;
    } catch (e) { console.error("Today: " + e.message); }
    return [(bigBox(id, p) || careLine(id, null, p) || clay) + (!l && !asof && (missed || navigator.onLine === false) ? unseen() : ""), 0];
  }
  // the card's block: open with today's numbers while Today is on, else one line that turns them on for this card.
  // box.top stands at the card's head: what is said of the water while the box isn't open. band: the season's line ("Usual for
  // Dec 16–31: good"), which is no answer for a day of high water: then it has no colour
  const open = new Map();
  function fill(box) {
    const o = open.get(box);
    if (!o || !box.isConnected) { open.delete(box); return; }
    let full = false, red = 0;
    if (on || o.want) {
      // (a sum that fails must not take the warning with it)
      try { box.innerHTML = html(o.p, o.id, o.s); full = !!box.querySelector(".td-h"); red = full ? (waterWarn(rate(o.id), o.p) || [0])[0] : 0; }
      catch (e) { console.error("Today: " + e.message); full = false; box.innerHTML = `<div class="td-load">Today's numbers couldn't be worked out here. Look before you wade.</div>`; }
      box.className = "sh-now td-box";
      if (full && o.band && o.band.parentNode === box.parentNode && o.band.compareDocumentPosition(box) & 4) o.band.before(box);        // today's before the season's
    }
    else {
      box.className = "td-ask"; box.innerHTML = `<button type="button">How is it today? ›</button>`;
      box.querySelector("button").onclick = async () => { o.want = 1; state = "busy"; fill(box); try { await load(); } catch (e) { /* html() says so */ } state = ""; fill(box); grew(); };
    }
    const head = full ? ["", red] : headBox(o.id, o.p);
    box.top.innerHTML = head[0];
    if (full) box.top.append(...box.querySelectorAll(":scope > .td-warn, :scope > .td-quiet"));       // (a warning stays at the card's head, over its answers)
    box.dispatchEvent(new CustomEvent("water-high", {detail: !!head[1]}));
    if (o.band) o.band.className = head[1] ? "sh-now" : o.tone;
    if (!full && !o.seen) { o.seen = 1; if (!glanceOf()) setTimeout(() => look().then(() => { if (box.isConnected && !box.querySelector(".td-h")) { fill(box); grew(); } }), 200); }
  }
  const grew = () => document.dispatchEvent(new CustomEvent("popup-grow"));
  const refill = () => { [...open.keys()].forEach(fill); grew(); };
  function card(p, id, stocked, band) {
    const box = document.createElement("div");
    box.top = document.createElement("div");
    open.set(box, {p, id, s: stocked, band, tone: band ? band.className : ""});
    requestAnimationFrame(() => fill(box));
    box.className = "td-ask";
    return box;
  }
  // the colour key's lines while Today is on
  // (shut: the map has creeks on land closed to the public, which get no color of today's)
  function key(shut) {
    if (state === "busy") return "Getting today's water and weather…";
    if (!L) return `${asof ? "Today's numbers couldn't be loaded." : noLive()} <a href="#" class="td-again">Try again</a>`;
    const S = L.S, n = L.rows.length, m = L.wrows.length;
    const dots = L.none && L.none.size ? `<div class="td-kn"><i></i><span>Not known today. ${DAM}${[...L.none].some(i => { const R = rate(i); return R && R.unk === 2; }) ? " Or the river was high at its last reading." : ""}</span></div>` : "";
    const reds = L.high && L.high.size ? `<div class="td-kn td-kh"><i></i><span>Too high ${asof ? "that day" : "today"}, by the gauge on the river. Wading is dangerous there, so it gets at most ${CAP}% of its score.</span></div>` : "";
    const got = [n ? `${n} stream gauges` : "", m ? `${m} water thermometers` : "", S.wx ? "the weather" : ""].filter(Boolean);
    return (got.length ? `The score × how each creek fishes ${asof ? "that day" : "today"}: its flow against its own usual for the date, its water temperature, sun and mud. From ${got.join(", ")}${asof ? "" : ", " + clock(S.t)}.` +
        (n ? " Most creeks are estimates from nearby gauges; the card says which." : ` <b>${asof ? "No stream gauge numbers came." : noLive()} So high or low water doesn't show.</b>`) : `${asof ? "No live numbers came." : noLive()} ${usualFor()}`) +
      (S.err.length && got.length ? ` <b>Missing: ${esc(S.err.join(", "))}.</b>` : "") + (S.corps ? ` USGS doesn't answer: ${S.kept ? "newer numbers only" : "these gauges are"} from the Army Corps of Engineers.` : S.kept ? " No newer numbers came." : "") +
      ` Gray = under 15${shut ? ", or closed to the public" : ""}. <a href="#" class="td-again">Update</a>${reds}${dots}<div>${whose()} · Weather: <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a>, CC BY 4.0</div>`;
  }
  // the colours' value for the map (map3d.html): the reach's own rating x the score where it has been worked out, else (the
  // small zoomed-out lines) this half-month's calendar value x its drainage's mean change
  // (-1: nothing is known of today there)
  const expr = (score, now, k) => { if (!X) return -1; const m = L && L.byDrain && L.byDrain.length ? ["match", ["get", "d"], ...L.byDrain.flat(), 1] : 1;
    return ["min", 100, ["case", ["==", ["feature-state", "td"], -1], -1, ["!=", ["feature-state", "td"], null], k === "s" ? ["*", now, ["number", ["feature-state", "tr"], 1]] : ["*", score, ["number", ["feature-state", "td"], 0]], small(), -1, ["*", now, m]]]; };
  // the zoomed-out lines of the water below dams: they have no number of their own, so they are known by all they carry
  // (todaylive.small_lines); all of them until today's numbers are on the map
  // (a map whose tiles name such a line's gauges in a field of its own, w: by that field alone (tiles.dam_groups); by all it carries only
  // what those groups don't hold)
  let groups = null;
  const small = () => { const D = X && X.D.lo, no = i => !L || !L.none || L.none.has(i);
    if (!groups && X) { const has = new Set(), g = (((window.MAP3D || {}).tiles || {}).lod || []).map(t => { let v = 0; return t.split(",").map(d => { has.add(v += parseInt(d, 36)); return v; }); }); groups = {g, has}; }
    const W = groups ? groups.g.map((q, n) => q.some(no) ? n + 1 : 0).filter(Boolean) : [], K = D ? D.v.filter(([, q]) => q.some(i => !groups.has.has(i) && no(i))).map(v => v[0]) : [];
    const byW = ["in", ["number", ["get", "w"], 0], ["literal", W]], byAll = K.length ? ["in", ["concat", ...D.k.flatMap((k, n) => [n ? "|" : "", ["to-string", ["get", k]]])], ["literal", K]] : false;
    return !W.length ? byAll : byAll ? ["any", byW, byAll] : byW; };
  // ... as true or false, for the look of "not known today" (map3d.html)
  const none = () => !X ? true : ["any", ["==", ["feature-state", "td"], -1], ["all", ["==", ["feature-state", "td"], null], small()]];

  // a reach's score today for the creek list: the score times how it fishes today, as the card's own sum. null: Today is off,
  // its numbers aren't on the map yet, or the reach has none. (The list's data has no stocking season, so it isn't in it.)
  // -1: nothing is known of today there: no place in the list
  const scored = (score, id) => { if (!on || score == null) return null; if (!L || !applied) return state === "failed" || X && X.f[id] % 8 & 4 ? -1 : null; const R = rate(id); return !R ? null : R.unk ? -1 : Math.min(100, score * fishes(R) / 100); };
  // ... too high to fish today: at the end of the list, however it is sorted (map_list.js)
  const high = id => on && !!L && !!applied && (L.high ? L.high.has(+id) : tooHigh(rate(id)));
  // the red line of the map (map3d.html)
  const highX = ["==", ["feature-state", "hi"], 1];

  window.troutToday = {scored, high, highX, HIGHCOL, note, usual: () => !!L && !!bare(), none, DAM, init: (m, cb) => { map = m; done = cb; }, set, again, expr, card, key, on: () => on, day: () => asof, half: () => halfOf(day0()), ready: () => !!cal() && !!window.troutCal,
                       core: {unpack, digest, rate, stand, near, usualRate, bigAt, quietAt, riverOf, waterWarn, tiny, careLine, headBox, look, withL, get PK() { return PK; }, get L() { return L; }, get X() { return X; }, html, tooHigh, fishes}};

  if (typeof document !== "undefined" && !document.getElementById("td-style")) {
    const st = document.createElement("style");
    st.id = "td-style";
    st.textContent = ".td-ask button{font:inherit;font-size:13px;width:100%;text-align:left;border:1px solid #c9ced6;border-radius:8px;background:#fff;color:#1864ab;font-weight:600;padding:9px 11px;margin:6px 0 2px;cursor:pointer}" +
      ".td-box{line-height:1.4}.td-h{display:flex;gap:10px;align-items:center}.td-h>i{flex:none;width:42px;height:38px;border-radius:9px;color:#fff;font:700 15px/38px system-ui,-apple-system,sans-serif;text-align:center}" +
      ".td-h>i.q0{color:#123}.td-h>i.qn{background:#868e96}.td-h>i.qh{background:" + HIGHCOL + "}.td-t{border-collapse:collapse;margin:6px 0 2px;width:100%}.td-t td{padding:4px 0;vertical-align:top;border-top:1px solid #e3e7ec;white-space:normal}.td-t td:first-child{color:#6b7280;width:62px;padding-right:8px}" +
      "#td-note{color:#5c3c00;background:#fff3bf!important;font-weight:600;line-height:1.35}.td-kn{display:flex;gap:7px;margin-top:4px}.td-kn i{flex:none;width:26px;height:6px;margin-top:5px;border-radius:3px;background:radial-gradient(circle,#fff 1.3px,transparent 1.5px) 0 0/6px 6px,#6b7785}.td-kn.td-kh i{height:8px;background:" + HIGHCOL + "}" +
      ".td-src{display:inline-block;font-size:11px;border-radius:9px;padding:0 7px;line-height:17px;margin-top:2px}.td-src.m{background:#d3f9d8;color:#1b5e2a}.td-src.e{background:#fff3bf;color:#6b4e00}.td-src.u{background:#e9ecef;color:#495057}" +
      ".td-warn{margin:7px 0 2px;padding:7px 9px;border-radius:7px;background:#ffe3e3;color:#8f1d1d;font-weight:600}.td-quiet{margin:7px 0 4px;padding:1px 0 1px 9px;border-left:3px solid #adb5bd;color:#495057}.td-dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin:0 4px}.td-f{font-size:11px;margin-top:3px}.td-load{padding:4px 0;color:#495057}";
    document.head.appendChild(st);
  }
})();
