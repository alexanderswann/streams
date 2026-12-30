"""The closures only Caltrans' road conditions say (07_road_closures.py): its Lane Closure System has works, and drops or never lists a road shut by a
slide, a fire or the winter (SR-23 from Mulholland Highway to the county line, December 2026). The conditions are a page a highway, in words:

    "Is closed from 0.7 mi south of West Lake Village /at Mulholland Hwy/ (Los Angeles Co) to the Los Angeles/Ventura Co Line 24 hrs a day 7 days a
     week - Due to emergency repairs - Motorists are advised to use an alternate route"

  closed(page)      -> [dict(a, b, why)], None when the text isn't such a page (caltransheld.segments says so)
  point(words, ...) -> where on the highway an end is: a cross road between slashes, a junction, a county line, or a named place and the miles from
                       it along the highway; None when it can't be told, and then the closure is noted, not drawn
"""
import re
import numpy as np, shapely
import caltransheld, closuresources
from shapely.geometry import Point

MILE = 1609.344
_SAY = re.compile(r"(?i)\b(?:is|route is) closed (?:from )?(.{3,240}?)(?= 24 h(?:ou)?rs| - |\s*-\s*(?:Due|For|Motorists)|$)(.*)$")
_DIR = {"north": (0, 1), "south": (0, -1), "east": (1, 0), "west": (-1, 0)}


def closed(page):
    """The stretches a highway's page calls closed: a, b (its ends in its words, b None for one place), why and the counties it names."""
    if caltransheld.segments(page) is None:
        return None
    t = caltransheld._html.unescape(re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", str(page)))
    t = re.sub(r"(?i)<(?:br|/p|/li|/tr|/div|p|li)\b[^>]*>", "\n", t)
    t = re.sub(r"[ \t\r]+", " ", re.sub(r"<[^>]*>", " ", t))
    out = []
    for para in re.split(r"\n\s*\n|\n(?=\s*(?:Is|Route is|Chains|1-way|One-way|Traffic|East|West|North|South|All|No|Please|\[))", t):
        s = " ".join(para.split())
        m = _SAY.search(s)
        if not m or re.search(r"(?i)\b(?:ramp|connector|rest area|trucks?|vehicles over|bicycl)\b", m[1]):
            continue
        part = re.split(r" to (?=(?:the |[\d.]+ mi|[A-Z/]))", re.sub(r"\s*\([^)]*\bCos?\.?\)", "", m[1]).strip(), maxsplit=1)
        cos = [c.strip() for x in re.findall(r"\(([^)]*)\bCos?\.?\)", m[1]) for c in x.split(",")]
        why = [w.strip() for w in re.split(r"\s+-\s*", m[2]) if re.match(r"(?i)\s*(?:due|for|because)", w.strip())]
        out.append(dict(a=part[0].strip(), b=part[1].strip() if len(part) > 1 else None, why=why[0] if why else "", counties=cos))
    return out


def _named(name, places, road, far=3000.0):
    """The places of that name ("West Lake Village" is Westlake Village) by the highway, as points on it."""
    w = "".join(closuresources.words(re.sub(r"(?i)\bat\b", " ", str(name or "")))[0])
    if not w or places is None or not len(places):
        return []
    q = places[["".join(closuresources.words(n)[0]) == w for n in places["name"]]]
    return [Point(shapely.shortest_line(road, g).coords[0]) for g in q[q.distance(road) < far].geometry]


def _cross(name, road, lines, by=()):
    """Where the named road (or "SR 2") meets the highway; of two far apart the one nearest the place the words name too (by), else None."""
    num = re.fullmatch(r"(?i)(?:the )?(?:[NSEW]\w* )?(?:jct|junction)? ?(?:of |with )?(?:the )?(SR|US|I|State Route|Highway|Hwy|Route)[ -]?(\d+)", name.strip())
    if num:
        hit = lines[lines.ref.fillna("").str.contains(rf"(?:^|\D){num[2]}(?:\D|$)", regex=True)]
    else:
        w = set(closuresources.words(name)[0])
        hit = lines[[bool(w) and isinstance(n, str) and w == set(closuresources.words(n)[0]) for n in lines["name"]]] if w else lines.iloc[:0]
    hit = hit[hit.distance(road) < 40]
    pts = [Point(shapely.shortest_line(road, g).coords[0]) for g in hit.geometry]
    if pts and max(p.distance(pts[0]) for p in pts) >= 600:
        return min(pts, key=lambda p: p.distance(by[0])) if by else None
    return pts[0] if pts else None


def point(words, road, lines, counties, places):
    """The point of `road` (the highway's lines, metres) that an end's words name. lines: the other roads (name, ref); counties: (NAME, geometry);
    places: (name, geometry) or None."""
    t = " ".join(str(words or "").split())
    m = re.search(r"/\s*(?:at |near )?([^/]+?)\s*/", t)
    off = re.sub(r"(?i)^[\d.]+ mi(?:les?)? (?:north|south|east|west)(?: of)?\s*", "", re.sub(r"/[^/]*/", " ", t)).strip()
    if m and not re.search(r"(?i)\bco\b", m[1]) and (p := _cross(m[1], road, lines, _named(off, places, road, 10000.0))) is not None:
        return p
    m2 = re.search(r"(?i)([A-Z][A-Za-z .]+?)\s*/\s*([A-Z][A-Za-z .]+?) Co(?:unty)?\.? Line", re.sub(r"(?i)^(?:the|of the|.*\bof the)\s+", "", t))
    base = None
    if m2:
        a, b = (counties[counties.NAME.str.lower().eq(x.strip().lower())].geometry for x in m2.groups())
        if len(a) and len(b):
            edge = a.iloc[0].buffer(30).intersection(b.iloc[0].buffer(30))
            hit = road.intersection(edge)
            base = None if hit.is_empty else hit.centroid
            if base is not None and max((base.distance(g) for g in shapely.get_parts(hit)), default=0) > 1500:
                base = None
    else:
        base = _cross(re.sub(r"(?i)^the ", "", off), road, lines) if off else None
        for nm in [m[1] if m else None, off]:
            pts = _named(nm, places, road) if nm and base is None else []
            if pts and max(p.distance(pts[0]) for p in pts) < 1500:
                if m and nm == m[1]:
                    return pts[0]
                base = pts[0]
    far = re.match(r"(?i)([\d.]+) mi(?:les?)? (north|south|east|west)", t)
    if base is None or not far:
        return base
    return along(road, base, float(far[1]) * MILE, _DIR[far[2].lower()])


def along(road, base, metres, way):
    """The point so far along the road from base, on the side that lies `way`; None where the road ends before."""
    parts = [g for g in shapely.get_parts(shapely.line_merge(road)) if g.geom_type == "LineString"] if road.geom_type != "LineString" else [road]
    g = min(parts, key=lambda x: x.distance(base))
    d = g.project(base)
    ends = [g.interpolate(d + s * metres) for s in (1, -1) if 0 <= d + s * metres <= g.length]
    if not ends:
        return None
    score = lambda p: (p.x - base.x) * way[0] + (p.y - base.y) * way[1]
    p = max(ends, key=score)
    return p if score(p) > 0 else None


def stretch(seg, road, lines, counties, places):
    """The closed part of the highway between a closure's two ends, or a point for a closure at one place, or None."""
    a = point(seg["a"], road, lines, counties, places)
    if seg["b"] is None:
        return a
    b = point(seg["b"], road, lines, counties, places)
    if a is None or b is None:
        return None
    parts = [p for g in shapely.get_parts(road) for p in shapely.get_parts(g) if p.geom_type == "LineString"]
    return closuresources._between(parts, road, a, b, None)
