// One order for the layer lists of every map (the user, 2026-11-23: "the order of the items is always different, lets
// make the order the same everytime"). The maps' page (map3d.html) and the one-file map (portable.html) name their
// entries by these keys (the page's layer ids) and list them in this order; an entry a map lacks is left out and the
// others keep their order. pages.py and 14_portable.py inline this file.
const LAYER_ORDER = [
  // how the 2D map looks (the 3D map has these in its Terrain and Basemap sections)
  "hillshade", "labels", "relief",
  // what the maps open with: streams, drainages, the long trail and lakes; the lakes' depths beside them
  "streams", "basins", "pct", "lakes", "lake_depth",
  // where the public can fish (map_public.js): the state's stretches, the public banks, the parking the other lists lack
  "pub-ps", "pub-pb", "pub-pp",
  // fishing
  "best", "wild_trout_waters", "trout", "gauges", "barriers", "springs",
  // falls and drops (one group): the known falls, then the drops from most to least like a fall
  "falls", "drop:matches mapped waterfall", "drop:unmapped waterfall-like step", "drop:unmapped short fall (big creek)",
  "drop:unmapped cascade", "drop:steep reach", "drop:dam / weir", "drop:likely DEM artifact",
  // before you go: where each carrier has signal (map_coverage.js)
  "cell",
  // getting there: drive (the roads, one group: from paved to the roughest, then closed to cars, then closed by fire,
  // then those whose state isn't known), the closures, park, then walk or ride (the trails with their bike access)
  "road-paved", "road-graded", "road-high_clearance", "road-4wd", "road-bike", "road-closed", "road-dirt",
  "closures", "closures-fire", "poi-ac", "poi-pk", "poi-th", "trailheads", "trails", "bike",
  // land and fire: who owns the land (map_land.js) first
  "land", "cpad_restricted", "non_fs_land", "wilderness", "critical_habitat", "fires",
  // the rock under the creeks (11f_bedrock.py)
  "bedrock",
];
const layerRank = key => { const i = LAYER_ORDER.indexOf(key); return i < 0 ? LAYER_ORDER.length : i; };

// The layers go along with the switch between an area's 2D and 3D maps (the user, 2026-11-24: "keep my active layers
// when switching from 2d to 3d"), in the link itself, after the view: #lat,lon,zoom[,pitch,bearing]&on=..&off=..&base=..
// with the keys above. "on" lists the layers the page shows that it opens without, "off" those it opens with that are
// off, "base" its base map when that isn't the one it opens with (gray, topo, sat; otm on the 2D map only). The page the
// link opens turns on and off the layers it has and leaves its others as it opens them (both pages open with the same
// ones: streams, drainages, the long trail, lakes, terrain shading and labels), and keeps the rest of the list (the
// layers only the other page has) in its own link back, so they are on again after a round trip. A link without the
// list (a fresh open, the overview's and the profiles' links) opens the default layers.
const layerLink = {
  // a key as it reads in a link: "drop:dam+/+weir" (a space is "+"; the few characters the link uses are %-coded)
  enc: k => String(k).replace(/[%&,=#+]/g, encodeURIComponent).replace(/ /g, "+"),
  // "#view&on=a,b&off=c&base=sat" -> {view: "view", on: Set, off: Set, base: "sat"}
  parse(hash) {
    const [view, ...parts] = String(hash || "").replace(/^#/, "").split("&");
    const st = {view, on: new Set(), off: new Set(), base: ""};
    const dec = x => { try { return decodeURIComponent(x.replace(/\+/g, " ")); } catch (_) { return ""; } };
    parts.forEach(p => {
      const i = p.indexOf("="), k = p.slice(0, i), v = p.slice(i + 1);
      if (k === "on" || k === "off") v.split(",").map(dec).filter(Boolean).forEach(x => st[k].add(x));
      else if (k === "base") st.base = dec(v);
    });
    return st;
  },
  // the part after the view: "" when the page shows what it opened with
  part(on, off, base) {
    const list = ks => [...ks].sort((a, b) => layerRank(a) - layerRank(b)).map(layerLink.enc).join(",");
    return (on.size ? "&on=" + list(on) : "") + (off.size ? "&off=" + list(off) : "") +
           (base ? "&base=" + layerLink.enc(base) : "");
  },
};
