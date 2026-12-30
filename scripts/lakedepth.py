"""A lake's depth in the words of its card (maplakes.py): what each number is, before how big it is.

05d_lakes.py and lake_bathymetry.py leave one number (depth_max_m), its source and a note. Until 2026-12-29 the card called every one
of them "max", and three kinds of number are not:
  a station    EPA's National Lakes Assessment measures where its crew samples: on a natural lake the deepest spot it found (no deeper
               than 164 ft: it anchors no deeper), on a reservoir a point near the middle. Shasta Lake read "max 148 ft"; its normal volume
               over its area alone is 161 ft. 101 cards
  a contour    the deepest line of a contour map: the bottom lies deeper, by less than one step
  a band       the shallow edge of the deepest band of a depth map: the bottom lies deeper (Kettle Creek Lake: bands from 30 ft, the
               sheet prints 34)
The state's printed or listed greatest depths and full sonar surveys keep "max".

A lake that none of them covers, or only a station does, may have its greatest depth in a report, a map sheet or on a page of a public
office: data/lake_depths.csv, read by hand (a row a lake: state, map, lake, lat, lon (a point in it), acres (the source's), max_ft,
mean_ft (the source's, or its volume over its area), kind (max; about: the source rounds it; over: the deepest contour), src, year, url).
Read 2026-12-29: the Atlas of Oregon Lakes, USGS's Lakes of Oregon (volumes 3 to 5), Pennsylvania's water-depth sheets, Virginia DWR's lake
pages, reports and maps, North Carolina's reservoir reports, the park service's page of Manzanita Lake."""
import csv, os, re
import pandas as pd, geopandas as gpd
from units import ft

FT = 3.28084
CAP_M = 47                  # EPA's crews sample to 50 m: a number near it is where they stopped, not the bottom's
TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "lake_depths.csv")
_EPA = re.compile(r"(?:(?:also|conflicts:) )?(?:at least )?([\d,.]+) ft (?:by EPA National Lakes Assessment \d{4} \(sonar\), |at EPA's index site \()(\d{4})[-\d]*\)?(?: is deeper)?$")
_CONTOUR = re.compile(r"^deepest contour ([\d,.]+) ft: the bottom is a little deeper$")
_BAND = re.compile(r"^depth bands every [\d.]+ ft below normal pool \(the deepest band from ([\d.]+) ft\)$")


def _n(s):
    return float(s.replace(",", ""))


def _s(v):
    return v if isinstance(v, str) and v else ""


def facts(r):
    """The row's numbers by kind: top (the one 05d or lake_bathymetry chose: ft, kind, src), epa ([(ft, year)], the deepest first), line
    (the deepest contour or band's number where the top is another's), rest (the notes that say something else)."""
    src, top, epa, line, rest = _s(r.depth_src), None, [], None, []
    if pd.notna(r.depth_max_m):
        top = [float(r.depth_max_m) * FT, "max", src]
        m = re.match(r"EPA National Lakes Assessment (\d{4})", src)
        if m:
            top[1] = "station"
            epa.append((top[0], int(m[1])))
    for x in [x for x in _s(r.depth_note).split("; ") if x]:
        e, c, b = _EPA.match(x), _CONTOUR.match(x), _BAND.match(x)
        if e:
            epa.append((_n(e[1]), int(e[2])))
        elif c or b:
            v = _n((c or b)[1])
            if top and top[1] == "max" and top[0] <= v + 0.6:
                top[1] = "contour" if c else "band"
            elif top and top[1] == "station":
                line = (v, "contour" if c else "band")
        else:
            rest.append(x)
    one = {}
    for v, y in epa:
        if not any(abs(v - w) < 0.6 and y == z for w, z in one.values()):
            one.setdefault((round(v), y), (v, y))
    return dict(top=top, epa=sorted(one.values(), reverse=True), line=line, rest=rest)


def _epa(epa, regulated):
    """EPA's own number and what it is, with its other years."""
    (v, y), more = epa[0], epa[1:]
    s = (f"at least {v:,.0f} ft (EPA's crew, {y}, samples no deeper than about 164 ft)" if v >= CAP_M * FT else
         f"{v:,.0f} ft where EPA's crew measured in {y} (its deepest point isn't known)" if regulated else
         f"{v:,.0f} ft at the deepest spot EPA's crew found in {y}")
    if more:
        by = {}
        for w, z in more:
            by.setdefault(z, []).append(f"{w:,.0f}")
        s += "; " + ", ".join(f"{' and '.join(dict.fromkeys(v))} ft in {z}" for z, v in sorted(by.items(), reverse=True))
    return s


def report(r, f=None):
    """The lake's row of TABLE where the card's depth line comes from it, else None: a public office's own greatest depth goes before a
    station's, a contour's, a band's or none, never before a survey's; its deepest contour only where nothing is known to be deeper."""
    rep, f = getattr(r, "depth_report", None), f or facts(r)
    if not isinstance(rep, dict) or (f["top"] and f["top"][1] == "max"):
        return None
    deeper = max([v for v, _ in f["epa"]] + [f["top"][0] if f["top"] else 0])
    return None if rep["kind"] == "over" and rep["ft"] and deeper > rep["ft"] + 0.6 else rep


def say(r):
    """The card's depth line."""
    f, mean = facts(r), f", mean {ft(r.depth_mean_m)}" if pd.notna(r.depth_mean_m) else ""
    rep = report(r, f)
    regulated = getattr(r, "regulated", None) in (True, 1, "True", "1")
    if rep:
        n = lambda x: f"{x:,.1f}".rstrip("0").rstrip(".") if x < 100 else f"{x:,.0f}"
        s = {"max": f"max {n(rep['ft'])} ft", "about": f"max about {n(rep['ft'])} ft", "over": f"over {n(rep['ft'])} ft, its deepest contour"}[rep["kind"]] if rep["ft"] else ""
        if rep["mean"]:
            s += (", " if s else "") + f"mean {n(rep['mean'])} ft"
        s += f" · {rep['src']}" + (f", {rep['year']}" if rep["year"] else "")
        if f["epa"]:
            s += f" · {f['epa'][0][0]:,.0f} ft where EPA's crew measured in {f['epa'][0][1]}"
        return s
    if not f["top"]:
        if f["epa"]:
            return " · ".join([_epa(f["epa"], True), *f["rest"]])
        return "; ".join(f["rest"]) or "no measured depth found"
    v, kind, src = f["top"]
    if kind == "station":
        s = _epa(f["epa"], regulated)
        if f["line"]:
            s += f" · the deepest {f['line'][1]} of the {_s(getattr(r, 'bathymetry', None)) or 'depth map'}: {f['line'][0]:g} ft"
        return " · ".join([s + (f"{mean}" if mean and not f["rest"] else ""), *f["rest"]])
    s = {"max": f"max {ft(r.depth_max_m)}", "contour": f"over {v:,.0f} ft, its deepest contour", "band": f"{v:,.0f} ft or deeper, its deepest band"}[kind] + mean
    s += f" · {src}"
    if f["epa"]:
        s += f" · {f['epa'][0][0]:,.0f} ft where EPA's crew measured in {f['epa'][0][1]}"
    return s + (" · " + "; ".join(f["rest"]) if f["rest"] else "")


def reports(lk, table=None):
    """The rows of TABLE by lake: a list of dicts (ft, mean, kind, src, year, url) or None. A row's point lies in the lake it is of: the
    drawn lake there or within 1,000 ft, of its size (0.5 to 2 times; 0.4 to 2.5 where it has the row's name: reservoirs swing); where two
    would do, the one of its name."""
    out = [None] * len(lk)
    if table is None:
        if not os.path.exists(TABLE):
            return out
        with open(TABLE, newline="", encoding="utf-8") as f:
            table = list(csv.DictReader(f))
    if not table or not len(lk):
        return out
    p = gpd.GeoSeries(gpd.points_from_xy([float(t["lon"]) for t in table], [float(t["lat"]) for t in table]), crs=4326).to_crs(lk.crs)
    w = lambda s: set(re.findall(r"[a-z0-9]+", _s(s).lower())) - {"lake", "lakes", "pond", "reservoir", "the"}
    i, j = lk.sindex.query(p.values, predicate="dwithin", distance=300)
    for k, t in enumerate(table):
        ok = []
        for q in j[i == k]:
            named, r = bool(w(t["lake"]) & w(lk["name"].iat[q])), lk.ha.iat[q] * 2.47105 / float(t["acres"])
            if (0.4 <= r <= 2.5) if named else (0.5 <= r <= 2):
                ok.append((not named, lk.geometry.iat[q].distance(p.iat[k]), q))
        if ok:
            q, n = min(ok)[2], lambda x: float(x) if x else None
            got = dict(ft=n(t["max_ft"]), mean=n(t["mean_ft"]), kind=t["kind"] or "max", src=t["src"], year=t["year"], url=t["url"])
            if out[q] is None or (got["ft"] or 0) > (out[q]["ft"] or 0):
                out[q] = got
    return out
