"""The Vermont River Conservancy's own list of its sites (vermontriverconservancy.org/sites), for accesspoints.py: one page whose map holds every
site's place, name, river, kinds (swimming, fishing, paddling, camping, wildlife) and whether it is open. Until 2026-12-30 the maps read the
Conservancy's ArcGIS layer of April 2021 instead: it had a river corridor easement as paddlers' access that the Conservancy says is "not open to the
public", and none of the sites opened since.

  open   a site with a fishing, swimming or paddling kind that the list doesn't call closed: a public way to the water
  shut   "Conservation land, not open to the public": no access point, and it takes the old layer's point there off as well
A site named for the owner who gave an easement is called by its river ("Lamoille River access"): no owner's name goes on a map or into a table."""
import html, json, re

URL = "https://vermontriverconservancy.org/sites"
LAYER = "https://services6.arcgis.com/euMyfvImpzojNGVz/arcgis/rest/services/VRC_Webmap_Data/FeatureServer/0"     # (April 2021)
SAME_M = 150.0          # the old layer's point is the list's site within this (the pairs of central_vt: 0 to 73 m; the next is 3,189 m away)
SHUT = re.compile(r"(?i)\bnot open to the public\b|\bno public access\b")
_text = lambda v: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", v or ""))).strip()


def called(name, river):
    """The site's name for a map: an easement's is its river's."""
    n = _text(name).replace("\u2019", "'")
    if not re.search(r"(?i)\beasement\b", n):
        return n
    m = re.match(r"(?i)(.*\b(?:park|natural area|preserve|bridge|falls)\b)", n)          # ("Beard Recreation Park Access Easement": a place's name, not an owner's)
    r = _text(river).split(",")[0]
    return m[1] if m else f"{r} access" if r else "River access"


def parse(page):
    """[{name, river, kinds, shut, url, lon, lat}] of the page's map; an error where the page no longer holds one, so that a page built anew never
    reads as "no sites"."""
    i = page.find('"locations":')
    if i < 0:
        raise RuntimeError(f"{URL}: no map of sites on the page")
    out = []
    for l in json.JSONDecoder().raw_decode(page[i + len('"locations":'):])[0]:
        c, at = l.get("content") or "", l.get("position") or {}
        h, river = re.search(r"(?is)<h4\b.*?</h4>", c), re.search(r'(?is)class="site-river">(.*?)</span>', c)
        if not h or at.get("lat") in (None, ""):
            continue
        link = re.search(r'href="([^"]+)"', h[0])
        river = re.split(r"\. ", _text(river and river[1]))[0]          # ("Joiner Brook. Use EXTREME CAUTION swimming here.")
        out.append(dict(name=called(h[0], river), river=river or None, kinds=sorted(set(re.findall(r"site-type-icon-(?:primary|secondary) site-type-icon-(\w+)", c))),
                        shut=bool(SHUT.search(_text(c))), url=link and link[1], lon=float(at["lng"]), lat=float(at["lat"])))
    if not out:
        raise RuntimeError(f"{URL}: the page's map holds no site")
    return out


def read():
    """The list as it stands today (its last good copy where the page can't be read)."""
    import accesswords, netfetch

    def page():
        r = netfetch.request("GET", URL, headers=accesswords.UA, timeout=90)
        r.raise_for_status()
        return parse(r.text)
    return netfetch.last_good("vrc_sites", page, "the Vermont River Conservancy's list of its sites")


def kind(kinds):
    """The access type of an open site, or None: a paddlers' put-in alone is a hand launch, fishing and swimming a walk to the water."""
    k = set(kinds)
    return "walk-in access" if k & {"fishing", "swimming"} else "hand launch" if "paddling" in k else None


def points(bb, sites=None, old=None):
    """The open sites inside bb (w, s, e, n) as accesspoints.py's columns, EPSG:4326, and what the old layer has besides them (`old`: its
    features); None where neither has any."""
    import geopandas as gpd
    from accesspoints import _out
    sites = read() if sites is None else sites
    g = gpd.GeoDataFrame(sites, geometry=gpd.points_from_xy([s["lon"] for s in sites], [s["lat"] for s in sites]), crs=4326)
    a = g[[not s and bool(kind(k)) for s, k in zip(g.shut, g.kinds)]].cx[bb[0]:bb[2], bb[1]:bb[3]].reset_index(drop=True)
    parts = [_out(a, name=a.name.values, atype=[kind(k) for k in a.kinds], water=a.river.values, source="Vermont River Conservancy", url=a.url.values)] if len(a) else []
    if old is not None and len(old):
        use = old[["Primary_Us", "Secondary", "Tertiary_U"]].fillna("").agg(" ".join, axis=1)
        o = old[use.str.contains(r"(?i)fishing|swimming|paddl")]
        far = ~o.to_crs(5070).geometry.buffer(SAME_M).intersects(g.to_crs(5070).union_all())
        o = o[far].reset_index(drop=True)
        if len(o):
            parts.append(_out(o, name=[called(n, r) for n, r in zip(o.Project_Na, o.River)], atype="walk-in access", water=o.River.map(_text), source="Vermont River Conservancy", url=URL))
    import pandas as pd
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326) if parts else None
