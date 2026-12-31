// Streets with their names and road numbers under the creeks (of Andrew's wishes, the user, 2026-12-30: "town names, streets, road names, route
// shields"), from streets.pmtiles (11i_streets.py). pages.py puts this file into the pages of a map that has it; without it Esri's pale names
// stay as they were. streetsMaplibre(map, D) -> {roads(): the lines, under everything of the map's own, names(): names and signs, over the
// creeks' lines and under the creeks' names, which win where both want the room; ids: its layers, which "Place names" switches with the others}.
(function () {
  "use strict";
  // the signs, drawn here: [fill, edge, words, what is drawn]. As the road signs are, so that they need no words
  const SIGN = {i: ["#1f4e9e", "#ffffff", "#ffffff"], u: ["#ffffff", "#1d2329", "#1d2329"], s: ["#ffffff", "#1d2329", "#1d2329"],
                f: ["#7a4a21", "#ffffff", "#ffffff"], c: ["#ffffff", "#868e96", "#343a40"]};
  const LONG = [2, 3, 6];                                  // a sign for up to so many characters each
  function sign(k, n) {
    const S = 2, w = n * 6.4 + 9, h = k === "c" || k === "f" ? 14 : 18, c = document.createElement("canvas"); c.width = Math.ceil(w * S); c.height = h * S;
    const g = c.getContext("2d"), [fill, edge] = SIGN[k], W = w - 1, H = h - 1;
    g.scale(S, S); g.translate(0.5, 0.5); g.beginPath();
    if (k === "i" || k === "u") {                          // the shield
      g.moveTo(W * 0.12, 0); g.quadraticCurveTo(W * 0.3, H * 0.12, W / 2, 0.4); g.quadraticCurveTo(W * 0.7, H * 0.12, W * 0.88, 0);
      g.quadraticCurveTo(W * 1.08, H * 0.45, W * 0.9, H * 0.75); g.quadraticCurveTo(W * 0.76, H * 0.93, W / 2, H); g.quadraticCurveTo(W * 0.24, H * 0.93, W * 0.1, H * 0.75);
      g.quadraticCurveTo(-W * 0.08, H * 0.45, W * 0.12, 0);
    } else if (k === "s") g.ellipse(W / 2, H / 2, W / 2, H / 2, 0, 0, 7);
    else { const r = 3; g.moveTo(r, 0); g.arcTo(W, 0, W, H, r); g.arcTo(W, H, 0, H, r); g.arcTo(0, H, 0, 0, r); g.arcTo(0, 0, W, 0, r); g.closePath(); }
    g.fillStyle = fill; g.fill();
    if (k === "i") { g.save(); g.clip(); g.fillStyle = "#c92a2a"; g.fillRect(0, 0, W, H * 0.24); g.restore(); }
    g.lineWidth = 1; g.strokeStyle = edge; g.stroke();
    return [g.getImageData(0, 0, c.width, c.height), {pixelRatio: S}];
  }
  window.streetTiles = "streets.pmtiles";                  // for a view saved for offline use (lib/streams/map_tiles.js)
  window.streetsMaplibre = function (map, D) {
    if (!(window.StreamsTiles && StreamsTiles.archive)) return null;
    map.addSource("streets", {type: "vector", url: StreamsTiles.archive(streetTiles), attribution: "Roads: © OpenStreetMap contributors"});
    const lab = {"text-font": ["Noto Sans Medium"], "text-padding": 4}, C = ["get", "c"], ids = ["streets-under", "streets-edge", "streets-line", "streets-names", "streets-signs"];
    const wide = more => ["interpolate", ["exponential", 1.6], ["zoom"], ...[[6, [0.9, 0.7, 0.5, 0.4, 0.3, 0.2]], [10, [2, 1.7, 1.3, 1, 0.7, 0.3]], [13, [4, 3.6, 3, 2.5, 2, 1.3]], [16, [10, 9, 8, 7, 6.5, 5.5]]]
      .flatMap(([z, w]) => [z, ["+", more, ["match", C, 1, w[0], 2, w[1], 3, w[2], 4, w[3], 5, w[4], w[5]]]])];
    // Esri's gray picture has the streets' names in it from its level 15 on (zoom 13.5), each on its road: our lines cut them in half, and ours
    // stood beside the rest. A strip in the picture's own ground colour takes them off the roads we draw, under the terrain's shading; the
    // names of lanes, parks and creeks we don't draw stay. As wide as the letters: they grow with the picture, and start small again at its next level
    const below = id => map.getLayer(id) ? id : undefined, UNDER = [13.4, 7.5, 14.49, 15.5, 14.5, 7.8, 20, 350];
    function roads() {
      map.addLayer({id: "streets-under", type: "line", source: "streets", "source-layer": "st", minzoom: UNDER[0], layout: {"line-cap": "square", "line-join": "round"},
        paint: {"line-color": "#ececec", "line-width": ["interpolate", ["exponential", 2], ["zoom"], ...UNDER]}}, below("hillshade"));
      const line = (id, color, more) => map.addLayer({id, type: "line", source: "streets", "source-layer": "st", layout: {"line-cap": "round", "line-join": "round", "line-sort-key": ["-", 0, C]},
        paint: {"line-color": color, "line-width": wide(more), "line-opacity": ["interpolate", ["linear"], ["zoom"], 6, 0.6, 12, 0.95]}},
        below("labels-ref"));                              // (under Esri's towns and hamlets, which our lines would cut)
      line("streets-edge", ["match", C, 1, "#b08d57", 2, "#b7a27c", "#b4b9be"], 1.2);
      line("streets-line", ["match", C, 1, "#f6dcae", 2, "#fbecc8", "#ffffff"], 0);
    }
    function names() {
      Object.keys(SIGN).forEach(k => LONG.forEach(n => { const id = `sign-${k}-${n}`; if (!map.hasImage(id)) map.addImage(id, ...sign(k, n)); }));
      const len = ["length", ["get", "r"]];
      map.addLayer({id: "streets-names", type: "symbol", source: "streets", "source-layer": "st", minzoom: 10.8,
        filter: ["all", ["has", "n"], [">=", ["zoom"], ["match", C, [1, 2, 3], 10.8, 4, 11.4, 5, 12.2, 13]]],
        layout: {...lab, "text-field": ["get", "n"], "symbol-placement": "line", "symbol-sort-key": C, "text-max-angle": 35,
                 "symbol-spacing": ["step", ["zoom"], 320, 13, 120], "text-padding": ["step", ["zoom"], 4, 13, 2],        // (closer from 13 on: a village street is short)
                 "text-size": ["interpolate", ["linear"], ["zoom"], 11, 10, 14, ["match", C, [1, 2, 3], 12.5, 11.5], 17, 14]},
        paint: {"text-color": "#3f474e", "text-halo-color": "#ffffff", "text-halo-width": 1.6}});
      map.addLayer({id: "streets-signs", type: "symbol", source: "streets", "source-layer": "sh", minzoom: 7,
        filter: [">=", ["zoom"], ["match", ["get", "s"], "i", 7, "u", 8, "s", 9.5, 12]],
        layout: {...lab, "text-field": ["get", "r"], "text-size": 10.5, "symbol-placement": "line", "symbol-spacing": 260, "text-rotation-alignment": "viewport", "icon-rotation-alignment": "viewport",
                 "icon-image": ["concat", "sign-", ["get", "s"], "-", ["case", ["<=", len, 2], "2", ["<=", len, 3], "3", "6"]], "symbol-sort-key": C, "icon-padding": 3},
        paint: {"text-color": ["match", ["get", "s"], ...Object.entries(SIGN).flatMap(([k, v]) => [k, v[2]]), "#343a40"]}});
    }
    return {roads, names, ids};
  };
})();
