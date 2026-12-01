// The maps' vector tiles (the user, 2026-11-30: one map for a 3-3.5-hour drive from Lexington that opens on a phone as
// fast as today's, and "Move all maps to tiles"). tiles.py writes, beside each map's pages:
//   map.pmtiles     the drawn layers as vector tiles: only what is on the screen is fetched (HTTP range requests,
//                   through the pmtiles library, lib/pmtiles-4.3.0), at the detail its zoom needs;
//   detail.pmtiles  what only a popup reads, one small piece per tap;
//   map3d_core.js   the rest of MAP3D (labels, the drainage list, gauges and the small layers), loaded at the start;
//   index.js        a per-reach table the filters and Similar streams count miles on, loaded after the first view.
// The map page's own code is kept: StreamsTiles.attach(map, D), right after the map is made, makes the sources it adds
// for the tiled layers (D.tiles.layers; the page names each source as its data key, and the parking's "pois") into one
// vector source "vt", each of their style layers reading its own source-layer; feature states, rendered-feature
// queries, filters and paint properties are translated to match:
//   - the numbers the tiles keep as whole numbers (D.tiles.scale: drainage x 100, flow x 100, gradient x 10) are divided
//     back, in the style's expressions on the streams and in the properties a query returns, so they are the data's
//     own values; x, y come from xi, yi (1e-5 degrees); the stream order is held to 1-7, as the page did;
//   - a query answers with the page's own source name ("streams", "pois") and those properties.
// full(layer, p, id) gives a feature's whole record for its popup (async: its tile's properties and its detail record,
// which together are the data's own); route(lake, i) the approach route of a reach whose record is loaded
// (map_routes.js); index() the per-reach table, as pseudo-features {properties, mi}; layerOf(styleLayerId) the tile
// layer a style layer reads; archive(name) another tile file's pmtiles:// url (the land layer's).
window.StreamsTiles = (function () {
  "use strict";
  let D = null, map = null, DP = null, base = null, Z = 12, SCALE = {}, proto = null;
  const recs = new Map(), chunks = new Map(), SL = {}, REV = {};
  // ["get", k] -> ["/", ["get", k], scale] for the numbers kept whole
  function fix(e) {
    if (Array.isArray(e)) {
      if (e[0] === "get" && e.length === 2 && typeof e[1] === "string" && SCALE[e[1]]) return ["/", ["get", e[1]], SCALE[e[1]]];
      return e.map(fix);
    }
    if (e && typeof e === "object") return Object.fromEntries(Object.entries(e).map(([k, v]) => [k, fix(v)]));
    return e;
  }
  function props(p, layer) {
    if (layer !== "streams") return p;
    const q = Object.assign({}, p);
    for (const k in SCALE) if (q[k] != null) q[k] = q[k] / SCALE[k];
    if (q.xi != null) { q.x = q.xi / 1e5; q.y = q.yi / 1e5; }
    if (q.o != null) q.o = Math.max(1, Math.min(7, q.o));
    return q;
  }
  function attach(m, data) {
    map = m; D = data;
    const T = D.tiles || {};
    Z = T.detail_z || 12; SCALE = T.scale || {};
    (T.layers || []).forEach(k => { SL[k] = k; REV[k] = k; });
    if (SL.parking) { delete SL.parking; SL.pois = "parking"; REV.parking = "pois"; }   // map3d.html: src("pois", D.parking)
    base = new URL(".", location.href).href;
    proto = new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles", proto.tile);
    proto.add(new pmtiles.PMTiles(base + "map.pmtiles"));
    DP = new pmtiles.PMTiles(base + "detail.pmtiles");
    const addSource = map.addSource.bind(map), addLayer = map.addLayer.bind(map);
    let vt = false;
    map.addSource = function (id, s) {
      if (SL[id] && s && s.type === "geojson") {
        if (!vt) {
          vt = true;
          addSource("vt", {type: "vector", url: "pmtiles://" + base + "map.pmtiles",
            attribution: "USGS NHD · " + ((D.lbl || {}).credits || "TNC Natural Flows · PRISM Group, Oregon State University") +
              " · Roads, trails, parking © <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> " +
              "contributors · USGS National Digital Trails · USFS"});
        }
        return this;
      }
      return addSource(id, s);
    };
    map.addLayer = function (l, before) {
      if (l && typeof l.source === "string" && SL[l.source]) {
        const sl = SL[l.source];
        l = Object.assign({}, l, {source: "vt", "source-layer": sl});
        if (sl === "streams") ["filter", "paint", "layout"].forEach(k => { if (l[k]) l[k] = fix(l[k]); });
      }
      return addLayer(l, before);
    };
    const streamLayer = id => { const L = map.getLayer(id); return !!L && L.sourceLayer === "streams"; };
    [["setFilter", 0], ["setPaintProperty", 1], ["setLayoutProperty", 1]].forEach(([fn, at]) => {
      const o = map[fn].bind(map);
      map[fn] = function (id, ...a) {
        if (streamLayer(id)) a[at] = fix(a[at]);
        return o(id, ...a);
      };
    });
    const tr = f => SL[f.source] ? {source: "vt", sourceLayer: SL[f.source], id: f.id} : f;
    const sfs = map.setFeatureState.bind(map), rfs = map.removeFeatureState.bind(map);
    map.setFeatureState = (f, st) => sfs(tr(f), st);
    map.removeFeatureState = (f, k) => rfs(tr(f), k);
    const getSource = map.getSource.bind(map);
    map.getSource = id => SL[id] ? getSource("vt") : getSource(id);
    const qrf = map.queryRenderedFeatures.bind(map);
    map.queryRenderedFeatures = function (...a) {
      return qrf(...a).map(f => {
        if (f.source !== "vt") return f;
        const lyr = f.sourceLayer;
        return {id: f.id, layer: f.layer, source: REV[lyr] || lyr, sourceLayer: lyr, properties: props(f.properties, lyr),
                get geometry() { return f.geometry; }};
      });
    };
  }
  // another tile file beside the page (land.pmtiles: map_land.js), for a vector source of its own: its pmtiles:// url
  const archive = name => { proto.add(new pmtiles.PMTiles(base + name)); return "pmtiles://" + base + name; };
  const layerOf = id => { const L = map && map.getLayer(id); return L ? L.sourceLayer || null : null; };
  // the detail piece of a zoom-Z tile, fetched once
  function chunk(x, y) {
    const k = x + "/" + y;
    if (!chunks.has(k)) chunks.set(k, DP.getZxy(Z, x, y).then(r => r && r.data
      ? JSON.parse(new TextDecoder().decode(r.data)) : {}).catch(e => { chunks.delete(k); throw e; }));
    return chunks.get(k);
  }
  const tileOf = (lon, lat) => {
    const n = 2 ** Z, r = lat * Math.PI / 180;
    return [Math.floor((lon + 180) / 360 * n), Math.floor((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * n)];
  };
  // a feature's whole record: its tile's properties and its detail (tiles.py: a reach's by the tile of its point x, y;
  // another layer's by its dk, "x/y")
  async function full(layer, p, id) {
    if (layer === "streams" && p.x != null) {
      const [x, y] = tileOf(p.x, p.y), c = await chunk(x, y);
      const r = Object.assign({}, p, (c.s || {})[id] || {});
      recs.set(id, r);
      return r;
    }
    if (p.dk) {
      const [x, y] = p.dk.split("/").map(Number), c = await chunk(x, y);
      return Object.assign({}, p, ((c[layer] || {})[id]) || {});
    }
    return p;
  }
  // Google's encoded polyline (1e-5 degrees) -> [[lat, lon]]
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
  // map_routes.js: a reach's route ({runs: [{k, ll}], text}, as route() there gives) from its loaded record, or null
  function route(lake, i) {
    const id = lake ? ((D.tiles || {}).n0 || 0) + i : i, r = recs.get(id);
    if (!r || !r.rt) return null;
    return {runs: r.rt.runs.map(u => ({k: u.k, ll: dec(u.g)})), text: r.rt.text};
  }
  // index.js (window.STREAMS_INDEX, columns) as pseudo-features {properties, mi}, loaded once
  let idx = null;
  function index() {
    return idx || (idx = StreamsLoad.script("index.js").then(() => {
      const C = window.STREAMS_INDEX, n = C.mi.length, keys = Object.keys(C).filter(k => k !== "mi"), F = new Array(n);
      for (let i = 0; i < n; i++) {
        const p = {};
        keys.forEach(k => { const v = C[k][i]; if (v !== null && v !== "") p[k] = v; });
        F[i] = {properties: p, mi: C.mi[i]};
      }
      return F;
    }));
  }
  return {attach, full, route, index, layerOf, props, archive};
})();
