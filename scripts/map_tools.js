// Tools of the 2D map, on the MapLibre pages since the 2D map moved to MapLibre (the user, 2026-11-30: "Move 2D to
// MapLibre"; until then folium's Leaflet plugins and map_drainages.js did these). 06_map.py inlines this file into
// stream_map_3d.html, and so into stream_map.html, the same page flat. map3d.html calls:
//   mapTools.measure(map)          "Measure" (bottom right): tap points to measure a distance (miles and feet) and,
//                                  from three points, the area they enclose (acres and sq mi), as Leaflet.Measure did;
//                                  while it is on, a tap on the map adds a point instead of opening a popup
//                                  (mapTools.measuring())
//   mapTools.coords(map)           the pointer's latitude and longitude (bottom left), on a computer only (a phone has
//                                  no pointer), as folium's MousePosition did
//   mapTools.pin(map, bounds)      the spot being looked at in the creek profile viewer (profiles.html): a ring with its
//                                  label (× takes it off). The viewer sends it while the mouse is over a profile
//                                  ("hover": the map pans to keep it in view) and when a spot is clicked ("pick": the
//                                  map goes there), over BroadcastChannel and localStorage; its "Show on map" links
//                                  carry it as #lat,lon,zoom,pin,<label>. Spots outside the map's bounds are ignored.
//                                  Returns show(m) for the page's own link handling.
window.mapTools = (function () {
  "use strict";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const R = 6371008.8, FT = 3.28084, MI = 1609.344;
  let on = false;
  // geodesic length (m) of a path of [lon, lat], and the area (m²) of the ring it closes (spherical excess)
  const rad = d => d * Math.PI / 180;
  function length(pts) {
    let s = 0;
    for (let i = 1; i < pts.length; i++) {
      const [a, b] = [pts[i - 1], pts[i]], dl = rad(b[1] - a[1]), dn = rad(b[0] - a[0]);
      const h = Math.sin(dl / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dn / 2) ** 2;
      s += 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
    }
    return s;
  }
  function area(pts) {
    if (pts.length < 3) return 0;
    let s = 0;
    for (let i = 0; i < pts.length; i++) {
      const a = pts[i], b = pts[(i + 1) % pts.length];
      s += rad(b[0] - a[0]) * (2 + Math.sin(rad(a[1])) + Math.sin(rad(b[1])));
    }
    return Math.abs(s * R * R / 2);
  }
  const num = (v, d) => v.toLocaleString("en-US", {maximumFractionDigits: d, minimumFractionDigits: d});
  const dist = m => `${num(m / MI, m / MI >= 10 ? 1 : 2)} mi <span>(${num(m * FT, 0)} ft)</span>`;
  const acres = m2 => `${num(m2 / 4046.8564, m2 / 4046.8564 >= 100 ? 0 : 1)} acres <span>(${num(m2 / 2589988.11, 3)} sq mi)</span>`;

  function measure(map) {
    const pts = [];
    const box = document.createElement("div");
    box.className = "maplibregl-ctrl maplibregl-ctrl-group mt-measure";
    box.innerHTML = `<button type="button" class="mt-go" title="Measure distances and areas">Measure</button>` +
      `<div class="mt-panel" hidden><div class="mt-out">Tap points on the map</div>` +
      `<div class="mt-btns"><button type="button" class="mt-undo">Undo</button><button type="button" class="mt-done">Finish</button></div></div>`;
    const panel = box.querySelector(".mt-panel"), out = box.querySelector(".mt-out");
    const fc = () => ({type: "FeatureCollection", features: [
      ...(pts.length >= 3 ? [{type: "Feature", geometry: {type: "Polygon", coordinates: [[...pts, pts[0]]]}, properties: {}}] : []),
      ...(pts.length >= 2 ? [{type: "Feature", geometry: {type: "LineString", coordinates: pts}, properties: {}}] : []),
      ...pts.map(p => ({type: "Feature", geometry: {type: "Point", coordinates: p}, properties: {}}))]});
    const ensure = () => {
      if (map.getSource("mt")) return;
      map.addSource("mt", {type: "geojson", data: fc()});
      map.addLayer({id: "mt-fill", type: "fill", source: "mt", filter: ["==", ["geometry-type"], "Polygon"],
        paint: {"fill-color": "#e8590c", "fill-opacity": 0.12}});
      map.addLayer({id: "mt-line", type: "line", source: "mt", filter: ["==", ["geometry-type"], "LineString"],
        paint: {"line-color": "#e8590c", "line-width": 3, "line-dasharray": [2, 1.5]}});
      map.addLayer({id: "mt-pt", type: "circle", source: "mt", filter: ["==", ["geometry-type"], "Point"],
        paint: {"circle-radius": 4.5, "circle-color": "#fff", "circle-stroke-color": "#e8590c", "circle-stroke-width": 2}});
    };
    const draw = () => {
      ensure();
      map.getSource("mt").setData(fc());
      out.innerHTML = !pts.length ? "Tap points on the map" : pts.length === 1 ? "Tap the next point" :
        `<div><b>Distance</b> ${dist(length(pts))}</div>` + (pts.length >= 3 ? `<div><b>Area</b> ${acres(area(pts))}</div>` : "");
    };
    const stop = keep => {
      on = false;
      box.classList.remove("on");
      panel.hidden = !keep;
      box.querySelector(".mt-go").textContent = "Measure";
      map.getCanvas().style.cursor = "";
      if (!keep) { pts.length = 0; if (map.getSource("mt")) map.getSource("mt").setData(fc()); }
    };
    box.querySelector(".mt-go").onclick = () => {
      if (on) { stop(false); return; }
      pts.length = 0; on = true; box.classList.add("on"); panel.hidden = false;
      box.querySelector(".mt-go").textContent = "Cancel";
      map.getCanvas().style.cursor = "crosshair";
      draw();
    };
    box.querySelector(".mt-undo").onclick = () => { if (on) { pts.pop(); draw(); } };
    box.querySelector(".mt-done").onclick = () => { if (on) stop(pts.length >= 2); else stop(false); };
    map.on("click", e => { if (on) { pts.push([e.lngLat.lng, e.lngLat.lat]); draw(); } });
    map.addControl({onAdd: () => box, onRemove: () => box.remove()}, "bottom-right");
  }

  function coords(map) {
    if (!window.matchMedia || !matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    const box = document.createElement("div");
    box.className = "maplibregl-ctrl mt-coords";
    box.textContent = " ";
    map.on("mousemove", e => { box.textContent = `${e.lngLat.lat.toFixed(5)}, ${e.lngLat.lng.toFixed(5)}`; });
    map.getCanvas().addEventListener("mouseleave", () => { box.textContent = " "; });
    map.addControl({onAdd: () => box, onRemove: () => box.remove()}, "bottom-left");
  }

  function pin(map, bounds) {
    const el = document.createElement("div");
    el.className = "mt-pin";
    el.innerHTML = `<i></i><div class="mt-pin-tip"><span></span><button type="button" title="Remove this marker" ` +
      `aria-label="Remove this marker">×</button></div>`;
    const mk = new maplibregl.Marker({element: el, anchor: "center"});
    let last = null;
    const inside = (lon, lat) => {
      const [w, s, e, n] = bounds, px = (e - w) * 0.05, py = (n - s) * 0.05;
      return lon >= w - px && lon <= e + px && lat >= s - py && lat <= n + py;
    };
    el.querySelector("button").addEventListener("click", ev => {
      ev.stopPropagation();
      mk.remove();
      const [view, ...rest] = location.hash.slice(1).split("&"), parts = view.split(",");
      if (parts[3] === "pin") history.replaceState(null, "", "#" + [parts.slice(0, 3).join(","), ...rest].join("&"));
    });
    function show(m) {
      if (!m || m.seq === last || !isFinite(m.lat) || !isFinite(m.lon) || !inside(m.lon, m.lat)) return;
      last = m.seq;
      el.querySelector("span").textContent = m.text || "Profile spot";
      mk.setLngLat([m.lon, m.lat]).addTo(map);
      if (m.kind === "pick") map.easeTo({center: [m.lon, m.lat], zoom: Math.max(map.getZoom(), 14), duration: 800});
      else if (!map.getBounds().contains([m.lon, m.lat])) map.panTo([m.lon, m.lat], {duration: 0});
    }
    if ("BroadcastChannel" in window) new BroadcastChannel("streams-profile-spot").onmessage = e => show(e.data);
    window.addEventListener("storage", e => {
      if (e.key === "streams-profile-spot" && e.newValue) try { show(JSON.parse(e.newValue)); } catch (_) {}
    });
    return show;
  }

  if (typeof document !== "undefined" && !document.getElementById("mt-style")) {
    const st = document.createElement("style");
    st.id = "mt-style";
    st.textContent = `.mt-measure{background:#fff;font:12px/1.35 system-ui,-apple-system,sans-serif}
.mt-measure .mt-go{width:auto;height:auto;padding:5px 9px;font:inherit;font-weight:600;color:#1d1d1f}
.mt-measure.on .mt-go{color:#c92a2a}
.mt-panel{padding:6px 9px 7px;border-top:1px solid #ddd;min-width:150px;color:#1d1d1f}
.mt-out span{color:#6b7785}.mt-btns{margin-top:5px;display:flex;gap:6px}
.mt-btns button{width:auto;height:auto;border:1px solid #c9ced6!important;border-radius:5px;padding:2px 8px;font:inherit;background:#fff}
.mt-coords{background:rgba(255,255,255,.8);padding:1px 6px;border-radius:4px;font:11px/1.5 ui-monospace,Menlo,monospace;color:#333;margin:0 0 4px 6px}
.mt-pin{position:relative;width:0;height:0;pointer-events:none}
.mt-pin i{position:absolute;left:-12px;top:-12px;width:20px;height:20px;border-radius:50%;border:2.5px solid #2a78d6;background:rgba(42,120,214,.15);box-shadow:0 0 0 4px rgba(255,255,255,.9)}
.mt-pin-tip{position:absolute;left:16px;top:-12px;white-space:nowrap;background:#fff;border-radius:5px;padding:2px 4px 2px 7px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:12px system-ui,-apple-system,sans-serif;pointer-events:auto}
.mt-pin-tip button{border:0;background:none;font-size:15px;line-height:1;margin-left:4px;cursor:pointer;color:#555}`;
    document.head.appendChild(st);
  }
  return {measure, coords, pin, measuring: () => on};
})();
