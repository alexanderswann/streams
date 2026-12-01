// A map PDF of the view on the screen, for Avenza Maps or paper (the user, 2026-11-30: "Map PDFs (Avenza/paper)";
// offline-plan.md P6). offline.js loads this file the first time "Map PDF of this view" is tapped in Offline use and
// calls StreamsPDF.open(ctx) (ctx: the map, the area, its label, the site's root, the view's bounds, whether there is a
// connection, a line under the panel for messages).
// The page is one picture, made here on a canvas at 200 dpi:
//   - the base map is USGS topo only (The National Map, public domain), never Esri or OpenTopoMap, whose terms don't
//     allow it. Its tiles come by CORS fetch at the zoom that 200 dpi needs; the service worker answers tiles saved for
//     a view, so a saved view makes its PDF with no connection. A tile that doesn't load is drawn from a coarser one.
//   - on it, as the map draws them: the creeks coloured by fish score (the streams the map shows, with its filters),
//     the known falls, trailheads and parking, a few creek names;
//   - a title, the date, the scale (1:24,000 when the view fits the page, else the next scale that does), scale bars in
//     miles and feet, a north arrow, the corners' coordinates, a legend and the credits.
// The PDF is written here by hand (no library): the picture as a JPEG, and an ISO 32000 geospatial viewport (a GEO
// Measure: the map frame's corners in lat/lon, Web Mercator as the coordinate system), as GDAL's ISO32000 writer does,
// so Avenza Maps and GIS programs place it, and a phone shows where you are on it. It goes out through the share sheet
// where the browser has one (Save to Files, Open in Avenza Maps, Print), else as a download.
window.StreamsPDF = (function () {
  "use strict";
  const TOPO = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}";
  const DPI = 200, MAXZ = 16, R = 6378137, TAU = 2 * Math.PI;
  const PAGES = {letter: ["Letter", 8.5, 11], tabloid: ["Tabloid", 11, 17]};          // inches, portrait
  const SCALES = [24000, 25000, 30000, 40000, 50000, 62500, 75000, 100000, 125000, 150000, 200000, 250000];
  const M = {top: 0.35, head: 0.85, foot: 1.18, bottom: 0.3, side: 0.4};               // the page's margins, inches
  // the map's own colours (map3d.html): fish score ramp, line widths by order (here at 200 dpi), points
  const LOW = 15, LOWCOL = "#8d9aa8", RAMP = ["#3fb0a8", "#2a93c4", "#2a6fc0", "#3a4fb0", "#4b2f9c", "#3a1670"];
  const WIDTH = [0, 2.2, 2.8, 3.8, 5.0, 6.4, 8.0, 9.5];
  const FONT = "system-ui, -apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif";
  // the Web Mercator system as GDAL's ISO32000 writer names it (EPSG 3857)
  const WKT = 'PROJCS["WGS_1984_Web_Mercator_Auxiliary_Sphere",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID' +
    '["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION' +
    '["Mercator_Auxiliary_Sphere"],PARAMETER["False_Easting",0.0],PARAMETER["False_Northing",0.0],PARAMETER' +
    '["Central_Meridian",0.0],PARAMETER["Standard_Parallel_1",0.0],PARAMETER["Auxiliary_Sphere_Type",0.0],UNIT["Meter",1.0]]';

  const mx = lon => R * lon * Math.PI / 180;
  const my = lat => R * Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
  const fsColor = v => v == null || !(v >= LOW) ? LOWCOL : RAMP[Math.min(RAMP.length - 1, Math.floor((v - LOW) / ((100 - LOW) / RAMP.length)))];
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const plain = h => { const d = document.createElement("div"); d.innerHTML = h || ""; return d.textContent.replace(/\s+/g, " ").trim(); };
  const MB = b => b >= 9.95e6 ? Math.round(b / 1e6) + " MB" : (b / 1e6).toFixed(1) + " MB";
  const today = () => new Date().toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"});

  // ---- the layout: page, orientation, scale and map frame for a view ----
  // b: [[s, w], [n, e]]; returns null when the view is too big for a useful sheet (past 1:250,000)
  function layout(b, size) {
    const [s, w] = b[0], [n, e] = b[1];
    const x0 = mx(w), x1 = mx(e), y0 = my(s), y1 = my(n), k = Math.cos((s + n) / 2 * Math.PI / 180);
    const gw = (x1 - x0) * k, gh = (y1 - y0) * k;                    // ground metres across and down the view
    const [name, pw0, ph0] = PAGES[size] || PAGES.letter, land = gw > gh * 1.15;
    const pw = land ? ph0 : pw0, ph = land ? pw0 : ph0;
    const aw = pw - 2 * M.side, ah = ph - M.top - M.head - M.foot - M.bottom;
    const fit = Math.max(gw / (aw * 0.0254), gh / (ah * 0.0254));
    const scale = SCALES.find(v => v >= fit);
    if (!scale) return null;
    const fw = gw / scale / 0.0254, fh = gh / scale / 0.0254;          // the map frame, inches
    return {name, land, pw, ph, scale, fw, fh, fx: (pw - fw) / 2, fy: M.top + M.head, x0, x1, y0, y1, s, w, n, e, k};
  }

  // ---- tiles ----
  const tileUrl = (z, x, y) => TOPO.replace("{z}", z).replace("{x}", x).replace("{y}", y);
  async function getTile(z, x, y, cache) {
    const key = z + "/" + x + "/" + y;
    if (!cache.has(key)) cache.set(key, (async () => {
      const r = await fetch(tileUrl(z, x, y), {mode: "cors"});
      if (!r.ok) throw new Error(r.status);
      return createImageBitmap(await r.blob());
    })().catch(() => null));
    return cache.get(key);
  }
  async function pool(items, n, fn) {
    let i = 0;
    await Promise.all(Array.from({length: Math.min(n, items.length)}, async () => {
      while (i < items.length) { const it = items[i++]; await fn(it); }
    }));
  }

  // ---- drawing ----
  async function drawBase(g, L, P, progress) {
    const fwpx = L.fw * DPI, mpp = (L.x1 - L.x0) / fwpx;                 // Mercator metres per pixel
    const z = Math.max(8, Math.min(MAXZ, Math.ceil(Math.log2(TAU * R / 256 / mpp))));
    const T = TAU * R / 2 ** z, tx = v => Math.floor((v + Math.PI * R) / T), ty = v => Math.floor((Math.PI * R - v) / T);
    const list = [];
    for (let x = tx(L.x0); x <= tx(L.x1 - 1e-6); x++) for (let y = ty(L.y1); y <= ty(L.y0 + 1e-6); y++) list.push([x, y]);
    const cache = new Map(), sc = fwpx / (L.x1 - L.x0);
    // a tile's place on the page, its edges on whole pixels so that neighbours meet without a hairline between them
    const at = (x, y, zz) => { const t = TAU * R / 2 ** zz;
      const l = Math.round(P.fx + (-Math.PI * R + x * t - L.x0) * sc), r = Math.round(P.fx + (-Math.PI * R + (x + 1) * t - L.x0) * sc);
      const tp = Math.round(P.fy + (L.y1 - (Math.PI * R - y * t)) * sc), bt = Math.round(P.fy + (L.y1 - (Math.PI * R - (y + 1) * t)) * sc);
      return [l, tp, r - l, bt - tp]; };
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
    let done = 0, coarse = 0, missing = 0;
    await pool(list, 6, async ([x, y]) => {
      const img = await getTile(z, x, y, cache), [px, py, tw, th] = at(x, y, z);
      if (img) { g.drawImage(img, px, py, tw, th); img.close(); cache.delete(z + "/" + x + "/" + y); }   // drawn once
      else {                                                         // a coarser tile, the part of it that covers this one
        let ok = false;
        for (let up = 1; up <= 3 && !ok; up++) {
          const zz = z - up, f = 2 ** up, pimg = await getTile(zz, x >> up, y >> up, cache);
          if (!pimg) continue;
          const part = pimg.width / f, sx = (x % f) * part, sy = (y % f) * part;
          g.drawImage(pimg, sx, sy, part, part, px, py, tw, th);
          ok = true; coarse++;
        }
        if (!ok) missing++;
      }
      progress(++done, list.length);
    });
    return {z, tiles: list.length, coarse, missing};
  }

  // the map's own features in the view: the streams it draws (its filters and layers as they are), and the falls,
  // trailheads and parking (from its vector tiles, shown or not)
  function features(map) {
    const streams = map.getLayer("streams") && map.getLayoutProperty("streams", "visibility") !== "none"
      ? map.queryRenderedFeatures({layers: ["streams"]}) : [];
    const src = sl => { try { return map.querySourceFeatures("vt", {sourceLayer: sl}); } catch (e) { return []; } };
    const pts = sl => src(sl).filter(f => f.geometry && f.geometry.type === "Point");
    const seen = new Set(), uniq = f => { const k = f.geometry.coordinates.map(v => v.toFixed(5)).join(","); if (seen.has(k)) return false; seen.add(k); return true; };
    return {streams: streams.filter(f => !(f.properties || {}).lk),
            falls: pts("falls").filter(uniq),
            pois: pts("parking").filter(f => /^(parking|trailhead)$/.test((f.properties || {}).k || "")).filter(uniq)};
  }
  const lines = g => !g ? [] : g.type === "LineString" ? [g.coordinates] : g.type === "MultiLineString" ? g.coordinates : [];

  function drawStreams(g, L, P, fs) {
    const sc = L.fw * DPI / (L.x1 - L.x0), X = lon => P.fx + (mx(lon) - L.x0) * sc, Y = lat => P.fy + (L.y1 - my(lat)) * sc;
    const order = f => Math.max(1, Math.min(7, +(f.properties.o || 1)));
    const sorted = fs.slice().sort((a, b) => order(a) - order(b));
    g.lineCap = "round"; g.lineJoin = "round";
    for (const pass of ["casing", "line"]) for (const f of sorted) {
      const o = order(f);
      if (pass === "casing" && o < 3) continue;
      g.strokeStyle = pass === "casing" ? "rgba(255,255,255,0.85)" : fsColor(+f.properties.fs);
      g.lineWidth = WIDTH[o] + (pass === "casing" ? 3 : 0);
      for (const c of lines(f.geometry)) {
        if (c.length < 2) continue;
        g.beginPath(); g.moveTo(X(c[0][0]), Y(c[0][1]));
        for (let i = 1; i < c.length; i++) g.lineTo(X(c[i][0]), Y(c[i][1]));
        g.stroke();
      }
    }
    return {X, Y};
  }

  function drawPoints(g, XY, F) {
    const dot = (x, y, r, fill, stroke, w) => { g.beginPath(); g.arc(x, y, r, 0, TAU); g.fillStyle = fill; g.fill(); g.lineWidth = w; g.strokeStyle = stroke; g.stroke(); };
    for (const f of F.pois) {
      const [lon, lat] = f.geometry.coordinates, x = XY.X(lon), y = XY.Y(lat), p = f.properties || {};
      if (p.k === "parking") {
        dot(x, y, 11, "#1c7ed6", "#fff", 2.5);
        g.fillStyle = "#fff"; g.font = `700 15px ${FONT}`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText("P", x, y + 1);
      } else dot(x, y, 10, /closed/i.test(p.st || "") ? "#868e96" : "#2b8a3e", "#fff", 2.5);
    }
    for (const f of F.falls) {
      const [lon, lat] = f.geometry.coordinates;
      dot(XY.X(lon), XY.Y(lat), 8, "#74c0fc", "#0b3d91", 3);
    }
  }

  // a few creek names: the named creeks with the most length in the frame, each once, where they don't collide
  function drawLabels(g, XY, fs, P, L) {
    const byName = new Map();
    for (const f of fs) {
      const n = (f.properties || {}).n, o = +(f.properties || {}).o || 1;
      if (!n || o < 2) continue;
      for (const c of lines(f.geometry)) {
        let len = 0;
        for (let i = 1; i < c.length; i++) len += Math.hypot(XY.X(c[i][0]) - XY.X(c[i - 1][0]), XY.Y(c[i][1]) - XY.Y(c[i - 1][1]));
        const cur = byName.get(n);
        if (!cur || len > cur.len) byName.set(n, {n, o, len, c, total: (cur ? cur.total : 0) + len});
        else cur.total += len;
      }
    }
    const picks = [...byName.values()].filter(v => v.len > 120).sort((a, b) => b.total - a.total).slice(0, 18);
    const boxes = [], inFrame = (x, y) => x > P.fx + 40 && x < P.fx + L.fw * DPI - 40 && y > P.fy + 30 && y < P.fy + L.fh * DPI - 30;
    g.textAlign = "center"; g.textBaseline = "middle";
    let n = 0;
    for (const v of picks) {
      if (n >= 12) break;
      const c = v.c, i = Math.max(1, Math.floor(c.length / 2)), a = c[i - 1], b = c[i];
      const x = (XY.X(a[0]) + XY.X(b[0])) / 2, y = (XY.Y(a[1]) + XY.Y(b[1])) / 2;
      if (!inFrame(x, y)) continue;
      let ang = Math.atan2(XY.Y(b[1]) - XY.Y(a[1]), XY.X(b[0]) - XY.X(a[0]));
      if (ang > Math.PI / 2) ang -= Math.PI; if (ang < -Math.PI / 2) ang += Math.PI;
      const size = v.o >= 4 ? 25 : 21;
      g.font = `italic 600 ${size}px ${FONT}`;
      const w = g.measureText(v.n).width, h = size * 1.3;
      const cs = Math.abs(Math.cos(ang)), sn = Math.abs(Math.sin(ang)), bw = w * cs + h * sn, bh = w * sn + h * cs;
      const box = [x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2];
      if (boxes.some(q => box[0] < q[2] && box[2] > q[0] && box[1] < q[3] && box[3] > q[1])) continue;
      boxes.push(box); n++;
      g.save(); g.translate(x, y); g.rotate(ang);
      g.lineWidth = 6; g.strokeStyle = "rgba(255,255,255,0.92)"; g.strokeText(v.n, 0, -h * 0.55);
      g.fillStyle = "#0b3d91"; g.fillText(v.n, 0, -h * 0.55);
      g.restore();
    }
    return n;
  }

  // the place the view is in: the drainage with the most creek length in the frame, else the drainage or fork label
  // nearest the middle of the frame
  function place(L, fs, XY) {
    const D = window.MAP3D || {}, c = [(L.s + L.n) / 2, (L.w + L.e) / 2], by = new Map();
    for (const f of fs || []) {
      const d = (f.properties || {}).d;
      if (!d || /unnamed/i.test(d)) continue;
      for (const ln of lines(f.geometry)) for (let i = 1; i < ln.length; i++)
        by.set(d, (by.get(d) || 0) + Math.hypot(XY.X(ln[i][0]) - XY.X(ln[i - 1][0]), XY.Y(ln[i][1]) - XY.Y(ln[i - 1][1])));
    }
    if (by.size) return [...by.entries()].sort((a, b) => b[1] - a[1])[0][0];
    let best = null;
    (D.drains || []).forEach(d => {
      const pts = [[d.name, d.lab]].concat((d.forks || []).map(f => [f.name, f.lab]));
      pts.forEach(([nm, lab]) => {
        if (!nm || !lab || /unnamed/.test(nm)) return;
        const dd = Math.hypot(lab[0] - c[0], (lab[1] - c[1]) * Math.cos(c[0] * Math.PI / 180));
        if (!best || dd < best[0]) best = [dd, nm];
      });
    });
    return best ? best[1] : "";
  }

  function decorate(g, L, P, ctx, info) {
    const W = L.pw * DPI, fw = L.fw * DPI, fh = L.fh * DPI, D = window.MAP3D || {};
    // frame
    g.lineWidth = 3; g.strokeStyle = "#212529"; g.strokeRect(P.fx, P.fy, fw, fh);
    // title, place, scale
    const title = (ctx.label || (D.lbl || {}).title || "Stream map") + (info.place ? ` · near ${info.place}` : "");
    g.fillStyle = "#212529"; g.textAlign = "left"; g.textBaseline = "alphabetic";
    let ts = 40; g.font = `700 ${ts}px ${FONT}`;
    while (g.measureText(title).width > W - 2 * M.side * DPI && ts > 24) { ts -= 2; g.font = `700 ${ts}px ${FONT}`; }
    g.fillText(title, M.side * DPI, (M.top + 0.3) * DPI);
    g.font = `400 24px ${FONT}`; g.fillStyle = "#495057";
    g.fillText(`1:${L.scale.toLocaleString("en-US")} · ${L.name}, printed at 100 % · USGS topo base map · made ${today()} · alexanderswann.github.io/streams`,
      M.side * DPI, (M.top + 0.52) * DPI);
    // the corners' coordinates
    const ll = (v, pos, neg) => Math.abs(v).toFixed(4) + "°" + (v >= 0 ? pos : neg);
    g.font = `500 19px ${FONT}`; g.fillStyle = "#343a40";
    g.textAlign = "left"; g.fillText(`${ll(L.n, "N", "S")} ${ll(L.w, "E", "W")}`, P.fx, P.fy - 8);
    g.textAlign = "right"; g.fillText(`${ll(L.n, "N", "S")} ${ll(L.e, "E", "W")}`, P.fx + fw, P.fy - 8);
    g.textBaseline = "top";
    g.textAlign = "left"; g.fillText(`${ll(L.s, "N", "S")} ${ll(L.w, "E", "W")}`, P.fx, P.fy + fh + 6);
    g.textAlign = "right"; g.fillText(`${ll(L.s, "N", "S")} ${ll(L.e, "E", "W")}`, P.fx + fw, P.fy + fh + 6);
    // north arrow, top right inside the frame
    const ax = P.fx + fw - 46, ay = P.fy + 30;
    g.fillStyle = "rgba(255,255,255,0.88)"; g.fillRect(ax - 26, ay - 8, 52, 92);
    g.fillStyle = "#212529"; g.beginPath(); g.moveTo(ax, ay); g.lineTo(ax + 15, ay + 48); g.lineTo(ax, ay + 38); g.lineTo(ax - 15, ay + 48); g.closePath(); g.fill();
    g.font = `700 24px ${FONT}`; g.textAlign = "center"; g.textBaseline = "top"; g.fillText("N", ax, ay + 52);
    // footer: legend, scale bars, credits
    const fy = P.fy + fh + 40;
    g.textBaseline = "middle"; g.textAlign = "left"; g.font = `600 20px ${FONT}`; g.fillStyle = "#212529";
    let x = M.side * DPI;
    g.fillText("Fish score", x, fy); x += g.measureText("Fish score").width + 14;
    const steps = [[LOWCOL, "<15"]].concat(RAMP.map((c, i) => [c, i === RAMP.length - 1 ? "high" : ""]));
    steps.forEach(([c, t], i) => { g.fillStyle = c; g.fillRect(x, fy - 7, 34, 14); x += 36;
      if (i === 0 || i === steps.length - 1) { g.fillStyle = "#495057"; g.font = `400 18px ${FONT}`; g.fillText(t, x + 2, fy); x += g.measureText(t).width + 10; } });
    x += 18;
    const sym = (draw, t) => { draw(x + 10, fy); g.fillStyle = "#212529"; g.font = `400 19px ${FONT}`; g.fillText(t, x + 26, fy); x += 26 + g.measureText(t).width + 22; };
    const dot = (fill, stroke, w, r) => (cx, cy) => { g.beginPath(); g.arc(cx, cy, r, 0, TAU); g.fillStyle = fill; g.fill(); g.lineWidth = w; g.strokeStyle = stroke; g.stroke(); };
    sym(dot("#74c0fc", "#0b3d91", 3, 8), "waterfall");
    sym(dot("#2b8a3e", "#fff", 2.5, 10), "trailhead");
    sym((cx, cy) => { dot("#1c7ed6", "#fff", 2.5, 11)(cx, cy); g.fillStyle = "#fff"; g.font = `700 15px ${FONT}`; g.textAlign = "center"; g.fillText("P", cx, cy + 1); g.textAlign = "left"; }, "parking");
    // scale bars: miles and feet, at this scale
    const inPerM = 1 / 0.0254 / L.scale, by = fy + 46;
    const bar = (len, unitM, labels, y) => {
      const px = len * unitM * inPerM * DPI, x0 = M.side * DPI;
      g.lineWidth = 2; g.strokeStyle = "#212529";
      for (let i = 0; i < 4; i++) { g.fillStyle = i % 2 ? "#fff" : "#212529"; g.fillRect(x0 + px * i / 4, y, px / 4, 10); }
      g.strokeRect(x0, y, px, 10);
      g.fillStyle = "#212529"; g.font = `400 18px ${FONT}`; g.textBaseline = "top";
      labels.forEach(([v, t]) => { g.textAlign = "center"; g.fillText(t, x0 + px * v, y + 14); });
      g.textBaseline = "middle";
    };
    const mi = [0.25, 0.5, 1, 2, 5, 10].find(v => v * 1609.344 * inPerM >= 1.4) || 10;
    bar(mi, 1609.344, [[0, "0"], [0.5, String(mi / 2)], [1, mi + " mi"]], by);
    const ft = [500, 1000, 2000, 5000, 10000, 20000].find(v => v * 0.3048 * inPerM >= 1.2) || 20000;
    bar(ft, 0.3048, [[0, "0"], [0.5, (ft / 2).toLocaleString("en-US")], [1, ft.toLocaleString("en-US") + " ft"]], by + 44);
    // credits, two lines at most, on the right of the bars
    const cx = (M.side + 3.1) * DPI, cw = W - cx - M.side * DPI;
    const credit = `Base map: USGS The National Map (USGS Topo, public domain). Streams: USGS NHD and 3DEP, fish scores by Stream maps. ` +
      `${plain((D.lbl || {}).credits).replace(/^Data sources ·\s*/, "")}. Roads, trails, parking © OpenStreetMap contributors (ODbL). ` +
      `All sources and their terms: alexanderswann.github.io/streams/credits.html`;
    // every credit is printed whole: the type gets smaller until all of it fits above the bottom margin
    const room = L.ph * DPI - M.bottom * DPI - (by - 6) - 4, wrap = size => {
      g.font = `400 ${size}px ${FONT}`;
      const rows = [];
      let line = "";
      for (const wd of credit.split(" ")) { const t = line ? line + " " + wd : wd; if (g.measureText(t).width > cw && line) { rows.push(line); line = wd; } else line = t; }
      if (line) rows.push(line);
      return rows;
    };
    let fsz = 16, rows = wrap(fsz);
    while ((rows.length + 1) * fsz * 1.25 > room && fsz > 10) rows = wrap(--fsz);
    g.fillStyle = "#495057"; g.textAlign = "left"; g.textBaseline = "top";
    rows.forEach((r, i) => g.fillText(r, cx, by - 6 + i * fsz * 1.25));
    g.font = `400 ${fsz}px ${FONT}`; g.fillStyle = "#6b7280";
    g.fillText("Georeferenced (ISO 32000): Avenza Maps shows your position on it with no signal. Not for navigation alone.",
      cx, by - 6 + rows.length * fsz * 1.25 + 4);
    return {creditRows: rows.length, creditSize: fsz};
  }

  // ---- the PDF, by hand: one page, the picture as a JPEG, a geospatial viewport over the map frame ----
  function pdfBytes(jpeg, imgW, imgH, L, P, title) {
    const W = L.pw * 72, H = L.ph * 72, k = 72 / DPI;
    const x0 = P.fx * k, x1 = (P.fx + L.fw * DPI) * k, y1 = H - P.fy * k, y0 = H - (P.fy + L.fh * DPI) * k;
    const num = v => (Math.round(v * 1e4) / 1e4).toString(), deg = v => v.toFixed(9);
    const pstr = s => "(" + String(s).replace(/[\\()]/g, c => "\\" + c).replace(/[^\x20-\x7e]/g, "?") + ")";
    const d = new Date(), pad = v => String(v).padStart(2, "0");
    const when = `D:${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}${pad(d.getUTCSeconds())}Z`;
    const content = `q ${num(W)} 0 0 ${num(H)} 0 0 cm /Im0 Do Q\n`;
    const objs = [
      `<< /Type /Catalog /Pages 2 0 R >>`,
      `<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>`,
      `<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 ${num(W)} ${num(H)} ] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R /VP [ 6 0 R ] >>`,
      null,                                                           // 4: the picture (stream, written below)
      `<< /Length ${content.length} >>\nstream\n${content}endstream`,
      `<< /Type /Viewport /Name (Map) /BBox [ ${num(x0)} ${num(y0)} ${num(x1)} ${num(y1)} ] /Measure 7 0 R >>`,
      `<< /Type /Measure /Subtype /GEO /Bounds [ 0 1 0 0 1 0 1 1 ] /LPTS [ 0 1 0 0 1 0 1 1 ] ` +
        `/GPTS [ ${deg(L.n)} ${deg(L.w)} ${deg(L.s)} ${deg(L.w)} ${deg(L.s)} ${deg(L.e)} ${deg(L.n)} ${deg(L.e)} ] /GCS 8 0 R >>`,
      `<< /Type /PROJCS /EPSG 3857 /WKT ${pstr(WKT)} >>`,
      `<< /Title ${pstr(title)} /Producer (Stream maps, mappdf.js) /CreationDate (${when}) >>`,
    ];
    const enc = s => { const b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i) & 255; return b; };
    const parts = [], offs = [];
    let pos = 0;
    const push = b => { parts.push(b); pos += b.length; };
    push(enc("%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"));
    objs.forEach((o, i) => {
      offs.push(pos);
      if (o === null) {
        push(enc(`${i + 1} 0 obj\n<< /Type /XObject /Subtype /Image /Width ${imgW} /Height ${imgH} /ColorSpace /DeviceRGB ` +
                 `/BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`));
        push(jpeg); push(enc("\nendstream\nendobj\n"));
      } else push(enc(`${i + 1} 0 obj\n${o}\nendobj\n`));
    });
    const xref = pos;
    push(enc(`xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offs.map(o => String(o).padStart(10, "0") + " 00000 n \n").join("") +
             `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R /Info 9 0 R >>\nstartxref\n${xref}\n%%EOF\n`));
    return new Blob(parts, {type: "application/pdf"});
  }

  // ---- making one ----
  async function make(ctx, size, progress) {
    const b = ctx.bounds && ctx.bounds();
    if (!b) throw new Error("no view");
    const L = layout(b, size);
    if (!L) throw new Error("too big");
    const cv = document.createElement("canvas");
    cv.width = Math.round(L.pw * DPI); cv.height = Math.round(L.ph * DPI);
    const g = cv.getContext("2d");
    g.fillStyle = "#fff"; g.fillRect(0, 0, cv.width, cv.height);
    const P = {fx: Math.round(L.fx * DPI), fy: Math.round(L.fy * DPI)};
    g.save(); g.beginPath(); g.rect(P.fx, P.fy, L.fw * DPI, L.fh * DPI); g.clip();
    const base = await drawBase(g, L, P, (d, n) => progress(`Loading the topo base map: ${d} of ${n} tiles…`));
    progress("Drawing the creeks…");
    const F = features(ctx.map);
    const XY = drawStreams(g, L, P, F.streams);
    drawPoints(g, XY, F);
    const labels = drawLabels(g, XY, F.streams, P, L);
    g.restore();
    const info = {place: place(L, F.streams, XY)};
    const deco = decorate(g, L, P, ctx, info);
    progress("Writing the PDF…");
    const jpg = await new Promise((ok, no) => cv.toBlob(x => x ? ok(x) : no(new Error("canvas")), "image/jpeg", 0.86));
    const jpeg = new Uint8Array(await jpg.arrayBuffer());
    const title = (ctx.label || "Stream map") + (info.place ? " near " + info.place : "") + ` 1:${L.scale}`;
    const blob = pdfBytes(jpeg, cv.width, cv.height, L, P, title);
    cv.width = cv.height = 1;                                            // let the phone have its memory back
    const name = [ctx.area || "map", (info.place || "view").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, ""),
                  (d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`)(new Date())].join("_") + ".pdf";
    return {blob, name, layout: L, base, streams: F.streams.length, falls: F.falls.length, pois: F.pois.length, labels, credits: deco,
            frame: {x0: P.fx, y0: P.fy, w: Math.round(L.fw * DPI), h: Math.round(L.fh * DPI)}, page: [Math.round(L.pw * DPI), Math.round(L.ph * DPI)]};
  }

  // ---- the sheet ----
  const CSS = `.spdf{position:fixed;inset:0;z-index:100;background:rgba(0,0,0,.35);display:flex;align-items:flex-end;justify-content:center;
font:14px/1.4 system-ui,-apple-system,sans-serif;color:#212529}
.spdf .sp{background:#fff;width:100%;max-width:460px;border-radius:14px 14px 0 0;padding:14px 16px calc(16px + env(safe-area-inset-bottom));
box-shadow:0 -2px 16px rgba(0,0,0,.25);max-height:90vh;overflow:auto}
.spdf .sh{display:flex;justify-content:space-between;align-items:center;font-weight:700;font-size:16px;margin-bottom:8px}
.spdf .sx{border:0;background:#f1f3f5;border-radius:50%;width:36px;height:36px;font-size:20px;line-height:36px;cursor:pointer}
.spdf .seg{display:flex;gap:6px;margin:6px 0 4px}.spdf .seg button{flex:1;min-height:44px;border:1px solid #ced4da;border-radius:8px;
background:#fff;font:inherit;cursor:pointer}.spdf .seg button.on{background:#1864ab;border-color:#1864ab;color:#fff;font-weight:600}
.spdf .sd{color:#495057;font-size:13px;margin:4px 0 10px}.spdf .sgo{width:100%;min-height:48px;border:0;border-radius:10px;background:#1864ab;
color:#fff;font:600 15px system-ui,-apple-system,sans-serif;cursor:pointer}.spdf .sgo:disabled{background:#adb5bd}
.spdf .sm{font-size:13px;color:#495057;margin-top:8px;min-height:18px}.spdf .sm.err{color:#a61e4d}.spdf .sm.ok{color:#2b8a3e}
.spdf .sn{font-size:12px;color:#6b7280;margin-top:10px}`;
  let last = null;
  function open(ctx) {
    if (!document.getElementById("spdf-css")) { const s = document.createElement("style"); s.id = "spdf-css"; s.textContent = CSS; document.head.appendChild(s); }
    const old = document.querySelector(".spdf"); if (old) old.remove();
    const el = document.createElement("div");
    el.className = "spdf";
    el.innerHTML = `<div class="sp" role="dialog" aria-label="Map PDF of this view"><div class="sh">Map PDF of this view
      <button class="sx" aria-label="Close">×</button></div>
      <div class="seg"><button data-size="letter" class="on">Letter</button><button data-size="tabloid">Tabloid</button></div>
      <div class="sd"></div><button class="sgo">Make the PDF</button><div class="sm"></div>
      <div class="sn">USGS topo with the creeks coloured by fish score, falls, trailheads and parking, at a printed scale. Avenza Maps
      shows where you are on it with no signal (importing your own maps needs Avenza's Plus plan); or print it at 100 %.</div></div>`;
    document.body.appendChild(el);
    const $ = s => el.querySelector(s);
    let size = "letter", busy = false;
    const say = (t, cls) => { $(".sm").className = "sm" + (cls ? " " + cls : ""); $(".sm").textContent = t || ""; };
    const show = () => {
      const b = ctx.bounds && ctx.bounds();
      if (!b) { $(".sd").textContent = "Open the 2D map to make a PDF of a view (the 3D map's tilted view has no page)."; $(".sgo").disabled = true; return; }
      const L = layout(b, size);
      if (!L) { $(".sd").textContent = "The view is too big for a useful sheet: zoom in."; $(".sgo").disabled = true; return; }
      $(".sd").textContent = `1:${L.scale.toLocaleString("en-US")} · ${L.land ? "landscape" : "portrait"} · map ${L.fw.toFixed(1)} × ${L.fh.toFixed(1)} in` +
        (ctx.online && !ctx.online() ? " · no connection: the topo saved for this view is used" : "");
      $(".sgo").disabled = busy;
    };
    el.addEventListener("click", async e => {
      if (e.target === el || e.target.closest(".sx")) { if (!busy) el.remove(); return; }
      const sz = e.target.closest("[data-size]");
      if (sz && !busy) { size = sz.dataset.size; el.querySelectorAll("[data-size]").forEach(x => x.classList.toggle("on", x === sz)); show(); return; }
      if (!e.target.closest(".sgo") || busy) return;
      busy = true; $(".sgo").disabled = true; say("Starting…");
      try {
        const r = await make(ctx, size, t => say(t));
        last = r;
        api.last = r;
        const msg = `${r.name} · ${MB(r.blob.size)}` + (r.base.missing ? ` · ${r.base.missing} base map tiles missing (no connection there)` : "");
        const file = typeof File === "function" ? new File([r.blob], r.name, {type: "application/pdf"}) : null;
        if (file && navigator.canShare && navigator.canShare({files: [file]})) {
          say("Ready: " + msg, "ok");
          try { await navigator.share({files: [file], title: r.name}); } catch (err) { /* the user closed the share sheet */ }
        } else {
          const a = document.createElement("a"), url = URL.createObjectURL(r.blob);
          a.href = url; a.download = r.name; document.body.appendChild(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 60000);
          say("Saved: " + msg, "ok");
        }
        if (ctx.note) ctx.note(`Map PDF made: ${msg}`, "ook");
      } catch (err) {
        say(err && err.message === "too big" ? "The view is too big for a useful sheet: zoom in." : "That didn't work: " + (err && err.message || err), "err");
      } finally { busy = false; show(); }
    });
    show();
  }
  const api = {open, layout, last: null, version: 1};
  return api;
})();
