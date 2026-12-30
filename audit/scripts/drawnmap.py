"""One built map as its pages read it, a table at a time (2026-12-30): what the release checks (golden_check.py, open_says.py, source_counts.py,
closed_fishing.py, printed_day.py, link_check.py) ask of the drawn maps. A map's data is one JSON object of up to 200 MB; each table is read from its own
place in it, so a check that needs the parking lots doesn't hold the creeks in memory.

    m = Map("la")             the map in SITE_DIR (common.py); m.there: whether it is
    m.layer("parking")        the features of a layer, [(properties, geometry)]; [] where the map has none
    m.lbl                     the words the page is made with
    m.land, m.parcels         land_data.js and parcels_data.js, or None: the published site has only their tiles, so they are read from the build's
                              tables beside it (TABLES_DIR, else this project's output/)
    m.where                   the folder the tables of the same build are in (stream_reaches_ranked.csv, road_closures.csv, context/ ...), or None"""
import json, math, os, re
import numpy as np, shapely
import sitefile
from common import BROOT, SITE_DIR

FILES = ("map3d_data.js", "map3d_layers.js")
CREEKS = ("streams", "streams_lake")


def object_at(s, key, layer=False):
    """The value of `key` in a page's data s, or None. layer: only where the value is a layer (a word of a card may carry the same key)."""
    m = re.search(rf'"{re.escape(key)}":\s*' + (r'(?=\{\s*"type":\s*"FeatureCollection")' if layer else ""), s)
    return None if m is None else json.JSONDecoder().raw_decode(s, m.end())[0]


def assigned(s):
    """What a data file gives its page: window.X = {...};"""
    return json.loads(s[s.index("=") + 1:].strip().rstrip(";"))


class Map:
    def __init__(self, area, site=None, tables=None):
        self.area, self.folder = area, f"{site or SITE_DIR}/{area}"
        tried = [tables, os.environ.get("TABLES_DIR"), os.path.dirname(self.folder), f"{BROOT}/output"]
        self.where = next((f"{d}/{area}" for d in tried if d and os.path.exists(f"{d}/{area}/stream_reaches_ranked.csv")), None)
        self.there = sitefile.exists(f"{self.folder}/{FILES[0]}")
        self._text, self._got = {}, {}

    def text(self, name):
        if name not in self._text:
            p = f"{self.folder}/{name}"
            self._text[name] = sitefile.read_text(p) if sitefile.exists(p) else ""
        return self._text[name]

    def table(self, key, layer=False):
        """A table of the map's data by its key, from whichever of its two files has it."""
        if key not in self._got:
            self._got[key] = next((v for f in FILES if (v := object_at(self.text(f), key, layer)) is not None), None)
        return self._got[key]

    def layer(self, key):
        k = ("layer", key)
        if k not in self._got:
            self._got[k] = [(f["properties"], f["geometry"]) for f in (self.table(key, True) or {}).get("features", []) if f.get("geometry")]
        return self._got[k]

    def shapes(self, key):
        """The lines, areas and points of a layer in degrees, with their index: (geometries, STRtree)."""
        k = ("shapes", key)
        if k not in self._got:
            g = np.array([shapely.geometry.shape(x) for _, x in self.layer(key)], dtype=object)
            self._got[k] = (g, shapely.STRtree(g))
        return self._got[k]

    def near(self, key, lat, lon, within, name=None):
        """[(metres, properties, geometry in degrees)] of what a layer has within so many metres of a place, nearest first; name: a pattern for
        its name (its drainage where it has none)."""
        g, tree = self.shapes(key)
        dy, dx = within / 110_900, within / (111_320 * math.cos(math.radians(lat)))
        out, feats = [], self.layer(key)
        for i in tree.query(shapely.box(lon - dx, lat - dy, lon + dx, lat + dy)) if len(g) else ():
            p = feats[i][0]
            if name and not re.search(name, label(p), re.I):
                continue
            d = metres(g[i], lat, lon)
            if d <= within:
                out.append((d, p, g[i]))
        return sorted(out, key=lambda x: x[0])

    @property
    def lbl(self):
        return self.table("lbl") or {}

    def _beside(self, name):
        if name not in self._got:
            p = next((q for q in (f"{self.folder}/{name}", f"{self.where}/{name}") if sitefile.exists(q)), None)
            self._got[name] = assigned(sitefile.read_text(p)) if p else None
        return self._got[name]

    @property
    def land(self):
        return self._beside("land_data.js")

    @property
    def parcels(self):
        return self._beside("parcels_data.js")


def label(p):
    """What a feature is called: a creek by its name or drainage, a road, a trail, a fall, a lake."""
    return next((str(p[k]) for k in ("n", "name", "road", "d", "tip") if p.get(k)), "")


def metres(geom, lat, lon):
    """How far a shape (degrees) is from a place."""
    k = 111_320 * math.cos(math.radians(lat))
    return float(shapely.distance(shapely.transform(geom, lambda c: np.c_[(c[:, 0] - lon) * k, (c[:, 1] - lat) * 110_900]), shapely.Point(0, 0)))


# ---- the land layer (window.LAND: 11c_land.py; window.PARCELS: 11d_parcels.py) ----
def pieces_at(L, lat, lon):
    """The pieces of the land layer that hold a place."""
    out, q = [], shapely.Point(lon, lat)
    for p in L["f"]:
        for poly in p["r"]:
            ring = line(poly[0])
            xs, ys = [c[0] for c in ring], [c[1] for c in ring]
            if len(ring) > 3 and min(xs) <= lon <= max(xs) and min(ys) <= lat <= max(ys) and \
                    shapely.make_valid(shapely.Polygon(ring, [r for r in map(line, poly[1:]) if len(r) > 3])).covers(q):
                out.append(p)
                break
    return out


def reads_open(L, p):
    """Whether the card of a piece of land says one may go there: "Open to the public", or "Open on foot" on public land (map_land.js accessText)."""
    if p.get("x") or p.get("g") or p["c"] == 2 and "t" in L:
        return False                   # (the base's or the tribe's word, a flag; before land_words' day a tribe's land read as its record's code)
    return p.get("a") == "OA" or p.get("a") == "RA" and p["c"] == 0


CLASSES = ("Public land", "Conservation land", "Tribal land", "Private land")
ACCESS = {"OA": "Open to the public", "XA": "Closed to the public", "UK": "Public access not recorded", "M": "Closed unless the base says otherwise",
          "T": "The tribe's rules apply", "C": "Ask first: a club's or a firm's land", "G": "A golf course: ask", "H": "To hunters only", "L": "See the lake"}


def land_words(L, p):
    """What the card of a piece of land says, in short: its title, its flags, its access, its rules; the name and owner of public
    and tribal land only, for a land trust's or a private holding may be called by a person's name."""
    S = lambda i: L["s"][i] if isinstance(i, int) and 0 <= i < len(L["s"]) else ""
    flags = [L["g"][i][0] for i in p.get("g") or []]
    if p.get("x"):
        acc, flags = ACCESS["M"], []
    elif p["c"] == 2 and "t" in L:
        acc = ACCESS["T"]
    elif flags:
        acc = ""
    elif p.get("a") == "RA":
        acc = "Open on foot, with rules" if p["c"] == 0 else "Restricted"
    else:
        acc = ACCESS.get(p.get("a"), "Private: ask the owner")
    rules = [L["ru"][i][0] for i in p.get("ru") or [] if i < len(L.get("ru") or [])]
    return ". ".join(x for x in ("Military land" if p.get("x") else CLASSES[p["c"]], *flags, acc, *rules, *(() if p["c"] in (1, 3) and not p.get("x") else (S(p.get("n")), S(p.get("o"))))) if x)


def line(text):
    """A ring as the land layer writes it (Google's encoded polyline, 1e-5 degrees): [(lon, lat), ...]"""
    out, i, at = [], 0, [0, 0]
    while i < len(text):
        for k in (0, 1):
            r = sh = 0
            while True:
                b = ord(text[i]) - 63
                i += 1
                r |= (b & 31) << sh
                sh += 5
                if b < 32:
                    break
            at[k] += ~(r >> 1) if r & 1 else r >> 1
        out.append((at[1] / 1e5, at[0] / 1e5))
    return out
