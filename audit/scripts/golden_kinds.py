"""The kinds of golden places that are not a creek's own numbers (golden_check.py has those): what the card of a piece of land, an access site, a
road, a closure, a trail or a waterfall says (2026-12-30). Each kind is a function (the map, the row) -> (what the map shows, whether it holds,
where), with None for what it shows where the place isn't on the map. The maps' data as the pages read it: drawnmap.py.

  closed_card     the creek or lake there says nobody may go in, in words that match the value (a regex), and offers no directions
  land_has        the card of a piece of land there has the words of the value (a regex; drawnmap.land_words)
  land_lacks      the card of no piece of land there has them
  site_has        the card of the access site, trailhead or lot there has the words (its rule, its season, permit, fee and owner line)
  road_is         the drawn road there is of the class of the value (a regex on paved, graded, high_clearance, 4wd, bike, dirt, closed)
  road_shut       the layer of closures has the road (by `name`) closed there, in force today by its own dates
  road_not_shut   it has not: no full closure of a road of that name within near_m (a value: but for those whose message says this regex)
  no_start        no way in starts and no drive runs within near_m of the places in the value ("lat lon; lat lon")
  trail_has       field=regex in every trail of that name within near_m (b yes / likely / unlikely / no: bikes; bw why; of whose; cl closed)
  trail_lacks     field=regex in none of them
  fall_warned     the waterfall or swimming place there has a rule of the kind of the value (in: nobody may go in; swim: no swimming ...: placerules.py,
                  or land closed to entry), no swimming place's icon, and for "in" no way in
  public_parcels  at least so many parcels titled "Publicly owned land"
  page_lacks      the map's page has no such text (a regex)
  no_fishing      the creek's card says it is closed to fishing. Only tracked until closed_fishing.py's switch is on"""
import datetime, glob, os, re
import numpy as np
import closed_fishing, sitefile
from drawnmap import CREEKS, land_words, pieces_at, label

SWIM = {"swim", "likely", "possible"}
within = lambda row, m=150: float(row.get("near_m") or m)
spot = lambda row: (float(row["lat"]), float(row["lon"]))
plain = lambda html: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def closed_card(m, row):
    hit = sorted((x + (k,) for k in (*CREEKS, "lakes") for x in m.near(k, *spot(row), within(row), row.get("name"))), key=lambda x: x[0])
    if not hit:
        return None, False, ""
    _, p, _, kind = hit[0]
    if kind == "lakes":
        acc = re.search(r"<td>Access</td><td>(.*?)</td>", p.get("html") or "")
        said, way = plain(acc[1]) if acc else "", bool(acc and re.search(r"\bDrive \d|\bpark at\b", acc[1]))
    else:
        r = (m.lbl.get("shut") or [])
        said = r[int(p["shut"])]["t"] if p.get("shut") is not None and int(p["shut"]) < len(r) else ""
        way = bool(p.get("th")) if said else True
    return f"{said or 'nothing said'}{'; a way in is given' if way else ''}", bool(re.search(row["value"], said, re.I)) and not way, label(p)


def _land(m, row):
    if m.land is None:
        return None
    return [land_words(m.land, p) for p in pieces_at(m.land, *spot(row))]


def land_has(m, row):
    w = _land(m, row)
    return (" || ".join(w), any(re.search(row["value"], x, re.I) for x in w), "") if w else (None, False, "")


def land_lacks(m, row):
    w = _land(m, row)
    return (" || ".join(w), not any(re.search(row["value"], x, re.I) for x in w), "") if w else (None, False, "")


def site_words(m, p):
    """What the card of an access site, a trailhead or a lot says (map_places.js card)."""
    r = m.lbl.get("place_rules") or []
    rule = r[int(p["ru"])] if p.get("ru") is not None and int(p["ru"]) < len(r) else {}
    return " | ".join(str(x) for x in (rule.get("t"), p.get("st"), p.get("ow"), p.get("se"), p.get("hr"), p.get("pm"), p.get("fee"), p.get("no")) if x)


def site_has(m, row):
    hit = m.near("parking", *spot(row), within(row, 200), row.get("name"))
    if not hit:
        return None, False, ""
    w = [site_words(m, p) for _, p, _ in hit]
    return " || ".join(w) or "nothing said", any(re.search(row["value"], x, re.I) for x in w), label(hit[0][1])


def road_is(m, row):
    hit = m.near("roads", *spot(row), within(row, 60), row.get("name"))
    if not hit:
        return None, False, ""
    c = str(hit[0][1].get("c"))
    return c, bool(re.search(row["value"], c)), label(hit[0][1])


def in_force(p, today=None):
    """Whether a closure of the layer is a full one and not over by its own dates (map_places.js closureNow)."""
    today = today or datetime.date.today().isoformat()
    dated = lambda s: re.match(r"\d{4}-\d\d-\d\d", str(s or ""))
    return str(p.get("severity") or "").startswith("full") and not (dated(p.get("end")) and p["end"][:10] < today) and not (dated(p.get("start")) and p["start"][:10] > today)


def _shut(m, row, counts=lambda p: True):
    return [f"{p.get('road')}: {p.get('severity')}, {p.get('source')}" + (f", to {p['end']}" if p.get("end") else "")
            for _, p, _ in m.near("closures", *spot(row), within(row, 1000), row.get("name")) if in_force(p) and counts(p)]


def road_shut(m, row):
    s = _shut(m, row)
    return "; ".join(dict.fromkeys(s)) or "no closure in force there", bool(s), ""


def road_not_shut(m, row):
    # a value is a regex on the agency's own words that make a closure right (I-64 west, 2026-12-20: "All west lanes are closed. Follow
    # posted detour."); a closure whose message says anything else, "the right shoulder is closed" first of all, still breaks the row
    said = None if (row.get("value") or "0") == "0" else re.compile(row["value"], re.I)
    s = _shut(m, row, lambda p: not (said and said.search(" ".join(str(p.get(k) or "") for k in ("reason", "words", "description")))))
    return "; ".join(dict.fromkeys(s)) or "no full closure", not s, ""


def no_start(m, row):
    at = [tuple(map(float, x.split())) for x in row["value"].split(";")]
    near = within(row, 100)
    out = [f"a way in starts at {g.y:.5f}, {g.x:.5f} ({p.get('tip')})" for la, lo in at for _, p, g in m.near("trailheads", la, lo, near)]
    if m.where and os.path.exists(f"{m.where}/drive_used.npz"):               # (09_drive.py since 2026-12-30: the roads the drives use)
        import geopandas as gpd
        from common import epsg
        seg = np.load(f"{m.where}/drive_used.npz")["seg"] / 10.0
        mid = np.c_[(seg[:, 0] + seg[:, 2]) / 2, (seg[:, 1] + seg[:, 3]) / 2]
        for q in gpd.GeoSeries(gpd.points_from_xy([x for _, x in at], [y for y, _ in at]), crs=4326).to_crs(epsg(m.area)):
            if (np.hypot(mid[:, 0] - q.x, mid[:, 1] - q.y) <= near).any():
                out.append("a drive runs along it")
    return "; ".join(dict.fromkeys(out)) or "none", not out, ""


def _trails(m, row):
    field, rx = row["value"].split("=", 1)
    return rx, [str(p.get(field) if p.get(field) is not None else "") for _, p, _ in m.near("trails", *spot(row), within(row), row.get("name"))]


def trail_has(m, row):
    rx, v = _trails(m, row)
    return (", ".join(sorted(set(v))), all(re.search(rx, x) for x in v), "") if v else (None, False, "")


def trail_lacks(m, row):
    rx, v = _trails(m, row)
    return (", ".join(sorted(set(v))), not any(re.search(rx, x) for x in v), "") if v else (None, False, "")


def fall_warned(m, row):
    hit = sorted((x for k in ("falls", "unmapped") for x in m.near(k, *spot(row), within(row, 120), row.get("name"))), key=lambda x: x[0])
    if not hit:
        return None, False, ""
    p, said, shut = hit[0][1], m.lbl.get("fall_rules") or [], m.lbl.get("shut") or []
    r = shut[int(p["shut"])] | {"k": "in"} if p.get("shut") is not None and int(p["shut"]) < len(shut) else said[int(p["ru"])] if p.get("ru") is not None and int(p["ru"]) < len(said) else None
    way = [k for k in ("th", "ap", "dr") if p.get(k) is not None]
    got = f"{r['k'] + ': ' + r['t'] if r else 'no rule said'}; icon {p.get('ic')}" + ("; a way in is given" if way else "")
    return got, bool(r) and bool(re.fullmatch(row["value"], r["k"])) and p.get("ic") not in SWIM and not (r["k"] == "in" and way), label(p)


def public_parcels(m, row):
    if m.parcels is None:
        return None, False, ""
    n = sum(1 for f in m.parcels["f"] if len(f) > 6 and f[6])
    return n, n >= int(row["value"]), ""


def page_lacks(m, row):
    p = f"{m.folder}/stream_map.html"
    if not sitefile.exists(p):
        return None, False, ""
    hit = re.search(row["value"], sitefile.read_text(p))
    return hit[0][:80] if hit else "not there", hit is None, ""


def no_fishing(m, row):
    hit = sorted((x for k in CREEKS for x in m.near(k, *spot(row), within(row, 300), row.get("name"))), key=lambda x: x[0])
    if not hit:
        return None, False, ""
    got = closed_fishing.says(m, hit[0][1])
    return got or "not said yet", bool(got), label(hit[0][1])


KINDS = {f.__name__: f for f in (closed_card, land_has, land_lacks, site_has, road_is, road_shut, road_not_shut, no_start, trail_has, trail_lacks, fall_warned,
                                 public_parcels, page_lacks, no_fishing)}
