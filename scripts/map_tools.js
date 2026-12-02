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
//   (measure() also adds) the "Keep screen on" switch (bottom right, under Measure): while it is on the phone's screen
//                                  doesn't dim and lock (Screen Wake Lock: Safari 16.4, iPhone Home Screen apps 18.4),
//                                  for following a route without tapping the screen awake (the user, 2026-11-30, on
//                                  offline-plan.md's P4). Off by default and at each launch; kept on while going between
//                                  the 2D and 3D maps (sessionStorage). The browser lets the lock go when the page is
//                                  hidden; it is asked for again when the page shows. Not shown where the browser can't.
//                                  With the page layout (map_shell.js, option A) it is an entry of the layout's menu,
//                                  after Measure, and the button over the map shows only while the screen is kept on.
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
      map.doubleClickZoom.enable();
      if (!keep) { pts.length = 0; if (map.getSource("mt")) map.getSource("mt").setData(fc()); }
    };
    box.querySelector(".mt-go").onclick = () => {
      if (on) { stop(false); return; }
      pts.length = 0; on = true; box.classList.add("on"); panel.hidden = false;
      box.querySelector(".mt-go").textContent = "Cancel";
      map.getCanvas().style.cursor = "crosshair";
      map.doubleClickZoom.disable();     // a double-tap adds its point once, and doesn't zoom
      draw();
    };
    box.querySelector(".mt-undo").onclick = () => { if (on) { pts.pop(); draw(); } };
    box.querySelector(".mt-done").onclick = () => { if (on) stop(pts.length >= 2); else stop(false); };
    let last = null;
    map.on("click", e => {
      if (!on) return;
      // the second tap of a double-tap (within 350 ms and 8 px) is the same point
      if (last && e.originalEvent.timeStamp - last.t < 350 && Math.hypot(e.point.x - last.x, e.point.y - last.y) < 8) return;
      last = {t: e.originalEvent.timeStamp, x: e.point.x, y: e.point.y};
      pts.push([e.lngLat.lng, e.lngLat.lat]); draw(); });
    awake(map);
    map.addControl({onAdd: () => box, onRemove: () => box.remove()}, "bottom-right");
  }

  // ---- "Keep screen on" (Screen Wake Lock) ----
  const AWAKE = "streams.awake.v1";
  let wanted = false, lock = null, asking = null, awakeBox = null, awakeNote = "";
  const keepWanted = v => { try { if (v) sessionStorage.setItem(AWAKE, "1"); else sessionStorage.removeItem(AWAKE); } catch (e) {} };
  function paintAwake() {
    if (!awakeBox) return;
    const b = awakeBox.querySelector("button"), held = !!(lock && !lock.released);
    awakeBox.classList.toggle("on", wanted);
    b.setAttribute("aria-pressed", wanted ? "true" : "false");
    b.title = wanted ? (held ? "The screen stays on (uses battery). Tap to let it sleep again."
                             : "Keeping the screen on when the map shows. Tap to stop.")
                     : "Keep the screen on while following a route (uses battery)";
    const n = awakeBox.querySelector(".mt-awake-note");
    n.textContent = awakeNote; n.hidden = !awakeNote;
    const mi = document.querySelector("#shell-menu .sh-awake");          // the layout's menu entry
    if (mi) {
      mi.setAttribute("aria-pressed", wanted ? "true" : "false");
      mi.querySelector("small").textContent = awakeNote || (wanted ? "On: the screen stays on while the map shows. Tap to stop."
                                                                   : "For following a route (uses battery)");
    }
  }
  const flipAwake = () => { if (wanted) letGo(); else { wanted = true; keepWanted(true); hold(); paintAwake(); } };
  // the layout's menu (map_shell.js), made once the map is: the switch goes there, after Measure
  function awakeMenu(n = 0) {
    const m = document.getElementById("shell-menu");
    if (!m) { if (window.mapShell && n < 60) setTimeout(() => awakeMenu(n + 1), 500); return; }
    if (m.querySelector(".sh-awake")) return;
    const b = document.createElement("button");
    b.type = "button"; b.className = "sh-mi sh-awake";
    b.innerHTML = `<svg class="shi" viewBox="0 0 24 24" aria-hidden="true"><rect x="7" y="2.5" width="10" height="19" rx="2"/>` +
      `<circle cx="12" cy="11" r="2.6"/></svg><span>Keep screen on<small></small></span>`;
    const at = m.querySelector(".sh-meas") || m.querySelector(".sh-oflw");
    if (at) at.after(b); else m.appendChild(b);
    b.onclick = flipAwake;
    paintAwake();
  }
  async function hold() {
    if (!wanted || (lock && !lock.released) || asking || document.visibilityState !== "visible") return;
    asking = navigator.wakeLock.request("screen").then(l => {
      lock = l; awakeNote = "";
      l.addEventListener("release", () => { lock = null; paintAwake(); });
      if (!wanted) l.release().catch(() => {});
    }, () => {
      // refused (an iPhone Home Screen app before iOS 18.4, low battery mode, a page in the background)
      wanted = false; keepWanted(false);
      awakeNote = "This phone won't keep the screen on from here.";
      setTimeout(() => { awakeNote = ""; paintAwake(); }, 6000);
    }).finally(() => { asking = null; paintAwake(); });
    return asking;
  }
  async function letGo() {
    wanted = false; keepWanted(false);
    const l = lock; lock = null;
    if (l && !l.released) await l.release().catch(() => {});
    paintAwake();
  }
  function awake(map) {
    if (awakeBox || !("wakeLock" in navigator) || !navigator.wakeLock || !navigator.wakeLock.request) return;
    awakeBox = document.createElement("div");
    awakeBox.className = "maplibregl-ctrl maplibregl-ctrl-group mt-awake";
    awakeBox.innerHTML = `<button type="button" aria-label="Keep screen on" aria-pressed="false">` +
      `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><rect x="7" y="2.5" width="10" height="19" rx="2" ` +
      `fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="11" r="2.6" fill="currentColor"/>` +
      `<path d="M12 5.6v1.3M12 15.1v1.3M8.2 11h-1.3M17.1 11h-1.3M9.3 8.3l-.9-.9M15.6 14.6l-.9-.9M9.3 13.7l-.9.9M15.6 7.4l-.9.9" ` +
      `stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg><span>Screen on</span></button>` +
      `<div class="mt-awake-note" hidden></div>`;
    awakeBox.querySelector("button").onclick = flipAwake;
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") hold(); });
    map.addControl({onAdd: () => awakeBox, onRemove: () => { awakeBox.remove(); awakeBox = null; }}, "bottom-right");
    try { wanted = sessionStorage.getItem(AWAKE) === "1"; } catch (e) { wanted = false; }
    paintAwake();
    if (wanted) hold();
    awakeMenu();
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
.mt-pin-tip button{border:0;background:none;font-size:15px;line-height:1;margin-left:4px;cursor:pointer;color:#555}
.mt-awake{background:#fff;font:12px/1.35 system-ui,-apple-system,sans-serif}
.mt-awake button{width:auto;height:auto;min-height:32px;display:flex;align-items:center;gap:5px;padding:4px 9px;font:inherit;font-weight:600;color:#1d1d1f}
.mt-awake.on button{color:#fff;background:#e8590c}.mt-awake.on button:hover{background:#d9480f}
.mt-awake-note{padding:4px 8px 6px;max-width:170px;color:#a61e4d;border-top:1px solid #ddd}
.shell .mt-awake:not(.on){display:none}`;
    document.head.appendChild(st);
  }
  return {measure, coords, pin, measuring: () => on,
          awakeState: () => ({wanted, held: !!(lock && !lock.released), note: awakeNote})};
})();
