"""Stored layers: sources the maps don't draw, read and kept along every reach (2026-12-10).

The user's rule (2026-12-10, playbook "No skips"): every source in the inventory is read and stored along the reaches
and lakes; the map shows only what has a use, the rest is kept for later, as with all fish species. This module reads
the ArcGIS layers listed in data/stored_layers.csv (one row per inventory source: its id, key, the states it covers,
the service address, an optional layer number, filter and fields) for the study area and keeps them, and counts what
lies along each reach:

  data/stored_layers.csv   id (the inventory's), key (file name), states ("US" = national), url, layer (blank = every
                           feature layer of the service), where, fields, note, how (blank: an ArcGIS layer or image
                           service; tiles, colours; file: a list or vector file; table: a table of a service, its number in
                           `layer`; ogc: a collection of an OGC API; raster: grids
                           published as files, rasterfiles.py; erddap: stations, erddap.py)
  MAP_OUT/context/stored/<key>.gpkg   the layer's features inside the study area (EPSG:4326), every attribute as served
  MAP_OUT/stored_reach.csv.gz         per reach (sid): <key>_n features within TOUCH_M of it, <key>_what the nearest one's
                                      name and year as its layer calls them
  MAP_OUT/stored_manifest.csv         per layer: features read, reaches touched, when, or why not (the inventory's evidence)

Nothing here changes a score or a drawn line. A layer that can't be read is a NOTE and a row in the manifest saying
why; its last good copy is used when there is one (netfetch.py). The servers are asked a page at a time for the study
area's outline only, never the whole layer.
"""
import os, re, csv, glob, gzip, time, datetime as dt, requests, shapely, numpy as np, pandas as pd, geopandas as gpd
import netfetch
from config import ROOT, NATIONAL

REGISTRY = f"{ROOT}/data/stored_layers.csv"
UA = {"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"}
TOUCH_M = 30            # a feature within this of a reach counts as along it
BUDGET_S = 20 * 60      # one layer's pages and tries
SIMPLE_DEG = 0.0001     # about 36 ft
FRESH_DAYS = int(os.environ.get("STORED_FRESH_DAYS", "7"))   # a layer read this many days ago isn't asked for again
                        # (2026-12-17: a rebuild asked every server for every layer, over a day for a California map);
                        # STORED_FRESH_DAYS=0 asks for every layer again (a whole file another map fetched within
                        # SHARE_DAYS is taken from that map all the same)


def _kept(name, fetch, what, also=()):
    """`name`'s copy when it was fetched within FRESH_DAYS days, else fetch() through netfetch.last_good() (`also`: older
    names of the copy, used only when the server can't be read)."""
    got = netfetch.fresh_copy(name, FRESH_DAYS) if FRESH_DAYS > 0 else None
    return got if got is not None else netfetch.last_good(name, fetch, what, also)


SHARE_DAYS = 3


def _file_shared(name, days=SHARE_DAYS):
    """A whole file (stored-file-*) is the same for every map: a copy another map fetched within `days` days becomes this
    map's own by a hard link, no second download and no second copy on the disk (2026-12-25: seven California tables of
    130-270 MB lay on four maps each, 4.7 GB). last_good() writes a new file and renames it, so a later read of one map
    leaves the others' copy as it is. Only where this map's own copy is older or missing."""
    mine = os.path.join(netfetch._dir(), f"{name}.json.gz")

    def when(p):
        try:
            with gzip.open(p, "rt") as f:                         # (the date stands first: no need to read 270 MB)
                return dt.datetime.fromisoformat(re.match(r'\{"fetched": "([^"]+)"', f.read(60)).group(1))
        except (OSError, EOFError, ValueError, AttributeError):
            return dt.datetime.min
    best = max(((when(p), p) for p in glob.glob(os.path.join(
        os.path.dirname(NATIONAL), "*", "_shared", "netcache", f"{name}.json.gz")) if p != mine), default=(dt.datetime.min, ""))
    if best[0] < dt.datetime.now() - dt.timedelta(days=days) or best[0] <= when(mine):
        return False
    tmp = f"{mine}.{os.getpid()}.link"
    try:
        os.link(best[1], tmp)
        os.replace(tmp, mine)
        return True
    except OSError:                                               # another disk, or a file system without links: fetch it
        if os.path.exists(tmp):
            os.remove(tmp)
        return False


def _info(u, what):
    """A service's or layer's description (?f=json), kept like the layers themselves; an answer that is an error body
    (HTTP 200 with "error", e.g. 499 Token Required) is a failed fetch, never kept as the copy."""
    def fetch():
        js = netfetch.fetch("GET", u, headers=UA, timeout=120, params=dict(f="json")).json()
        if isinstance(js, dict) and "error" in js:
            raise netfetch.FetchError(f"{u}: {str(js['error'])[:160]}")
        return js
    return _kept(f"stored-info-{netfetch.key(u)}", fetch, what)
MAX_FEATURES = 400_000  # a layer bigger than this inside the study area is kept to this many (the manifest says so)
NAME_RE = re.compile(r"(?i)(^|_)(name|fire_?name|incident|title|label|unit|site|station|class|type|status|severity)(_|$)")
YEAR_RE = re.compile(r"(?i)(year|date|yr|time|updated|created)")


def registry():
    """The listed layers, one dict per row."""
    if not os.path.exists(REGISTRY):
        return []
    return pd.read_csv(REGISTRY, dtype=str).fillna("").to_dict("records")


def for_states(rows, states):
    """The rows an area reads: national ones and those of the states its outline meets."""
    st = set(states)
    return [r for r in rows if "US" in r["states"].split(";") or st & set(r["states"].split(";"))]


NO_QUERY = "no query"   # (_layers: the kind of a feature layer that can't be asked for its features)


def _layers(url):
    """[(layer url, name, kind)] of a service root's layers (kind: the layer's own `type`, "Feature Layer" is readable
    here; a raster or tile layer is the raster reader's; NO_QUERY: a feature layer whose server only draws it); a layer
    address is itself."""
    def one(u, service="Query"):
        js = _info(u, f"{u} (its description)")
        kind = str(js.get("type") or js.get("error", "?"))
        if kind == "Feature Layer" and "Query" not in str(js.get("capabilities") or service):
            kind = NO_QUERY                         # (was asked for its features all the same, for minutes: Virginia's
        return u, js.get("name", u.rsplit("/", 1)[-1]), kind      # land cover, MassGIS's tiles, 2026-12-25)
    if re.search(r"/(?:Feature|Map)Server/\d+$", url):
        return [one(url)]
    js = _info(url, f"{url} (its layers)")
    ls = [l for l in js.get("layers", []) if not l.get("subLayerIds")]
    return [one(f"{url}/{l['id']}", str(js.get("capabilities") or "Query")) for l in ls]


def _page(url, where, fields, bbox, size):
    """One page of a layer's features inside bbox (lon/lat), as GeoJSON features; None when the server won't answer."""
    W, S, E, N = bbox
    return url, dict(where=where, geometry=f"{W},{S},{E},{N}", geometryType="esriGeometryEnvelope", inSR=4326,
                     spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=4326, f="geojson",
                     resultRecordCount=size)


class NoPaging(netfetch.FetchError):
    """The server answers "Pagination is not supported": its features are read by their object ids."""


class TooBig(netfetch.FetchError):
    """The layer has MAX_FEATURES or more inside the box, or the server can't answer for the whole box: it is read along
    the reaches (features_near)."""


class LayerError(netfetch.FetchError):
    """The server answers, and its answer is an error: this layer can't be read so, but the service is not down."""


class BrokenLayerError(LayerError):
    """The layer can't even be counted, with no box: nothing else is asked of it."""


class TooHeavy(LayerError):
    """The layer's shapes in the box weigh more than MAX_LAYER_MB: it is left out, by name, before it fills the memory."""


SLOW_S = 40             # a first page that fails after this long: the box is asked for its count before more tries


def _says_no(r):
    """Whether an answer is the ArcGIS server's own error, not an outage's page: the server runs."""
    try:
        e = r.json().get("error")
        return bool(e) and e.get("code") not in (502, 503, 504)
    except (ValueError, AttributeError):
        return False


def _broken(url, where):
    """Whether the server answers with an error even when a layer is asked only how many features it has, anywhere: then
    no smaller piece of the map helps."""
    try:
        return _says_no(netfetch.post(f"{url}/query", headers=UA, timeout=120,
                                      data=dict(where=where, returnCountOnly="true", f="json")))
    except netfetch.Refused:
        raise
    except (requests.RequestException, netfetch.NetworkDown, netfetch.FetchError):
        return False


def _count(url, where, fields, bbox):
    """How many of a layer's features lie inside bbox; None when the server doesn't say."""
    _, p = _page(url, where, fields, bbox, 1)
    del p["resultRecordCount"]
    try:
        n = netfetch.post(f"{url}/query", headers=UA, timeout=120,
                          data=dict(p, returnCountOnly="true", returnGeometry="false", f="json")).json().get("count")
        return None if n is None else int(n)
    except netfetch.Refused:
        raise
    except (requests.RequestException, netfetch.NetworkDown, netfetch.FetchError, ValueError, AttributeError):
        return None


def _sent_fields(url, i, fields):
    """(the fields the server can send, those it can't) where every query for `fields` fails but one for object `i`'s id
    alone is answered (2026-12-25: Oregon's watershed boundaries carry a field of binary data). None when that isn't it."""
    try:
        info = _info(url, f"{url} (its description)")
    except netfetch.Refused:
        raise
    except Exception:            # noqa: BLE001 (without the list of its fields there is nothing to look for)
        return None
    fs = [f for f in info.get("fields") or [] if f.get("type") != "esriFieldTypeGeometry"]
    oid = info.get("objectIdField") or next((f["name"] for f in fs if f.get("type") == "esriFieldTypeOID"), None)
    names = [f["name"] for f in fs] if fields == "*" else fields.split(",")

    def ok(ns):
        try:
            r = netfetch.post(f"{url}/query", headers=UA, timeout=120,
                              data=dict(objectIds=str(i), outFields=",".join(ns), returnGeometry="false", f="json"))
            return r.ok and "features" in r.json()
        except netfetch.Refused:
            raise
        except (requests.RequestException, ValueError):
            return False
    lost = netfetch.unsent(ok, names) if oid and names and ok([oid]) else None
    return ([n for n in names if n not in lost], lost) if lost and len(lost) < len(names) else None


def _flat(fe):
    """The features with places of x and y alone: a layer with heights and measures sends four numbers a point, which
    no reader takes (VTrans' road layers, 2026-12-25)."""
    def xy(c):
        return c[:2] if c and not isinstance(c[0], (list, tuple)) else [xy(x) for x in c]
    for f in fe:
        for g in [f.get("geometry") or {}] + ((f.get("geometry") or {}).get("geometries") or []):
            if g.get("coordinates"):
                g["coordinates"] = xy(g["coordinates"])
    return fe


def _gdf(fe):
    if any("geometry" in (f.get("properties") or {}) for f in fe):     # (a column of that name took the shape's place:
        fe = [{**f, "properties": {("geometry_" if k == "geometry" else k): v              # Virginia's nutrient stations)
                                   for k, v in (f.get("properties") or {}).items()}} for f in fe]
    try:
        return gpd.GeoDataFrame.from_features(fe, crs=4326)
    except ValueError as e:
        if "ordinate" not in str(e):
            raise
        return gpd.GeoDataFrame.from_features(_flat(fe), crs=4326)


def _from_esri(f):
    """One feature of Esri's own JSON as a GeoJSON feature (lon/lat asked for). Rings: Esri's outer rings run clockwise,
    holes the other way; a hole goes to the outer ring that holds it."""
    g, geom = f.get("geometry") or {}, None
    if "x" in g and g["x"] is not None:
        geom = shapely.Point(g["x"], g["y"])
    elif g.get("points"):
        geom = shapely.MultiPoint([p[:2] for p in g["points"]])
    elif g.get("paths"):
        geom = shapely.MultiLineString([[p[:2] for p in path] for path in g["paths"] if len(path) > 1])
    elif g.get("rings"):
        rings = [shapely.LinearRing([p[:2] for p in r]) for r in g["rings"] if len(r) > 3]
        outer = [r for r in rings if not r.is_ccw] or rings
        holes = [r for r in rings if r.is_ccw and r not in outer]
        polys = [shapely.Polygon(o) for o in outer]
        inside = {i: [] for i in range(len(polys))}
        for h in holes:
            for i, pg in enumerate(polys):
                if pg.is_valid and pg.contains(shapely.Point(h.coords[0])):
                    inside[i].append(h)
                    break
        geom = shapely.make_valid(shapely.MultiPolygon([shapely.Polygon(o, inside[i]) for i, o in enumerate(outer)]))
    return {"type": "Feature", "properties": f.get("attributes") or {},
            "geometry": shapely.geometry.mapping(geom) if geom is not None and not geom.is_empty else None}


HEAVY_MB, HEAVY_KB = 50, 5      # a layer past this much, whose features are this large on average: the rest at 36 ft
MAX_LAYER_MB = 1500     # what one layer may weigh as sent (the heaviest kept, a soil layer on w_nc: 1,070 MB); past it a
                        # layer is left out. A MB takes 5 to 6 in memory (2026-12-25: Virginia's flood study subbasins,
                        # each drawn with all the ground above it, 32,531 on lexington_va: 15 GB of this Mac's 16, for hours)
JUDGE_MB = 100          # ... judged from this much at 36 ft and the number of features, not once the whole has come


class _Weight:
    """How much a layer's answers weigh; `ask` is what its next requests add once its shapes prove heavy (2026-12-25: the
    Forest Service's vegetation maps draw every 98 ft cell's corner: 41,065 shapes in shasta_lassen's box, 830 MB, 110 MB
    at 36 ft; and 24.6 s for 200 of them against 1.1 s)."""
    def __init__(self, url, total=None):
        self.url, self.bytes, self.n, self.ask, self.total, self.at = url, 0, 0, {}, total, (0, 0)

    def add(self, r, n):
        """One more answer of n features. TooHeavy when the layer (`total` features, where known) comes to too much."""
        self.bytes, self.n = self.bytes + len(getattr(r, "content", b"")), self.n + n
        b, k = self.bytes - self.at[0], self.n - self.at[1]             # (since its shapes are asked for at 36 ft)
        whole_ = self.bytes + b / k * max(0, self.total - self.n) if self.ask and self.total and k and b > JUDGE_MB * 1e6 \
            else self.bytes
        if whole_ > MAX_LAYER_MB * 1e6:
            raise TooHeavy(f"its shapes come to {'about ' if whole_ > self.bytes else 'over '}{whole_ / 1e9:,.1f} GB on this map "
                           f"even at 36 ft ({self.n:,}{f' of {self.total:,}' if self.total else ''} features seen)")
        if not self.ask and self.bytes > HEAVY_MB * 1e6 and self.bytes > HEAVY_KB * 1e3 * max(self.n, 1):
            self.ask, self.at = dict(maxAllowableOffset=SIMPLE_DEG, geometryPrecision=6), (self.bytes, self.n)
            netfetch.note(f"{self.url}: shapes of {self.bytes / self.n / 1e3:,.0f} KB each; from feature {self.n:,} on "
                          "they are kept at 36 ft")


def _by_ids(url, where, fields, bbox, first=False):
    """Every feature of one layer inside bbox by object id: the ids first, then their features in batches, cut to a
    quarter when an answer fails; without the fields the server can't send (_sent_fields). All of them or a FetchError,
    never a part (2026-12-23: every page of a server without paging was refused, so IDWR's, WDEQ's, Wyoming state lands'
    and NC FRIS's layers were never read), but for `first`: MAX_FEATURES at most, else TooBig."""
    _, p = _page(url, where, fields, bbox, 1)
    del p["resultRecordCount"]
    for attempt in range(3):            # (one server of West Virginia's answers in turn, the other with an error)
        js = netfetch.fetch("POST", f"{url}/query", headers=UA, timeout=300,
                            data=dict(p, returnIdsOnly="true", returnGeometry="false", f="json")).json()
        if "error" not in js and ("objectIds" in js or "count" in js):
            break
        if attempt < 2:
            netfetch.wait(2 * (attempt + 1), url)
    else:
        raise LayerError(f"no object ids from {url}: {str(js)[:120]}")
    ids = sorted(js.get("objectIds") or [])
    if len(ids) >= MAX_FEATURES and not first:
        raise TooBig(f"{len(ids):,} features in the box")
    ids = ids[:MAX_FEATURES]
    feats, i, step, t0, said_no, narrowed, weight = [], 0, 250, time.time(), False, False, _Weight(url, len(ids))
    esri = False       # a layer whose server writes no GeoJSON at all: read on in Esri's own JSON (VTrans' highways, 2026-12-25)
    while i < len(ids):
        want, got = ids[i:i + step], None
        for attempt in range(4):
            # one feature that won't come whole (a state's secondary roads as one shape): its line simplified to 36 ft;
            # one the server can't write as GeoJSON at all (PGC game land 43: "Failed to execute query"): Esri's own JSON
            q = dict(maxAllowableOffset=SIMPLE_DEG, geometryPrecision=6) if step == 1 and attempt in (1, 2) else weight.ask
            own = esri or step == 1 and attempt == 3 or step > 1 and attempt == 1
            try:
                r = netfetch.post(f"{url}/query", headers=UA, timeout=300,
                                  data=dict(q, objectIds=",".join(map(str, want)), outFields=fields, outSR=4326,
                                            f="json" if own else "geojson"))
                if r.ok and "features" in r.json():
                    got = [_from_esri(f) for f in r.json()["features"]] if own else r.json()["features"]
                    weight.add(r, len(got))
                    esri = own and len(got) == len(want)
                    if q and q is not weight.ask:
                        netfetch.note(f"{url} object {want[0]}: its shape simplified to 36 ft (the server can't send it whole)")
                    break
                said_no = _says_no(r)
            except netfetch.Refused:
                raise
            except (requests.RequestException, ValueError):
                said_no = False
            if step > 1:
                if attempt or esri or not said_no:
                    break                          # a smaller batch is the next try
                continue                           # (after the same one in Esri's JSON, where the server refused it as GeoJSON)
            netfetch.wait(5 * (attempt + 1), url)
        if got is None and step == 1 and said_no and not narrowed:
            narrowed = True
            can = _sent_fields(url, want[0], fields)
            if can:
                fields = ",".join(can[0])
                netfetch.note(f"{url}: read without {', '.join(can[1])} (the server can't send {'it' if len(can[1]) == 1 else 'them'})")
                continue
        if got is None or len(got) < len(want) and step > 1:
            if step == 1 or time.time() - t0 > BUDGET_S:
                raise (LayerError if said_no else netfetch.FetchError)(
                    f"no usable answer from {url} by object id ({len(feats)} of {len(ids)} read)")
            step = max(1, step // 4)
            continue
        feats += got
        i += len(want)
        step = min(250, step * 2)
    return feats


def features(url, where, fields, bbox, what, first=False):
    """Every feature of one layer inside bbox, paged as esri() does, or by object id where the server can't page or its
    pages fail (very large shapes); its last good copy when the layer can't be read. `fields` is a list with commas.
    A layer with MAX_FEATURES or more there raises TooBig after its first page (2026-12-25: 400 pages were read first, to
    be thrown away), or gives its first MAX_FEATURES with `first`."""
    def fetch():
        try:
            return paged()
        except (netfetch.Refused, TooBig, TooHeavy, BrokenLayerError):
            raise
        except netfetch.FetchError:
            return _by_ids(url, where, fields, bbox, first)

    def fits(slow=False):
        """TooBig when the box holds too many, or (`slow`) when the server can't even count them."""
        n = _count(url, where, fields, bbox)
        if not first and (n is None and slow or (n or 0) >= MAX_FEATURES):
            raise TooBig("the server can't answer for the whole box" if n is None else f"{n:,} features in the box")
        return n

    def paged():
        feats, off, size, t0, counted, short = [], 0, 1000, time.time(), False, False
        last, empty, slow, weight = None, 0, 0, _Weight(url)
        while True:
            js, served, noes, broken = None, 0, 0, False
            for attempt in range(8):
                t1 = time.time()
                try:
                    u, p = _page(url, where, fields, bbox, size)
                    r = netfetch.get(f"{u}/query", headers=UA, timeout=120 if slow else 300,
                                     params=dict(p, resultOffset=off, **weight.ask))
                    if r.ok and "features" in r.json():
                        js = r.json()
                        break
                    if "agination is not supported" in r.text[:2000]:
                        raise NoPaging(url)
                    served += 1
                    noes += _says_no(r)
                    broken = not off and noes == 2 and _broken(url, where) and _broken(url, where)
                except netfetch.Refused:
                    raise
                except requests.ConnectionError:
                    served = 0
                except (requests.RequestException, ValueError):
                    served += 1
                if not off and time.time() - t1 > SLOW_S and not counted:      # once more, for few, when it can't be
                    slow += 1                                                   # counted; then along the reaches
                    weight.total = fits(slow=slow > 1)
                    counted = weight.total is not None
                    served, size = 0, max(1, size // 4)
                if broken:
                    raise BrokenLayerError(f"{url} can't even be counted: {' '.join(r.text.split())[:120]}")
                if time.time() - t0 > BUDGET_S or not off and noes >= 4:     # (an error every time: by object id)
                    break
                if served >= 2 and size > 1:
                    size = max(1, size // 4)
                netfetch.wait(5 * min(attempt + 1, 4), url)
            if js is None:
                raise netfetch.FetchError(f"no usable answer from {url}")
            batch = js["features"]
            weight.add(r, len(batch))
            head = batch[0].get("id") if batch else None
            empty = 0 if batch else empty + 1
            if empty > 5 or head is not None and head == last:      # (it says "more" for ever, or sends one page again)
                raise NoPaging(url)
            last = head
            feats += batch
            # Whether more follow is the server's word where it gives it, never the page's length: ArcGIS cuts the page
            # first and leaves out what isn't in the box after, so a page of 999 or 971 of 1,000 can say "more"
            # (2026-12-25: Virginia's wells kept 999 of 3,506, Vermont's catchments 999 of 1,185, and called whole)
            more = js.get("exceededTransferLimit", (js.get("properties") or {}).get("exceededTransferLimit"))
            if len(feats) >= MAX_FEATURES or not (len(batch) == size if more is None else more):
                break
            if not counted:
                counted = True
                weight.total = fits()
            off += len(batch) or size       # (by what came, so none is stepped over; one that comes twice is kept once)
            short = short or len(batch) < size
            size = min(1000, size * 4)
        return netfetch.once(feats) if short else feats
    k = netfetch.key(url, where, fields, *bbox)     # (all-: read since 2026-12-25; an older copy may be a first page)
    return _kept(f"stored-all-{k}", fetch, what, also=[f"stored-{k}"])


DOWN_AFTER = 3          # layers of one service in a row the server gave no answer for: its other layers are not asked
NEAR_RESTS = 6          # ... and how often a layer's reading may wait for a host in its cool-off (2 minutes each)
NEAR_GROUP = 40         # reaches asked for in one request when a layer is read along the reaches


def near_shapes(reaches):
    """The reaches' surroundings (metric CRS in, lon/lat polygons out, neighbours next to each other): every point within
    TOUCH_M of a reach is inside its shape (15 m wider, since the outline is cut to few corners: 3.4 + 8 m at most)."""
    b = reaches.geometry.buffer(TOUCH_M + 15, 2).simplify(8)
    order = np.argsort(reaches.geometry.hilbert_distance().values, kind="stable")
    return list(gpd.GeoSeries(b.values[order], crs=reaches.crs).to_crs(4326).values)


def _esri_polygon(geom):
    """A (multi)polygon in lon/lat as Esri's JSON asks for it: outer rings clockwise, holes the other way."""
    rings = []
    for pg in getattr(geom, "geoms", [geom]):
        if pg.geom_type != "Polygon" or pg.is_empty:
            continue
        pg = shapely.geometry.polygon.orient(pg, -1.0)
        rings += [[[round(x, 6), round(y, 6)] for x, y in r.coords] for r in (pg.exterior, *pg.interiors)]
    return {"rings": rings, "spatialReference": {"wkid": 4326}}


def features_near(url, where, fields, shapes, what, slow=False):
    """Every feature of one layer that meets one of `shapes` (near_shapes()), for a layer with more features inside the
    map's box than MAX_FEATURES (2026-12-23: LA County's 2.4 million parcels were kept to the first 400,000 in the
    server's order, so most creeks had none). NEAR_GROUP shapes a request; a group the server cuts short or can't
    answer is asked for in halves; one reach's features come in pages where one answer can't hold them. `slow`: the box
    as a whole got no answer, so one reach is asked about first, and nothing more when that gets none either. All of them
    or a FetchError, never a part."""
    import json

    def query(g, **more):
        r = netfetch.fetch("POST", f"{url}/query", headers=UA, timeout=300, tries=2, data=dict(
            more, **weight.ask, where=where, geometry=json.dumps(_esri_polygon(g)), geometryType="esriGeometryPolygon", inSR=4326,
            spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=4326, f="geojson"))
        js = r.json()
        if "features" not in js:
            raise netfetch.FetchError(f"no features from {url}: {str(js)[:120]}")
        weight.add(r, len(js["features"]))
        return js["features"], bool(js.get("exceededTransferLimit") or js.get("properties", {}).get("exceededTransferLimit"))
    rests, weight = [], _Weight(url)

    def ask(group):
        g = shapely.union_all(group)
        for attempt in range(3 if len(group) == 1 else 1):
            if attempt:
                netfetch.wait(3 * attempt, url)
            try:
                feats, cut = query(g)
                break
            except (netfetch.Refused, TooHeavy):
                raise
            except netfetch.NetworkDown:            # its own large groups may have brought the cool-off on: waited out,
                rests.append(1)                     # and on in halves, while the server answers a small question
                if len(rests) > NEAR_RESTS or not _alive(url):
                    raise
                feats, cut = None, True
            except (requests.RequestException, ValueError, netfetch.FetchError):
                feats, cut = None, True
        if feats is None and len(group) == 1:
            raise netfetch.FetchError(f"no usable answer from {url} along the reaches")
        if cut and len(group) > 1:
            h = len(group) // 2
            return ask(group[:h]) + ask(group[h:])
        while cut:                                  # one reach with more beside it than one answer holds (a river
            try:                                    # through a city, a tower of condominiums): its further pages.
                more, cut = query(g, resultOffset=len(feats))      # (Halving its shape asks for a stack of parcels
            except (netfetch.Refused, TooHeavy):                   # again in every piece: 2,706 requests, then none.)
                raise
            except (requests.RequestException, ValueError, netfetch.FetchError):
                more = None
            if not more:
                if more is None:
                    netfetch.note(f"{url}: more features beside one reach than the server sends at once, and it "
                                  f"gives no further pages; its first {len(feats)} kept")
                break
            feats += more
        return feats

    def fetch():
        if slow:                                    # nothing for the box: is there an answer for one reach?
            try:
                r = netfetch.post(f"{url}/query", headers=UA, timeout=60, data=dict(
                    where=where, geometry=json.dumps(_esri_polygon(shapes[0])), geometryType="esriGeometryPolygon",
                    inSR=4326, spatialRel="esriSpatialRelIntersects", returnCountOnly="true", f="json"))
                if not r.ok or _says_no(r):
                    raise netfetch.FetchError(f"no usable answer from {url} for one reach")
            except requests.RequestException as e:
                if isinstance(e, netfetch.Refused):
                    raise
                raise netfetch.FetchError(f"no answer from {url} for one reach ({type(e).__name__})") from e
        return netfetch.once(f for i in range(0, len(shapes), NEAR_GROUP) for f in ask(shapes[i:i + NEAR_GROUP]))
    sig = netfetch.key(*[round(v, 5) for s_ in shapes[::max(1, len(shapes) // 50)] for v in s_.bounds], len(shapes))
    return _kept(f"stored-near3-{netfetch.key(url, where, fields)}-{sig}", fetch, what)


def field_list(row):
    """A row's fields as the servers take them. The table separates them with ';' (it is a csv), which every server
    refuses: none of the 45 parcel rows was ever read (2026-12-23). They name the columns kept, never the owners'."""
    return ",".join(f.strip() for f in row["fields"].split(";") if f.strip()) or "*"


def _alive(u):
    """Whether the server of a layer that gave no usable answer still answers a small question (what the service holds):
    a large layer's slow answers look like an outage to netfetch, whose cool-off is waited out first (2026-12-25: after
    one layer of a Washington Ecology service, its parcels, the other 28 were taken for down and not asked)."""
    try:
        netfetch.rest(u)
        r = netfetch.get(re.sub(r"/\d+$", "", u), headers=UA, params={"f": "json"}, timeout=60)
        return r.ok and "error" not in r.json()
    except netfetch.Refused:
        raise
    except (requests.RequestException, netfetch.NetworkDown, netfetch.FetchError, ValueError):
        return False


def _whole(u, nm, row, bbox, near):
    """(features, a note) of one layer inside the box: the box as a whole, or along the reaches (`near`, see read()) when
    it holds too many or the server can't answer for all of it, but not when the layer is broken at its server."""
    ask, what, fe = (u, row["where"] or "1=1", field_list(row)), f"{row['key']} ({nm}", None
    try:
        fe = features(*ask, bbox, f"{what})")
        if len(fe) < MAX_FEATURES:
            return fe, ""
        big = f"over {MAX_FEATURES:,} features in the box"
    except netfetch.Refused:
        raise
    except TooBig as e:
        big = str(e)
        if near is not None and not _alive(u):
            raise netfetch.FetchError(f"{e}, and it answers nothing else") from e
    except (netfetch.FetchError, netfetch.NetworkDown) as e:
        if near is None or isinstance(e, (BrokenLayerError, TooHeavy)) or not isinstance(e, LayerError) and not _alive(u):
            raise
        try:
            return features_near(*ask, near(), f"{what}, along the reaches)", True), \
                f"layer {nm}: the server can't answer for the whole box, read along the reaches; "
        except netfetch.Refused:
            raise
        except Exception:
            raise e
    try:
        if near is None:
            raise ValueError("no reaches given")
        return features_near(*ask, near(), f"{what}, along the reaches)", big.startswith("the server")), f"layer {nm}: {big}, read along the reaches; "
    except netfetch.Refused:
        raise
    except Exception as e:
        if big.startswith("the server"):
            raise
        return features(*ask, bbox, f"{what})", first=True) if fe is None else fe, \
            f"layer {nm}: kept to its first {MAX_FEATURES:,} features ({type(e).__name__}: not read along the reaches); "


# ---- Socrata datasets (data.oregon.gov/d/xxxx-xxxx): their rows, not a page about them (2026-12-25: Oregon's fire starts,
# asked for as an ArcGIS layer, were never read) ----
SOCRATA = re.compile(r"^https?://([^/]+)/(?:.*/)?d/(\w{4}-\w{4})/?$")
SOCRATA_PAGE = 5000
SOCRATA_GEO = ("point", "multipoint", "line", "multiline", "polygon", "multipolygon", "location")


def is_socrata(url):
    return bool(SOCRATA.match(url.strip()))


def read_socrata(row, bbox):
    """A Socrata dataset's rows inside bbox (lon/lat), as read() gives a layer's features: by its place column, else by its
    latitude and longitude columns; one with neither is kept whole as a table (_keep_table)."""
    host, ds = SOCRATA.match(row["url"].strip()).groups()
    W, S, E, N = bbox
    f = lambda path, **kw: netfetch.fetch("GET", f"https://{host}/{path}", headers=UA, timeout=120, **kw).json()

    def fetch():
        meta = f(f"api/views/{ds}.json")
        cols = {c["fieldName"]: c.get("dataTypeName") for c in meta.get("columns", [])}
        geo = next((c for c, t in cols.items() if t in SOCRATA_GEO), None)
        num = [next((c for c, t in cols.items() if t == "number" and re.match(k, c, re.I)), None) for k in ("lat", "lon|lng")]
        where = row["where"]
        if geo:
            where = f"within_box({geo}, {N}, {W}, {S}, {E})" + (f" AND ({where})" if where else "")
        elif all(num):
            where = f"{num[0]} between {S} and {N} AND {num[1]} between {W} and {E}" + (f" AND ({where})" if where else "")
        rows, page = [], None
        while page is None or len(page) == SOCRATA_PAGE and len(rows) < MAX_FEATURES:
            page = f(f"resource/{ds}.json", params={"$limit": SOCRATA_PAGE, "$offset": len(rows), "$order": ":id",
                                                    **({"$where": where} if where else {}),
                                                    **({"$select": field_list(row)} if row["fields"] else {})})
            rows += page
        return dict(name=meta.get("name") or ds, geo=geo, num=num if all(num) else None, rows=rows)
    try:
        got = _kept(f"stored-socrata-{netfetch.key(host, ds, row['where'], row['fields'], *bbox)}", fetch, row["key"])
    except Exception as e:
        return None, f"not read ({type(e).__name__}: {str(e)[:120]})"
    df, geo = pd.DataFrame(got["rows"]), got["geo"]
    if not len(df):
        return gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326), "no feature inside the study area"
    if geo in df:
        def shape(v):
            if not isinstance(v, dict):
                return None
            if "coordinates" in v:
                return shapely.geometry.shape(v)
            return shapely.Point(float(v["longitude"]), float(v["latitude"])) if v.get("longitude") else None
        g = gpd.GeoDataFrame(df.drop(columns=geo), geometry=[shape(v) for v in df[geo]], crs=4326)
        g = g[g.geometry.notna()].reset_index(drop=True)
    elif got["num"] and set(got["num"]) <= set(df):
        g = _points(df, *got["num"])
    else:
        return _keep_table(df, row["key"])
    g = g[[c for c in g.columns if c == "geometry" or not g[c].map(lambda v: isinstance(v, (list, dict))).any()]]
    g["_layer"] = got["name"][:40]
    full = f"layer {got['name']}: kept to its first {MAX_FEATURES:,} features; " if len(df) >= MAX_FEATURES else ""
    return g, full or ("" if len(g) else "no feature inside the study area")


def read(row, bbox, near=None):
    """One registry row's features inside bbox (lon/lat) as a GeoDataFrame in EPSG:4326 with a `_layer` column; ([], why)
    when nothing could be read. `near`: a function giving near_shapes() of the map's reaches; a layer with MAX_FEATURES
    or more inside the box, or one whose server can't answer for the whole box, is then read along the reaches, whole."""
    if is_socrata(row["url"]):
        return read_socrata(row, bbox)
    parts, why = [], ""
    try:
        layers = _layers(row["url"].strip() + (f"/{row['layer']}" if row["layer"] else ""))
    except Exception as e:
        return None, f"service not listed ({type(e).__name__}: {str(e)[:120]})"
    down, mute, lost, bare = 0, 0, 0.0, []
    for n_done, (u, nm, kind) in enumerate(layers):
        if kind == NO_QUERY:
            why += f"layer {nm}: not read, its server only draws it (queries switched off); "
            continue
        if kind != "Feature Layer":
            why += f"layer {nm}: {kind} (not a feature layer: the raster reader's); "
            continue
        if down >= DOWN_AFTER or lost > BUDGET_S and mute >= DOWN_AFTER:   # a service that answers nothing: each further layer would wait out
            left = sum(k == "Feature Layer" for _u, _n, k in layers[n_done:])      # its 20 minutes twice (2026-12-23:
            why += "FetchError: " + (f"{DOWN_AFTER} layers in a row" if down >= DOWN_AFTER else f"{lost / 60:.0f} minutes") + \
                   f" gave no usable answer, the other {left} not asked; "
            break                                   # one Washington Ecology service held or_cascades' run over 3 hours)
        t0 = time.time()
        try:
            fe, said = _whole(u, nm, row, bbox, near)
            why += said
            down = 0
        except Exception as e:
            why += f"layer {nm}: " + (f"not read, {e}; " if isinstance(e, TooHeavy) else f"{type(e).__name__}; ")
            lost += time.time() - t0                # (an error is an answer: 25 of that service's 28 layers were never
            mute += not isinstance(e, LayerError)
            down = 0 if isinstance(e, LayerError) or _alive(u) else down + 1           # asked, after three broken ones)
            continue
        if fe:
            g = _gdf(fe)
            g["_layer"] = nm
            no = g.geometry.isna()
            if no.any():        # (a server that hides its shapes answers with the features' words alone: five services of
                why += f"layer {nm}: the server sends no shape for {no.sum():,} of its {len(g):,} features; "     # California's
                bare.append(pd.DataFrame(g[no].drop(columns="geometry")))      # and Oregon's stood as "0 features" on five maps)
            if not no.all():
                parts.append(g[~no])
    if bare and not parts:
        g, said = _keep_table(pd.concat(bare, ignore_index=True), row["key"])
        return g, why + said
    if not parts:
        return gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326), why or "no feature inside the study area"
    g = pd.concat(parts, ignore_index=True)
    return gpd.GeoDataFrame(g, crs=4326), why


# Fields that name the private person a land case belongs to: Alaska DNR's "customer" (its whole name, last, first and
# middle), on nearly every land layer it serves, Native allotments among them. Never stored: a layer keeps its case number,
# kind and status. The state's labels don't repeat the name (464 records of four layers looked at, 2026-12-28).
PERSON_FIELDS = re.compile(r"(?i)^cstmr(nm|lstnm|frstn|mddln)$")


def without_people(g):
    """A layer's features without the fields that name a private person (PERSON_FIELDS); None stays None."""
    return g if g is None else g.drop(columns=[c for c in g.columns if PERSON_FIELDS.match(str(c))])


def _filled(c):
    """Which values of a column say something: not missing and not blank."""
    return c.notna() & ~c.astype(str).str.strip().isin(["", "None", "nan", "<Null>"])


def whole(s):
    """Labels that a number's way of being written left as "2013.0" or "49.0 2011", without the ".0"."""
    return s.str.replace(r"^(-?\d+)\.0(?= \d{4}$|$)", r"\1", regex=True)


def _label_layer(g):
    cols = [c for c in g.columns if c not in ("geometry", "_layer")]
    nc = next((c for c in cols if NAME_RE.search(c) and _filled(g[c]).any()), None)
    yc = next((c for c in cols if YEAR_RE.search(c) and _filled(g[c]).any()), None)
    nm = g[nc].astype(str).str.strip().str[:40].where(_filled(g[nc]), "") if nc else pd.Series("", index=g.index)
    if yc is not None:
        y = g[yc]
        if pd.api.types.is_numeric_dtype(y) and y.dropna().abs().max() > 1e11:      # epoch milliseconds
            y = pd.to_datetime(y, unit="ms", errors="coerce").dt.year
        yr = y.astype(str).str[:4].where(_filled(y), "")
    else:
        yr = pd.Series("", index=g.index)
    return whole((nm + " " + yr).str.strip())


def _label(g):
    """A name and a year for each feature, from the first fields of its layer that look like those and hold something. A
    service's layers have fields of their own: one column for all of them left the others nameless (Vermont's watersheds,
    2026-12-25)."""
    g = g.reset_index(drop=True)
    if "_layer" not in g.columns or g["_layer"].nunique(dropna=False) < 2:
        return _label_layer(g)
    return pd.concat([_label_layer(p) for _, p in g.groupby("_layer", dropna=False, sort=False)]).sort_index()


PIECE_PTS = 2000        # a shape with more points than this is cut into tiles before it meets the reaches


def _pieces(geom, box):
    """`geom` inside box (x0, y0, x1, y1) as pieces of at most PIECE_PTS points, by halving the box: together they are
    the shape there, so what a reach touches and how near it is stay the same. A nationwide shape (BLM's private land,
    one feature of millions of points) against every reach took over 20 minutes whole (2026-12-23)."""
    out, todo = [], [(geom, box, 0)]
    while todo:
        g, (x0, y0, x1, y1), deep = todo.pop()
        try:
            c = shapely.clip_by_rect(g, x0, y0, x1, y1)
        except shapely.errors.GEOSException:            # a shape the clip can't take stays as it is
            out.append(g)
            continue
        if c.is_empty:
            continue
        if shapely.get_num_coordinates(c) <= PIECE_PTS or deep >= 16:
            out.append(c)
        elif x1 - x0 >= y1 - y0:
            m = (x0 + x1) / 2
            todo += [(c, (x0, y0, m, y1), deep + 1), (c, (m, y0, x1, y1), deep + 1)]
        else:
            m = (y0 + y1) / 2
            todo += [(c, (x0, y0, x1, m), deep + 1), (c, (x0, m, x1, y1), deep + 1)]
    return out


def _cut_large(f, bounds):
    """The rows of f with the large shapes cut into pieces inside bounds; `_f` numbers the feature a row came from."""
    f = f.assign(_f=np.arange(len(f)))
    big = shapely.get_num_coordinates(f.geometry.values) > PIECE_PTS
    if not big.any():
        return f
    x0, y0, x1, y1 = bounds
    box = (x0 - 2 * TOUCH_M, y0 - 2 * TOUCH_M, x1 + 2 * TOUCH_M, y1 + 2 * TOUCH_M)
    rows = [(lb, n, p) for lb, n, g in zip(f._label[big], f._f[big], f.geometry[big]) for p in _pieces(g, box)]
    cut = gpd.GeoDataFrame(dict(_label=[r[0] for r in rows], _f=[r[1] for r in rows]), geometry=[r[2] for r in rows],
                           crs=f.crs)
    return gpd.GeoDataFrame(pd.concat([f[~big], cut], ignore_index=True), geometry="geometry", crs=f.crs)


def along(reaches, feats):
    """Per reach (sid): how many features lie within TOUCH_M, and the nearest one's label (where several are as near, the
    first that has one: basins lie one over another, and a nameless one must not hide the name)."""
    if not len(feats):
        return pd.DataFrame({"sid": reaches.sid, "n": 0, "what": ""})
    f = feats.to_crs(reaches.crs)
    f = f.assign(_label=_label(feats).values)[["_label", "geometry"]]
    f = _cut_large(f[~f.geometry.is_empty], reaches.total_bounds)
    j = gpd.sjoin_nearest(reaches[["sid", "geometry"]], f, how="inner", max_distance=TOUCH_M, distance_col="_d")
    cnt = gpd.sjoin(reaches[["sid", "geometry"]].assign(geometry=reaches.geometry.buffer(TOUCH_M)), f, how="inner",
                    predicate="intersects").groupby("sid")._f.nunique()
    j["_blank"] = j._label == ""
    nearest = j.sort_values(["_d", "_blank", "_f"]).drop_duplicates("sid").set_index("sid")["_label"]
    out = pd.DataFrame({"sid": reaches.sid.values})
    out["n"] = out.sid.map(cnt).fillna(0).astype(int)
    out["what"] = out.sid.map(nearest).fillna("")
    return out


# ---- raster services (ArcGIS ImageServer): the value under each reach's midpoint ----
SAMPLE_BATCH = 400
STACK_ASKS = 3          # points a batch at which the rasters lying there are counted, where the catalogue can't be asked


def is_image(url):
    return bool(re.search(r"/ImageServer/?$", url.strip()))


def sample_image(url, pts_lonlat, what):
    """Value of an ImageServer at each (lon, lat) via getSamples (first value of the mosaic); NaN where the server has
    none. Batches POSTed through netfetch. Returns (values, failed_batches).

    Three things a mosaic of many rasters does, without saying so in its answer:
    - it opens at most 20 rasters a request and leaves out the points on the others (Oregon's 2024 imagery, 2026-12-24:
      189 of a batch of 400 answered, all 400 in three asks). So the points left out are asked again until an ask
      brings none.
    - where more rasters than its limit lie over the same ground (41 yearly burn severity maps, limit 20) asking again
      opens the same ones: 90 burned reaches of a batch, 106 with all years. So where the catalogue has more rasters
      under a batch than the service opens, the points still without a value are asked raster group by raster group.
      A catalogue that answers no query (North Carolina's vegetation index, 2026-12-25: refused for every point, those
      with a value too, so each batch reaching over the state line counted as failed) leaves `identify` to say, at
      STACK_ASKS of those points, how many rasters lie there.
    - it answers error 400 to points that lie on no raster (the burn severity services), the same answer as for a
      service without getSamples. After an answer in the same batch that means the rest lie on none. For a whole batch,
      one point known to have a value goes in front: answered then, the batch has been read; still not, it has failed."""
    json = __import__("json")
    P = [[float(x), float(y)] for x, y in pts_lonlat]
    out, answered = np.full(len(P), np.nan), np.zeros(len(P), bool)
    base, seen = url.rstrip("/"), []        # seen: a point with a value and the raster it came from

    def ask(idx, front=None, rasters=None):
        """One request for the points `idx` (of these rasters only): how many of them it answered (their values in
        `out`), "none" for an error 400, None when the server gave no usable answer."""
        geom = {"points": ([front] if front else []) + [P[i] for i in idx], "spatialReference": {"wkid": 4326}}
        data = dict(geometry=json.dumps(geom), geometryType="esriGeometryMultipoint", returnFirstValueOnly="true", f="json")
        if rasters:
            data["mosaicRule"] = json.dumps({"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": rasters})
        for _ in range(3):
            try:
                js = netfetch.fetch("POST", f"{base}/getSamples", headers=UA, timeout=180, data=data).json()
                if "samples" in js:
                    n = 0
                    for s in js["samples"]:
                        k, v = s["locationId"] - bool(front), s.get("value")
                        if k < 0:
                            continue
                        n += not answered[idx[k]]
                        answered[idx[k]] = True
                        if v in (None, "NoData", ""):
                            continue
                        try:
                            out[idx[k]] = float(str(v).split(" ")[0])
                        except ValueError:
                            continue
                        if not seen and s.get("rasterId") is not None:
                            seen.append((idx[k], s["rasterId"]))
                    return n
                if (js.get("error") or {}).get("code") == 400:       # an answer, and the same one however often asked
                    return "none"
            except Exception:
                pass
            netfetch.wait(3, url)
        return None

    def read(i):
        """The batch from point i on; True when the server has answered for all of it."""
        some = bool(answered[i:i + SAMPLE_BATCH].any())
        while True:
            idx = [j for j in range(i, min(i + SAMPLE_BATCH, len(P))) if not answered[j]]
            if not idx:
                return True
            n = ask(idx)
            if n == "none" and not some:
                k = np.flatnonzero(np.isfinite(out))
                n = ask(idx, P[k[0]]) if len(k) else None
                if n == "none":
                    n = None
            if n is None:
                return False
            if n in (0, "none"):
                return True
            some = True

    left = [i for i in range(0, len(P), SAMPLE_BATCH) if not read(i)]
    if left and np.isfinite(out).any():
        left = [i for i in left if not read(i)]

    def told(method, u, tries=3, **kw):
        """The service's JSON answer, asked up to `tries` times; None when it gave none or an error."""
        for k in range(tries):
            if k:
                netfetch.wait(3, url)
            try:
                js = netfetch.fetch(method, u, headers=UA, timeout=180, **kw).json()
                if "error" not in js:
                    return js
            except Exception:
                pass
        return None

    mute = []               # the batches the catalogue gave no answer for: after the first, one try each

    def catalogue():
        """(rasters the service opens a request, the filter for its own rasters) of a mosaic; None for a single raster,
        False when the service didn't say."""
        js = told("GET", base, params={"f": "json"})
        if js is None:
            return False
        if not js.get("maxMosaicImageCount") or "Catalog" not in str(js.get("capabilities")):
            return None
        own = any(str(f.get("name")).lower() == "category" for f in js.get("fields") or [])       # not the overviews
        return int(js["maxMosaicImageCount"]), "Category = 1" if own else "1=1"

    def few(idx, limit):
        """Whether fewer rasters lie over the points `idx` than the service opens, by identify at some of them."""
        for j in sorted({idx[k] for k in np.linspace(0, len(idx) - 1, STACK_ASKS).astype(int)}):
            js = told("GET", f"{base}/identify", params=dict(
                geometry=json.dumps({"x": P[j][0], "y": P[j][1], "spatialReference": {"wkid": 4326}}),
                geometryType="esriGeometryPoint", returnGeometry="false", returnCatalogItems="true", f="json"))
            over = ((js or {}).get("catalogItems") or {}).get("features")
            if over is None or len(over) >= limit:
                return False
        return True

    def stacked(i, limit, where):
        """The batch's points without a value, asked of every raster under them; True when all were asked."""
        idx = [j for j in range(i, min(i + SAMPLE_BATCH, len(P))) if not np.isfinite(out[j])]
        if not idx:
            return True
        geom = {"points": [P[j] for j in idx], "spatialReference": {"wkid": 4326}}
        js = told("POST", f"{base}/query", 1 if mute else 3, data=dict(
            where=where, geometry=json.dumps(geom), geometryType="esriGeometryMultipoint", inSR=4326,
            spatialRel="esriSpatialRelIntersects", returnIdsOnly="true", f="json"))
        if js is None:
            mute.append(i)
            return few(idx, limit)
        ids = sorted(js.get("objectIds") or [])
        if len(ids) <= limit:
            return True
        if not seen:
            return False
        k, ras = seen[0]                        # does it take a raster list? The known point must come back from its own raster
        answered[k] = False
        n = ask([k], rasters=[ras])
        answered[k] = True
        if n != 1:
            return False
        for g in range(0, len(ids), limit):
            idx = [j for j in idx if not np.isfinite(out[j])]
            if idx and ask(idx, rasters=ids[g:g + limit]) is None:
                return False
        return True

    c = catalogue() if np.isfinite(out).any() else None
    if c is False:              # one raster or a mosaic: not known, so not known to be whole
        left = left or [0]
    elif c:
        left += [i for i in range(0, len(P), SAMPLE_BATCH) if i not in left and not stacked(i, *c)]
    return out, len(left)


EXPORT_NODATA = -9999


def export_sample(url, pts_lonlat, what, px=4000):
    """For services without getSamples (mosaic datasets): one exportImage of the points' box as a TIFF in lon/lat, the
    value read under each point locally. At most px x px cells (a 100 km box is about 25 m cells). The picture is asked
    for with a NoData value of its own: without one a server fills the cells outside its survey with plain 0 and names no
    NoData, and Homer's 2019 lidar, 12 x 7 miles, stood as "0.0" on 15,466 of Kenai's 15,551 reaches (2026-12-28)."""
    import io, rasterio
    P = np.array(pts_lonlat)
    W, S, E, N = P[:, 0].min() - 1e-3, P[:, 1].min() - 1e-3, P[:, 0].max() + 1e-3, P[:, 1].max() + 1e-3
    cells = min(px, 4000)
    asp = (N - S) / max(1e-9, (E - W) * np.cos(np.radians((N + S) / 2)))
    w, h = (cells, max(1, int(cells * asp))) if asp <= 1 else (max(1, int(cells / asp)), cells)
    r = netfetch.fetch("GET", f"{url.rstrip('/')}/exportImage", headers=UA, timeout=600, tries=3,
                       params=dict(bbox=f"{W},{S},{E},{N}", bboxSR=4326, imageSR=4326, size=f"{w},{h}", format="tiff",
                                   interpolation="RSP_NearestNeighbor", f="image", pixelType="F32", noData=EXPORT_NODATA,
                                   noDataInterpretation="esriNoDataMatchAny"))
    with rasterio.open(io.BytesIO(r.content)) as src:
        v = np.array([x[0] for x in src.sample([(x, y) for x, y in pts_lonlat])], dtype=float)
        nd = src.nodata
    for x in (EXPORT_NODATA, nd):
        if x is not None:
            v[v == x] = np.nan
    return v


# ---- tiled imagery services (registry column `how` = tiles): TilesOnly services answer no getSamples or export; their
# LERC tiles are read at one level and the cells under the reaches taken from them (2026-12-16) ----
TILE_RES_M = 100        # the finest level not finer than this (30 m services: level 5, 120 m)
TILE_PAUSE_S = 0.25


def sample_tiles(url, pts_lonlat, what):
    """Value of a tiles-only ImageServer at each (lon, lat). One cached copy per layer and set of tiles (netfetch.py).
    Returns (values with NaN where the raster has none, a note: the level read, the codes' table if the service has
    one, tiles that failed)."""
    import base64, json, lerc
    url = url.rstrip("/")
    info = _info(url, f"{url} (its tiles)")
    ti = info["tileInfo"]
    wkid = ti["spatialReference"].get("latestWkid", ti["spatialReference"].get("wkid"))
    if ti["format"].upper() != "LERC2D" or not wkid:
        raise ValueError(f"tiles not LERC ({ti['format']})")
    lods = [l for l in ti["lods"] if l["resolution"] >= TILE_RES_M] or ti["lods"][:1]
    lod = min(lods, key=lambda l: l["resolution"])
    P = np.array(pts_lonlat, dtype=float).reshape(-1, 2)
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, wkid, always_xy=True).transform(P[:, 0], P[:, 1])
    x, y = np.asarray(x), np.asarray(y)
    size, res = ti["rows"], lod["resolution"]
    cx = np.floor((x - ti["origin"]["x"]) / res).astype(int)
    cy = np.floor((ti["origin"]["y"] - y) / res).astype(int)
    tiles = sorted(set(zip((cy // size).tolist(), (cx // size).tolist())))

    def fetch():
        got = {}
        for row, col in tiles:
            u = f"{url}/tile/{lod['level']}/{row}/{col}"
            r = netfetch.fetch("GET", u, headers=UA, timeout=120, ok=lambda r: r.ok or r.status_code == 404)
            got[f"{row}/{col}"] = base64.b64encode(r.content).decode() if r.ok else ""
            netfetch.wait(TILE_PAUSE_S, url)
        return got
    got = _kept(f"stored-tiles-{netfetch.key(url, lod['level'], *[v for t in tiles for v in t])}", fetch, what)
    out, bad = np.full(len(P), np.nan), 0
    for row, col in tiles:
        blob = base64.b64decode(got.get(f"{row}/{col}", ""))
        if not blob:                                   # no tile there: no data
            continue
        err, data, mask = lerc.decode(blob)[:3]
        if err:
            bad += 1
            continue
        i = np.where((cy // size == row) & (cx // size == col))[0]
        v = data[cy[i] % size, cx[i] % size].astype(float)
        if mask is not None:
            v[~np.asarray(mask, bool)[cy[i] % size, cx[i] % size]] = np.nan
        out[i] = v
    note = f"level {lod['level']} ({res:.0f} m tiles, {len(tiles)})" + (f"; {bad} tiles not decoded" if bad else "")
    return out, note


def tile_table(url):
    """The raster attribute table of a tiled service (what its codes mean), or None."""
    try:
        js = netfetch.fetch("GET", f"{url.rstrip('/')}/rasterAttributeTable", headers=UA, timeout=120,
                            params=dict(f="json")).json()
        return [f["attributes"] for f in js["features"]] or None
    except Exception:
        return None


# ---- map pictures of a classed raster (registry column `how` = colours): a MapServer raster layer answers no query, so
# the server draws it over the reaches, and each colour drawn is named by asking identify at a few pixels of it
# (2026-12-16; NC's habitat scores, whose legend swatches come back blank) ----
DRAW_PX = 4096          # pixels per side of one drawn square (the server's largest), DRAW_RES_M each
DRAW_RES_M = 30         # coarser drawings blend the classes' places: a pixel's colour then names another cell's value
INNER = 2               # a colour is named only at pixels this far inside a patch of it
MAX_COLOURS = 40        # more means the drawing is blended, not classed
OVERVIEW = "an overview picture"      # (audit/scripts/inventory_settle.py takes a layer with this note as looked at)


def sample_colours(url, layer, pts_lonlat, what):
    """Class of one raster layer of a MapServer at each (lon, lat). Returns (codes, what each code is as identify names
    it at up to 5 of its pixels, a note). NaN where nothing is drawn."""
    import base64, io, collections
    from PIL import Image
    from pyproj import Transformer
    url = url.rstrip("/")
    P = np.array(pts_lonlat, dtype=float).reshape(-1, 2)
    # a layer has a range of scales it is drawn at: outside it the server answers a blank picture, which would read as
    # "nothing here" (31 Forest Service overview copies of flow and temperature layers, 2026-12-25)
    lay = netfetch.fetch("GET", f"{url}/{layer}", headers=UA, timeout=90, tries=3, params=dict(f="json")).json()
    if "error" in lay:
        raise ValueError(f"the layer's own page answers an error: {str(lay['error'])[:80]}")
    scale, far, near = DRAW_RES_M / 0.0254 * 96, float(lay.get("minScale") or 0), float(lay.get("maxScale") or 0)
    if near and scale < near:
        return np.full(len(P), np.nan), [], f"{OVERVIEW}: its server draws it only when zoomed out past 1:{near:,.0f}"
    if far and scale > far:
        raise ValueError(f"drawn only when zoomed in past 1:{far:,.0f}, our squares are 1:{scale:,.0f}")
    x, y = Transformer.from_crs(4326, 3857, always_xy=True).transform(P[:, 0], P[:, 1])
    x, y = np.asarray(x), np.asarray(y)
    side = DRAW_PX * DRAW_RES_M
    tx, ty = np.floor(x / side).astype(int), np.floor(y / side).astype(int)
    squares = sorted(set(zip(tx.tolist(), ty.tolist())))
    col = np.clip(((x - tx * side) / DRAW_RES_M).astype(int), 0, DRAW_PX - 1)
    row = np.clip((((ty + 1) * side - y) / DRAW_RES_M).astype(int), 0, DRAW_PX - 1)

    def fetch():
        got = {}
        for i, j in squares:
            r = netfetch.fetch("GET", f"{url}/export", headers=UA, timeout=600, tries=3,
                               params=dict(bbox=f"{i * side},{j * side},{(i + 1) * side},{(j + 1) * side}", bboxSR=3857,
                                           imageSR=3857, size=f"{DRAW_PX},{DRAW_PX}", layers=f"show:{layer}",
                                           format="png32", transparent="true", f="image"))
            if not r.content.startswith(b"\x89PNG"):
                raise ValueError("export did not answer a PNG")
            got[f"{i}/{j}"] = base64.b64encode(r.content).decode()
            netfetch.wait(TILE_PAUSE_S, url)
        return got
    got = _kept(f"stored-colours-{netfetch.key(url, layer, *[v for t in squares for v in t])}", fetch, what)
    rgb, inner = np.full(len(P), -1, dtype=np.int64), collections.defaultdict(list)     # colour -> pixel centres
    for i, j in squares:
        img = np.array(Image.open(io.BytesIO(base64.b64decode(got[f"{i}/{j}"]))).convert("RGBA")).astype(np.int64)
        k = np.where((tx == i) & (ty == j))[0]
        px = img[row[k], col[k]]
        code = np.where(img[..., 3] > 0, (img[..., 0] << 16) | (img[..., 1] << 8) | img[..., 2], -1)
        rgb[k] = code[row[k], col[k]]
        same = np.ones(code.shape, dtype=bool)
        for d in range(1, INNER + 1):
            for ax in (0, 1):
                same &= (code == np.roll(code, d, ax)) & (code == np.roll(code, -d, ax))
        for c in np.unique(rgb[k][rgb[k] >= 0]).tolist():
            ys, xs = np.where(same & (code == c))
            for n in np.linspace(0, len(ys) - 1, min(5, len(ys))).astype(int):
                inner[c].append((i * side + (xs[n] + 0.5) * DRAW_RES_M, (j + 1) * side - (ys[n] + 0.5) * DRAW_RES_M))
    colours = sorted(set(rgb[rgb >= 0].tolist()))
    if len(colours) > MAX_COLOURS:
        raise ValueError(f"{len(colours)} colours drawn: not a classed picture")
    out, labels = np.full(len(P), np.nan), []
    for code, c in enumerate(colours):
        k = np.where(rgb == c)[0]
        out[k] = code
        seen = collections.Counter()
        found = inner[c]
        for n in np.linspace(0, len(found) - 1, min(5, len(found))).astype(int):
            px = found[n]
            try:
                js = netfetch.fetch("GET", f"{url}/identify", headers=UA, timeout=90, params=dict(
                    geometry=f"{px[0]},{px[1]}", geometryType="esriGeometryPoint", sr=3857, tolerance=0,
                    mapExtent=f"{px[0] - 500},{px[1] - 500},{px[0] + 500},{px[1] + 500}", imageDisplay="400,400,96",
                    layers=f"all:{layer}", returnGeometry="false", f="json")).json()
                a = js["results"][0]["attributes"]
                a = {k2.split(".")[-1].lower(): v for k2, v in a.items()}
                seen[", ".join(f"{f}={a[f]}" for f in ("final", "impervious") if f in a) or str(a.get("pixel value"))] += 1
            except Exception:
                pass
            netfetch.wait(TILE_PAUSE_S, url)
        labels.append(" | ".join(sorted(seen)) or "not named")
    return out, labels, f"drawn at {DRAW_RES_M} m ({len(squares)} squares), {len(colours)} colours"


# ---- tables of a service (registry column `how` = table): records with no shape of their own ----
# Fields that say who wrote or edited a record, or how to reach a person, and its free text (people are named there): not
# asked for unless the registry row names them.
STAFF_FIELDS = re.compile(r"(?i)observer|recorder|surveyor|crew|creator|created_?(by|user)|edited_?(by|user)|last_edit|editor|"
                          r"submit(ted)?_?by|entered_?by|contact|e_?mail|phone|first_?name|last_?name|full_?name|"
                          r"comment|remark|enter_more|^owner(_?name)?\d?$|^attention$")
_DEG = r"(?i)^(dec(imal)?_?(deg(rees)?)?_?)?%s(_?dd|_?wgs84|\d)?$"
LAT_FIELD, LON_FIELD = re.compile(_DEG % r"latt?i?(tude)?"), re.compile(_DEG % r"(lon|long|longitude|lng)")
MAX_PLACELESS = 20_000   # records of a table without a usable place, kept beside its points
NUMBERS = ("esriFieldTypeDouble", "esriFieldTypeSingle", "esriFieldTypeInteger", "esriFieldTypeSmallInteger")


def read_table(row, bbox):
    """The records of one table of an ArcGIS service (`layer`: its number), by pages, without shapes. A table with
    latitude and longitude fields is read inside bbox and comes as points; its records whose place is missing or can't be
    one (a longitude of 2018: KPB's fish passage list has its columns shifted) are kept beside them as a table, and a
    table without such fields is kept whole (_keep_table). `fields`: the columns kept, else all but those that name a
    person (STAFF_FIELDS, PERSON_FIELDS). `where` as ever."""
    u = f"{row['url'].strip().rstrip('/')}/{row['layer']}"
    W, S, E, N = bbox
    try:
        info = _info(u, f"{u} (its description)")
        fs = [f for f in info.get("fields") or [] if f.get("type") not in ("esriFieldTypeGeometry", "esriFieldTypeBlob", "esriFieldTypeRaster")]
        want = {f.strip().lower() for f in row["fields"].split(";") if f.strip()}
        names = [f["name"] for f in fs if (f["name"].lower() in want if want
                                           else not STAFF_FIELDS.search(f["name"]) and not PERSON_FIELDS.match(f["name"]))]
        if not names:
            return None, "not read (the table has none of the fields asked for)"
        num = {f["name"] for f in fs if f.get("type") in NUMBERS}
        la, lo = (next((n for n in names if rx.match(n) and n in num), None) for rx in (LAT_FIELD, LON_FIELD))
        oid = info.get("objectIdField") or next((f["name"] for f in fs if f.get("type") == "esriFieldTypeOID"), None)
        size = min(int(info.get("maxRecordCount") or 1000), 2000)

        def ask(where, **kw):
            return netfetch.fetch("POST", f"{u}/query", headers=UA, timeout=300, ok=lambda r: r.ok and "error" not in r.json(),
                                  data=dict(where=where, f="json", returnGeometry="false", **kw)).json()

        def pages(where, most):
            """The records of a filter, up to `most`, and how many the server counts."""
            total, got = ask(where, returnCountOnly="true").get("count") or 0, []
            while len(got) < min(total, most):
                js = ask(where, outFields=",".join(names), resultOffset=len(got), resultRecordCount=size, **({"orderByFields": oid} if oid else {}))
                page = [f["attributes"] for f in js.get("features", [])]
                if not page:
                    raise netfetch.FetchError(f"{u}: {len(got):,} of {total:,} records came, then none")
                got += page
            return dict(total=total, rows=got)
        mine = f"({row['where']})" if row["where"] else ""
        both = lambda x: f"{mine} AND {x}" if mine else x
        here = f"{la} >= {S:.5f} AND {la} <= {N:.5f} AND {lo} >= {W:.5f} AND {lo} <= {E:.5f}"
        lost = f"({la} IS NULL OR {lo} IS NULL OR {la} = 0 OR {lo} = 0 OR {la} > 90 OR {la} < -90 OR {lo} > 180 OR {lo} < -180)"

        def fetch():
            if not (la and lo):
                return dict(here=pages(mine or "1=1", MAX_FEATURES))
            return dict(here=pages(both(here), MAX_FEATURES), lost=pages(both(lost), MAX_PLACELESS))
        got = _kept(f"stored-table-{netfetch.key(u, row['where'], names, *bbox)}", fetch, row["key"])
    except Exception as e:                                          # noqa: BLE001 (as a file's: noted, never the end of the step)
        return None, f"not read ({type(e).__name__}: {str(e)[:120]})"
    h, bare = got["here"], got.get("lost") or dict(total=0, rows=[])
    df, why = pd.DataFrame(h["rows"]), ""
    if h["total"] > len(df):
        why = f"kept to its first {len(df):,} records of {h['total']:,}; "
    none = gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326)
    if not (la and lo):
        if not len(df):
            return none, "no record in the table"
        g, said = _keep_table(df, row["key"])
        return g, why + said
    if bare["total"]:
        _keep_table(pd.DataFrame(bare["rows"]), row["key"])
        why += f"{len(bare['rows']):,} of its {bare['total']:,} records without a usable place kept as a table; "
    if not len(df):
        return none, why + "no record inside the study area"
    g = _points(df, la, lo)
    g["_layer"] = str(info.get("name") or row["key"])[:40]
    return g, why


# ---- collections of an OGC API (registry column `how` = ogc): USGS's Water Data API, pygeoapi and ldproxy servers ----
OGC_PAGE = 5000
OGC_IDS = 40             # ids of another collection's items asked for at once (longer addresses are refused)


def read_ogc(row, bbox):
    """The items of one collection inside bbox. `url`: .../collections/<name>; `where`: its query parameters
    (parameter_code=00060&time=../2020-12-31); `fields`: the properties kept. `layer`: another collection of the server
    whose items in the box say which are wanted, and the parameter that takes their ids:
    "monitoring-locations?site_type_code=ST>monitoring_location_id" (USGS cancels a question for a box of field
    measurements after a minute, and answers for 40 sites within a second, 2026-12-28). Every page is followed ("next")
    until the server names no more; past MAX_FEATURES no more is asked, and the note says so."""
    from urllib.parse import parse_qsl
    base = re.sub(r"/items/?$", "", row["url"].strip().rstrip("/"))
    want = ";".join(f.strip() for f in row["fields"].split(";") if f.strip())
    by, _, takes = row["layer"].strip().partition(">")
    inside = ",".join(f"{v:.4f}" for v in bbox)

    def items(u, room, **q):
        """(every item of a question, whether the server had more than `room`)."""
        out, q = {}, dict(q, limit=OGC_PAGE, f="json")
        while u:
            js = netfetch.fetch("GET", u, headers={**UA, **netfetch.usgs_key(u)}, timeout=120, params=q,
                                ok=lambda r: r.ok and "features" in r.json()).json()
            page = js["features"]
            out.update({f.get("id") or f"-{len(out) + i}": f for i, f in enumerate(page)})
            u = next((l.get("href") for l in js.get("links") or [] if l.get("rel") == "next"), None) if page else None
            q = None                                     # (USGS names a next page after the last one too: an empty one ends it)
            if u and len(out) >= room:
                return out, True
        return out, False

    def fetch():
        ask = dict(parse_qsl(row["where"]), **({"properties": want.replace(";", ",")} if want else {}))
        if not by:
            got, more = items(f"{base}/items", MAX_FEATURES, bbox=inside, **ask)
            return dict(more=more, features=list(got.values()))
        name, _, q = by.partition("?")
        ids, more = items(f"{base.rsplit('/', 1)[0]}/{name}/items", MAX_FEATURES, bbox=inside, **dict(parse_qsl(q)))
        at, ids, got = {k: f.get("geometry") for k, f in ids.items()}, sorted(ids), {}
        for k in range(0, len(ids), OGC_IDS):
            if len(got) >= MAX_FEATURES:
                more = True
                break
            some, m = items(f"{base}/items", MAX_FEATURES - len(got), **{takes: ",".join(ids[k:k + OGC_IDS])}, **ask)
            got.update(some)
            more |= m
        fe = [f if f.get("geometry") else dict(f, geometry=at.get((f.get("properties") or {}).get(takes))) for f in got.values()]
        return dict(more=more, features=fe)
    try:
        got = _kept(f"stored-ogc-{netfetch.key(base, by, row['where'], want, *bbox)}", fetch, row["key"])
    except Exception as e:                                          # noqa: BLE001
        return None, f"not read ({type(e).__name__}: {str(e)[:120]})"
    fe = got["features"]
    if not fe:
        return gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326), "no feature inside the study area"
    g = _gdf([dict(f, properties=dict(f.get("properties") or {}, id_=f.get("id"))) for f in fe])
    lost = int(g.geometry.isna().sum())
    g = g[g.geometry.notna()].reset_index(drop=True)
    g = g[[c for c in g.columns if c == "geometry" or not g[c].map(lambda v: isinstance(v, (list, dict))).any()]]
    g["_layer"] = base.rsplit("/", 1)[-1][:40]
    return g, (f"kept to its first {len(fe):,} records; " if got["more"] else "") + (f"{lost:,} records without a place left out; " if lost else "")


# ---- files and station lists (registry column `how` = file): one download of the whole list, cut to the area here ----
NEAR_M = 25_000         # a reach's nearest station of a list counts to this far


def _points(df, lat, lon):
    la, lo = pd.to_numeric(df[lat], errors="coerce"), pd.to_numeric(df[lon], errors="coerce")
    ok = la.notna() & lo.notna()
    return gpd.GeoDataFrame(df[ok].copy(), geometry=gpd.points_from_xy(lo[ok], la[ok]), crs=4326)


def _vector_layers(content, ext, bbox):
    """Every layer of a vector file (a zip may hold shapefiles, GeoPackages or a geodatabase) cut to bbox, in EPSG:4326,
    with the layer's name in `_part`; tables with no place are skipped (the file keeps them)."""
    import tempfile, zipfile, pyogrio
    parts = []
    with tempfile.TemporaryDirectory() as d:
        p = f"{d}/f{ext}"
        open(p, "wb").write(content)
        src = [p]
        if ext == ".zip":
            with zipfile.ZipFile(p) as z:
                z.extractall(f"{d}/x")                      # zipfile drops absolute paths and '..' itself
            src = []
            for dd, sub_, files in os.walk(f"{d}/x"):
                src += [f"{dd}/{x}" for x in sub_ if x.lower().endswith(".gdb")]
                src += [f"{dd}/{x}" for x in files if not x.startswith("._") and
                        x.lower().endswith((".shp", ".gpkg", ".geojson", ".kml"))]
        for s in src:
            for name, _ in pyogrio.list_layers(s):
                try:
                    g = gpd.read_file(s, layer=name)
                except ValueError as e:            # a time of day no clock shows (60 s), as a table of the lower LA River holds
                    if "must be in" not in str(e):
                        raise
                    i = pyogrio.read_info(s, layer=name)          # (read without its times)
                    g = gpd.read_file(s, layer=name, columns=[
                        c for c, t in zip(i["fields"], i["ogr_types"]) if t not in ("OFTTime", "OFTDateTime")])
                if "geometry" not in g or g.geometry.isna().all():
                    continue
                g = g.set_crs(4326) if g.crs is None else g.to_crs(4326)
                g = g.cx[bbox[0]:bbox[2], bbox[1]:bbox[3]]
                if len(g):
                    parts.append(g.assign(_part=name))
    if not parts:
        return gpd.GeoDataFrame({"_part": []}, geometry=[], crs=4326)
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)


def _keep_table(df, key):
    """A table that has no coordinates (a site list keyed by names, a measurement table): written whole to
    MAP_OUT/context/stored/<key>_table.csv.gz, no feature on the map; the note says what it holds."""
    from config import MAP_OUT
    os.makedirs(f"{MAP_OUT}/context/stored", exist_ok=True)
    df.to_csv(f"{MAP_OUT}/context/stored/{key}_table.csv.gz", index=False)
    cols = ", ".join(map(str, df.columns[:8])) + (" ..." if df.shape[1] > 8 else "")
    return gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326), f"table without coordinates kept whole: {len(df):,} rows x {df.shape[1]} columns ({cols})"


DRIVE_FILES = "/Volumes/Extreme/Claude/Fishing/downloads"   # files too big to pull through netfetch, saved once


def is_saved(row):
    """Whether a row reads a file saved on this machine (_drive_file), not a server: only the Mac has these files."""
    return (row.get("how") or "").strip() == "file" and bool((row.get("layer") or "").strip())


def _drive_file(row, bbox):
    """A `file` row with a path in `layer` (under DRIVE_FILES): a zipped shapefile, a zipped file geodatabase, a
    geodatabase folder or a GeoPackage saved there once, read by box from disk (a zip is read in place, never unpacked). A geodatabase
    needs its layer name after the path: `<path>::<layer>`. Where the drive or the file is not there, the layer is not
    read."""
    import zipfile
    from shapely.geometry import box
    path, _, lname = row["layer"].strip().partition("::")
    if path.startswith("@fetched/"):        # a file the user fetched by hand (tools/fetchdesk): <state>/<id>/<file> in userfiles.ROOT
        import userfiles
        path = os.path.join(userfiles.ROOT, path[len("@fetched/"):])
    else:
        path = os.path.join(os.environ.get("STORED_FILES") or DRIVE_FILES, path)
    if not os.path.exists(path):
        return None, f"not read (no copy at {path})"
    try:
        src, name = path, None
        if os.path.isfile(path) and path.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
            gdb = None                               # the .gdb folder, at the top or one folder down
            for n in names:
                parts = n.split("/")
                k = next((j for j, x in enumerate(parts[:-1]) if x.lower().endswith(".gdb")), None)
                if k is not None:
                    gdb = "/".join(parts[:k + 1])
                    break
            if gdb:
                src = f"/vsizip/{path}/{gdb}"
            else:
                shp = next(n for n in names if n.lower().endswith(".shp"))
                src, name = f"zip://{path}!{shp}", os.path.basename(shp)
        elif os.path.isfile(path) and path.lower().endswith((".gpkg", ".shp", ".geojson")):
            name = lname or os.path.basename(path)
        elif not (os.path.isdir(path) and path.lower().endswith(".gdb")):
            return None, f"not read ({os.path.basename(path)} is neither a zip, a .gdb folder nor a .gpkg/.shp/.geojson file)"
        if name is None:
            if not lname:
                return None, "not read (a geodatabase row needs '<path>::<layer>' in `layer`)"
            name = lname
        g = gpd.read_file(src, layer=lname or None, bbox=gpd.GeoSeries([box(*bbox)], crs=4326)).to_crs(4326)
    except Exception as e:
        return None, f"not read ({type(e).__name__}: {str(e)[:120]})"
    g["_layer"] = name[:40]
    return g, "" if len(g) else "no feature inside the study area"


def _shapefile(url):
    """A shapefile lying open on a server, as one zip of its parts (the index, table and projection beside the .shp)."""
    import io, zipfile
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for ext in (".shp", ".shx", ".dbf", ".prj"):
            u = re.sub(r"(?i)\.shp$", ext, url)
            z.writestr(u.rsplit("/", 1)[-1], netfetch.fetch("GET", u, headers=UA, timeout=600).content)
    return out.getvalue()


def _heights(g):
    """The lowest and highest height of each feature drawn with heights (a breakline: the water's level), as columns."""
    z = [shapely.get_coordinates(x, include_z=True)[:, 2] if x is not None and shapely.has_z(x) else np.array([np.nan]) for x in g.geometry.values]
    if any(np.isfinite(v).any() for v in z):
        g["z_low"], g["z_high"] = [np.round(np.nanmin(v), 2) if np.isfinite(v).any() else np.nan for v in z], [
            np.round(np.nanmax(v), 2) if np.isfinite(v).any() else np.nan for v in z]
    return g


def _read_files(row, bbox, urls):
    """read_file() of each file a pattern names, as one layer: all of them, or none (a failed one is named; those read are
    kept, so the next run asks only for the rest)."""
    parts = []
    for u in urls:
        g, why = read_file({**row, "url": u}, bbox)
        if g is None:
            return None, f"{why[:-1]}; in {u.rsplit('/', 1)[-1]}, file {urls.index(u) + 1} of {len(urls)})"
        if len(g):
            parts.append(g)
    if not parts:
        return gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326), "no feature inside the study area"
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326), ""


def read_file(row, bbox):
    """A file or station list: AWDB's station JSON, AgriMet's location.csv, GHCN-Daily's fixed-width station list, any
    CSV or JSON list with latitude and longitude, or a vector file geopandas reads (zip shapefile, GeoJSON, KMZ not
    among them). An address with {w} {s} {e} {n} in it is asked for the map's box; one with {a,b,c} names a file for each
    (_read_files); an open .shp is read with the parts beside it. Returns (features inside bbox in
    EPSG:4326 with `_layer`, why)."""
    import base64, io, json, tempfile
    url, what = row["url"].strip(), row["key"]
    for k, v in zip("wsen", bbox):
        url = url.replace("{" + k + "}", f"{v:.4f}")
    if is_saved(row):
        return _drive_file(row, bbox)
    import rasterfiles
    if len(urls := rasterfiles.expand(url)) > 1:
        return _read_files(row, bbox, [u for u, _n in urls])
    shp = url.lower().endswith(".shp")
    try:
        name = f"stored-file-{netfetch.key(url)}"
        got = netfetch.fresh_copy(name, SHARE_DAYS) if _file_shared(name) else None       # just fetched for another map
        content = base64.b64decode(got if got is not None else _kept(           # (the last good copy is kept as text)
            name,
            lambda: base64.b64encode(_shapefile(url) if shp else netfetch.fetch("GET", url, headers=UA, timeout=600).content).decode(), what))
        low = (url.partition("#")[2] or url.split("?")[0]).lower()       # an address with no extension marks it: ...#.zip
        if low.endswith("ghcnd-stations.txt"):
            t = pd.read_fwf(io.BytesIO(content), colspecs=[(0, 11), (12, 20), (21, 30), (31, 37), (41, 71)],
                            names=["id", "lat", "lon", "elev_m", "name"])
            g = _points(t, "lat", "lon")
        elif shp:
            g = _heights(_vector_layers(content, ".zip", bbox))
        elif low.endswith((".zip", ".geojson", ".gpkg", ".kml")):
            g = _vector_layers(content, low[low.rfind("."):], bbox)
        else:
            text = content.decode("utf-8", "replace")
            if not text.strip():
                return gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326), "no feature inside the study area"
            if text.lstrip().startswith(("[", "{")):
                js = json.loads(text)
                df = pd.DataFrame(js if isinstance(js, list) else next(v for v in js.values() if isinstance(v, list)))
            else:
                lines = text.splitlines()
                head = next((i for i, l in enumerate(lines[:30]) if "lat" in l.lower() and "lon" in l.lower()), 0)
                df = pd.read_csv(io.StringIO("\n".join(lines[head:])))
            lat = next((c for c in df.columns if str(c).lower().startswith("lat")), None)
            lon = next((c for c in df.columns if str(c).lower().startswith(("lon", "lng"))), None)
            if lat is None or lon is None:           # a table with no place of its own: kept whole beside the layers
                return _keep_table(df, row["key"])
            g = _points(df, lat, lon)
    except Exception as e:
        return None, f"not read ({type(e).__name__}: {str(e)[:120]})"
    W, S, E, N = bbox
    g = g.cx[W:E, S:N].copy()
    g["_layer"] = url.rsplit("/", 1)[-1][:40]
    g = g[[c for c in g.columns if not (g[c].map(lambda v: isinstance(v, (list, dict))).any() and c != "geometry")]]
    return g, "" if len(g) else "no feature inside the study area"


def nearest(reaches, feats):
    """Per reach (sid): the nearest point of a station list within NEAR_M: its label and its distance in km."""
    out = pd.DataFrame({"sid": reaches.sid.values, "what": "", "km": np.nan})
    if not len(feats):
        return out
    f = feats.to_crs(reaches.crs)
    f = f.assign(_label=_label(feats).values)[["_label", "geometry"]]
    j = gpd.sjoin_nearest(reaches[["sid", "geometry"]], f, how="inner", max_distance=NEAR_M, distance_col="_d")
    j = j.sort_values("_d").drop_duplicates("sid").set_index("sid")
    out["what"] = out.sid.map(j["_label"]).fillna("")
    out["km"] = (out.sid.map(j["_d"]) / 1000).round(2)
    return out
