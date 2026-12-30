"""Streets, road names and road numbers for the map's background, for 11i_streets.py (of Andrew's wishes, the user, 2026-12-30: "town names,
streets, road names, route shields"). Esri's pale background names no street until zoom 14.6 and shows no road numbers. From OpenStreetMap (ODbL,
credited on the map), read through netfetch.overpass like every other OpenStreetMap step.

  kind(ref)      one road number as [sign, number]: i an Interstate, u a US route, s a state's own route (its postal code: "VA 39"), f a forest
                 road, c any other numbered road ("SR 629", "CR 12"); None for what is no number
  lines(ways)    the drawn roads: {c, n} per way (c: 1 motorway ... 6 town street, 7 ramp; n its name) and, apart from them, one line per road
                 number on it {s, r, c}, so that a road that carries three routes shows the three signs in turn
  write(...)     both as the tile layers "st" and "sh"
A town street or a ramp with no name is left out: the background shows it, and it would only make the file larger."""
import re
import numpy as np, shapely

CLASS = {"motorway": 1, "trunk": 2, "primary": 3, "secondary": 4, "tertiary": 5, "unclassified": 6, "residential": 6, "living_street": 6}
QUERY = '[out:json][timeout:600];way["highway"~"^(' + "|".join(CLASS) + ')(_link)?$"]({s},{w},{n},{e});out tags geom;'
MINZ = {1: 6, 2: 7, 3: 8, 4: 9, 5: 11, 6: 12, 7: 12}                   # the zoom a class is first drawn from
SIGN_MINZ = {"i": 6, "u": 7, "s": 9, "f": 12, "c": 12}
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT "
             "VT VA WA WV WI WY DC".split())
FOREST = {"FR", "FS", "NF", "NFR", "NFSR", "FSR", "USFS"}
SHORT = {"business": "Bus", "bus": "Bus", "alternate": "Alt", "alt": "Alt", "truck": "Truck", "bypass": "Byp", "byp": "Byp"}


def kind(ref):
    m = re.fullmatch(r"\s*([A-Za-z]{1,5})[\s\-]*(\d{1,6}[A-Za-z]?)(?:\s+([A-Za-z]+))?\s*", ref or "")
    if not m:
        return None
    p, num, more = m.group(1).upper(), m.group(2).upper(), SHORT.get((m.group(3) or "").lower(), "")
    s = "i" if p == "I" else "u" if p == "US" else "s" if p in STATES else "f" if p in FOREST else "c"
    return [s, num + (" " + more if more else "")]


def lines(ways):
    """(geometries, props, geometries, props) of the drawn roads and of the road numbers, from Overpass's ways (each once)."""
    G, P, SG, SP, seen = [], [], [], [], set()
    for w in ways:
        t, xy = w.get("tags") or {}, [(p["lon"], p["lat"]) for p in w.get("geometry") or [] if p]
        h = t.get("highway", "")
        ramp = h.endswith("_link")
        c = CLASS.get(h[:-5] if ramp else h)
        if w.get("type") != "way" or c is None or len(xy) < 2 or w["id"] in seen:
            continue
        seen.add(w["id"])
        name, g = (t.get("name") or "").strip(), shapely.LineString(xy)
        signs = [] if ramp else [k for k in map(kind, (t.get("ref") or "").split(";")) if k]
        if ramp or (c == 6 and not name and not signs):
            if ramp and c < 3:
                G.append(g); P.append({"c": 7})
            continue
        G.append(g); P.append({"c": c, **({"n": name} if name else {})})
        for s, r in {tuple(k): k for k in signs}.values():
            SG.append(g); SP.append({"s": s, "r": r, "c": c})
    return G, P, SG, SP


def write(path, ways, area=None):
    """streets.pmtiles at path; area: a lon/lat polygon, what lies outside it is cut off. Returns {"roads", "named", "signs": {sign: lines}}."""
    import tilelib
    G, P, SG, SP = lines(ways)

    def cut(g, p):
        g = np.array(g, dtype=object)
        if area is not None and len(g):
            shapely.prepare(area)
            part = ~shapely.contains_properly(area, g)
            g[part] = shapely.intersection(g[part], area)
        keep = np.flatnonzero(~shapely.is_empty(g)) if len(g) else np.array([], int)
        return g[keep], [p[i] for i in keep]
    G, P = cut(G, P)
    SG, SP = cut(SG, SP)
    if not len(G):
        raise ValueError("no road in the map's area")
    ts = tilelib.TileSet(maxzoom=13)
    ts.add_layer("st", G, P, minzoom=np.array([MINZ[p["c"]] for p in P]), simplify=3.0, merge=True)
    if len(SG):
        ts.add_layer("sh", SG, SP, minzoom=np.array([max(SIGN_MINZ[p["s"]], MINZ[p["c"]] - 1) for p in SP]), simplify=6.0, merge=True)
    ts.write_pmtiles(path, name="streets")
    signs = {}
    for p in SP:
        signs[p["s"]] = signs.get(p["s"], 0) + 1
    return {"roads": len(G), "named": sum("n" in p for p in P), "signs": signs}
