"""OpenStreetMap from Geofabrik's state extracts instead of the public Overpass servers (2026-12-10).

On 2026-12-10 both public Overpass servers stopped serving this project (overpass.openstreetmap.fr: 403 "only
available to white-listed usages"; overpass-api.de: 203 s for a tiny query, curl's user agent "permanently banned"),
and every OSM step had been running on its saved copies of Nov 23 to Dec 3. Their own advice is to run your own copy.
This module keeps one: Geofabrik's daily extract of each US state a query reaches, read by osmlocal.py.

  states_for(box)       the Geofabrik regions (US states, by Geofabrik id: "us/california", "us/new-york" ...) whose outline
                        meets a lon/lat box (w, s, e, n): worked out from Geofabrik's own index of outlines
                        (index-v1.json), so any box, of any map in any state, gets the states it needs
  state_file(region)    the path of that state's extract, made current first (once a day at most):
                        - none yet: downloaded whole (state-latest.osm.pbf, its size and md5 checked);
                        - one there: brought up to date with Geofabrik's daily change files (a few MB a day), applied
                          with pyosmium; when they can't be read or applied, a whole download again; when that fails
                          too, the copy there stays, with a dated NOTE (netfetch's last good copy rule)
  snapshot_file(region, yymmdd)   one of Geofabrik's dated extracts (state-261202.osm.pbf: the last ~8 days, and
                        every Jan 1), for tests against saved Overpass answers of the same day

Every request goes through netfetch (time limits, the breaker, NET_FAIL), one at a time, with a pause between
downloads. Where the files live: OSM_DIR, else /Volumes/Extreme/Claude/osm when that drive is mounted (the Mac), else
data/raw/_national/osm (the Linux build machine). The drive is exFAT: only plain files are written there (a download
goes to a .part file, then is renamed), never links. A lock file per state keeps two steps (or two maps building side
by side) from writing one file at once.

Data © OpenStreetMap contributors, under the Open Database License (ODbL 1.0); extracts by Geofabrik GmbH
(download.geofabrik.de). Credited on the credits page (credits.py).
"""
import os, re, json, time, fcntl, hashlib, contextlib, datetime as dt
import netfetch

GEOFABRIK = "https://download.geofabrik.de"
INDEX_URL = f"{GEOFABRIK}/index-v1.json"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
PAUSE = 5              # s between two downloads from Geofabrik (paced: one at a time)
FRESH_H = 20           # h: an extract brought up to date within this long isn't checked again
DIFF_MAX = 30          # daily change files to apply at most; further behind, the whole extract is downloaded again
INDEX_DAYS = 30        # days the index of outlines is kept before it is read again
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_checked = {}          # region -> path, made current in this process


def osm_dir():
    d = os.environ.get("OSM_DIR")
    if not d:
        d = "/Volumes/Extreme/Claude/osm" if os.path.isdir("/Volumes/Extreme/Claude") else \
            f"{_ROOT}/data/raw/_national/osm"
    os.makedirs(d, exist_ok=True)
    return d


@contextlib.contextmanager
def _lock(name):
    """An exclusive lock on <osm_dir>/<name>.lock (a plain file: fine on exFAT) while a file is written."""
    with open(f"{osm_dir()}/{name}.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _download(url, path, md5=None):
    """url to path through netfetch: a .part file, its length checked against the answer's Content-Length and, when
    given, its md5 against Geofabrik's .md5 file; then renamed. Three tries, paced. FetchError when none works."""
    last = None
    for attempt in range(3):
        part = f"{path}.part"
        try:
            r = netfetch.request("GET", url, stream=True, timeout=(20, 120), headers=UA, limit=180)
            if not r.ok:
                last = f"HTTP {r.status_code}"
                r.close()
            else:
                n, h = 0, hashlib.md5()
                want = int(r.headers.get("Content-Length") or -1)
                with open(part, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                        h.update(chunk)
                        n += len(chunk)
                if want >= 0 and n != want:
                    last = f"{n} of {want} bytes"
                elif md5 and h.hexdigest() != md5:
                    last = f"md5 {h.hexdigest()} is not {md5}"
                else:
                    os.replace(part, path)
                    return path
        except Exception as e:         # noqa: BLE001 (requests' errors, NetworkDown, a broken stream)
            last = f"{type(e).__name__}: {' '.join(str(e).split())[:160]}"
            if isinstance(e, netfetch.NetworkDown):
                break
        with contextlib.suppress(OSError):
            os.remove(part)
        if attempt < 2:
            netfetch.wait(PAUSE * 6 * (attempt + 1), url)
    raise netfetch.FetchError(f"{url} not downloaded ({last})")


def _md5_of(url):
    """Geofabrik's md5 of a file (<file>.md5), or None when it can't be read."""
    try:
        r = netfetch.fetch("GET", url + ".md5", tries=2, headers=UA, timeout=(15, 30),
                           ok=lambda r: r.ok and re.match(r"^[0-9a-f]{32}\b", r.text))
        return r.text.split()[0]
    except Exception:                  # noqa: BLE001
        return None


# ---- the index of regions and their outlines ----
_index = {}


def index():
    """Geofabrik's regions: id -> {"name", "parent", "pbf" (url), "updates" (url), "geometry" (shapely, lon/lat)}."""
    if _index:
        return _index
    import shapely.geometry
    p = f"{osm_dir()}/index-v1.json"
    old = os.path.exists(p) and time.time() - os.path.getmtime(p) < INDEX_DAYS * 86400
    if not old:
        def get():
            with _lock("index"):
                _download(INDEX_URL, p)
        netfetch.keep_old(p, get, "Geofabrik's index of extracts")
    with open(p) as f:
        js = json.load(f)
    for ft in js["features"]:
        pr = ft["properties"]
        if not ft.get("geometry") or "pbf" not in pr.get("urls", {}):
            continue
        _index[pr["id"]] = {"name": pr.get("name"), "parent": pr.get("parent"), "pbf": pr["urls"]["pbf"],
                            "updates": pr["urls"].get("updates"), "geometry": shapely.geometry.shape(ft["geometry"])}
    return _index


def states_for(box):
    """The US states (Geofabrik ids) whose outline meets the lon/lat box (w, s, e, n), smallest first. US states only:
    the maps are all in the US, and the US extract itself (11 GB) is never one of them."""
    import shapely
    b = shapely.box(*box)
    hits = [(v["geometry"].area, k) for k, v in index().items() if k.startswith("us/") and v["geometry"].intersects(b)]
    return [k for _, k in sorted(hits)]


# ---- the extracts ----
def _header(path):
    """The extract's replication header: (sequence number, timestamp) or (None, None)."""
    import osmium
    h = osmium.io.Reader(path, osmium.osm.osm_entity_bits.NOTHING).header()
    seq = h.get("osmosis_replication_sequence_number")
    ts = h.get("osmosis_replication_timestamp")
    return (int(seq) if seq else None), ts


def _base(region):
    """The file name part of a region id ("us/vermont" -> "vermont")."""
    return region.split("/")[-1]


def _stamp(region):
    return f"{osm_dir()}/{_base(region)}.checked"


def _update(region, path):
    """Brings path up to Geofabrik's latest daily change file. Raises when it can't (the caller downloads again)."""
    import osmium
    seq, _ = _header(path)
    base = index()[region]["updates"]
    if seq is None or not base:
        raise RuntimeError("the extract has no replication header")
    st = netfetch.fetch("GET", f"{base}/state.txt", tries=3, headers=UA, timeout=(15, 30),
                        ok=lambda r: r.ok and "sequenceNumber" in r.text).text
    last = int(re.search(r"sequenceNumber=(\d+)", st).group(1))
    stamp = re.search(r"timestamp=(\S+)", st).group(1).replace("\\", "")
    if last <= seq:
        return False
    if last - seq > DIFF_MAX:
        raise RuntimeError(f"{last - seq} change files behind")
    files = []
    tmpdir = f"{osm_dir()}/{_base(region)}-changes"
    os.makedirs(tmpdir, exist_ok=True)
    try:
        for s in range(seq + 1, last + 1):
            n = f"{s:09d}"
            url = f"{base}/{n[0:3]}/{n[3:6]}/{n[6:9]}.osc.gz"
            files.append(_download(url, f"{tmpdir}/{n}.osc.gz"))
            netfetch.wait(1, url)
        mir = osmium.MergeInputReader()
        for f in files:
            mir.add_file(f)
        h = osmium.io.Reader(path, osmium.osm.osm_entity_bits.NOTHING).header()
        h.set("osmosis_replication_sequence_number", str(last))
        h.set("osmosis_replication_timestamp", stamp)
        tmp = f"{path}.part.osm.pbf"
        with contextlib.suppress(OSError):
            os.remove(tmp)
        w = osmium.io.Writer(osmium.io.File(tmp), h)
        try:
            mir.apply_to_reader(osmium.io.Reader(path), w, False)
        finally:
            w.close()
        os.replace(tmp, path)
    finally:
        for f in os.listdir(tmpdir):
            with contextlib.suppress(OSError):
                os.remove(f"{tmpdir}/{f}")
        with contextlib.suppress(OSError):
            os.rmdir(tmpdir)
    return True


def state_file(region):
    """The path of the region's extract, current to Geofabrik's last daily file (checked once in FRESH_H hours)."""
    if region in _checked:
        return _checked[region]
    path = f"{osm_dir()}/{_base(region)}-latest.osm.pbf"
    if os.environ.get("NET_FAIL", "") == "1" and os.path.exists(path):      # offline tests: the copy there
        _checked[region] = path
        return path
    with _lock(_base(region)):
        st = _stamp(region)
        if os.path.exists(path) and os.path.exists(st) and time.time() - os.path.getmtime(st) < FRESH_H * 3600:
            _checked[region] = path
            return path
        why = None
        if os.path.exists(path):
            try:
                if _update(region, path):
                    print(f"OSM {region}: brought up to date ({_header(path)[1]})", flush=True)
            except Exception as e:     # noqa: BLE001
                why = f"{type(e).__name__}: {' '.join(str(e).split())[:160]}"
        if why or not os.path.exists(path):
            url = index()[region]["pbf"]
            try:
                _download(url, path, _md5_of(url))
                print(f"OSM {region}: downloaded ({_header(path)[1]}, {os.path.getsize(path) / 1e6:.0f} MB)",
                      flush=True)
                why = None
            except Exception as e:     # noqa: BLE001
                if not os.path.exists(path):
                    netfetch.note(f"OpenStreetMap ({region}) not downloaded ({e}) and there is no earlier copy")
                    raise
                why = f"{type(e).__name__}: {' '.join(str(e).split())[:160]}"
            netfetch.wait(PAUSE, url)
        if why:
            when = dt.datetime.fromtimestamp(os.path.getmtime(path))
            netfetch._mark("OpenStreetMap", when)
            netfetch.note(f"OpenStreetMap ({region}) not brought up to date ({why}); using the extract of "
                          f"{_header(path)[1] or f'{when:%Y-%m-%d %H:%M}'}")
        else:
            with open(st, "w") as f:
                f.write(dt.datetime.now().isoformat(timespec="seconds"))
    _checked[region] = path
    return path


def snapshot_file(region, yymmdd):
    """Geofabrik's dated extract of the region (<region>-<yymmdd>.osm.pbf), downloaded once into <osm_dir>/snapshots."""
    d = f"{osm_dir()}/snapshots"
    os.makedirs(d, exist_ok=True)
    path = f"{d}/{_base(region)}-{yymmdd}.osm.pbf"
    if not os.path.exists(path):
        url = index()[region]["pbf"].replace("-latest.osm.pbf", f"-{yymmdd}.osm.pbf")
        with _lock(f"snap-{_base(region)}-{yymmdd}"):
            if not os.path.exists(path):
                _download(url, path, _md5_of(url))
                netfetch.wait(PAUSE, url)
    return path
