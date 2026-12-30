"""Closed bridges, by the states' current lists first (07_road_closures.py).

The national inventory (FHWA's NBI, once a year, from inspections up to two years older) has bridges as closed that opened long ago: of the
Pennsylvania ones asked on 2026-12-30, 19 of 101 are open or only posted for weight in PennDOT's own list; Martin Luther King Jr. Drive in Philadelphia
and I-40 in Tennessee were counted as closed. So:
  - a state's current list wins, both ways: PennDOT, VDOT and NCDOT publish every bridge with its state (LISTS), SCDOT its closed ones (a PDF, by route
    and creek: those to be replaced, so one missing there is said and not counted). A bridge it has closed is closed; one it has open isn't, whatever
    the national list says
  - where no state's record is found, the bridge is said with the list's year, and counts in the times only on a local road (NBI item 5B: county, city,
    federal or other), not on a state highway; never on an interstate or a US route, which don't stay shut for years unheard
  - it closes its own road only (roadclosures.spot_roads)
Codes: PennDOT POST_STATUS C closed (82 of 101 of the nation's closed ones), A open, P/R/B posted; VDOT OPPOSTCL K closed, the national code; NCDOT
POSTED_SV 0 tons = closed (23 of the 85 have "CLOSED" in the road's name too, 30 are closed in the national list), 99 not posted; one of 0 tons that
neither says so may be a bridge not open yet (I-40 East over NC 215): it is said, not counted.
"""
import datetime as dt, io, re
import numpy as np, shapely
from closuretable import _s, _ms

YEAR = 2025          # the national list's (its service: "as of June 20, 2025")
NBI = dict(url="https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Bridge_Inventory/FeatureServer/0", where="OPEN_CLOSED_POSTED_041='K'",
           fields="STATE_CODE_001,STRUCTURE_NUMBER_008,ROUTE_PREFIX_005B,FACILITY_CARRIED_007,FEATURES_DESC_006A,DATE_OF_INSPECT_090", source="FHWA National Bridge Inventory", key="NBI closed bridges")
FIPS = {"PA": "42", "VA": "51", "NC": "37", "SC": "45"}
_num = lambda v: re.sub(r"\.0$", "", str(v or "")).strip().lstrip("0")
_tons = lambda v: None if _s(v) is None else float(v)
# state -> its list: url, fields, read(record) -> (number, road, over, state: "closed", "open" or None where it doesn't say, inspected)
LISTS = {
    "PA": dict(url="https://gis.penndot.gov/arcgis/rest/services/opendata/pennsylvaniabridges/MapServer/0", fields="BRKEY,POST_STATUS,FACILITY,FEATINT,INSPDATE,SERVTYPON",
               where="POST_STATUS='C'", source="PennDOT bridge list", key="PennDOT closed bridges", page="https://gis.penndot.gov/paprojects/",
               read=lambda r: (_num(r.get("BRKEY")), _s(r.get("FACILITY")), _s(r.get("FEATINT")), {"C": "closed"}.get(_s(r.get("POST_STATUS")), "open" if _s(r.get("POST_STATUS")) else None), _ms(r.get("INSPDATE")))),
    "VA": dict(url="https://services.arcgis.com/p5v98VHDX9Atv3l7/arcgis/rest/services/VDOT_Structures/FeatureServer/0", fields="FEDERAL_STRUCTURE_ID,OPPOSTCL,FACILITY,FEATURES_INTERSECTED,INSPDATE,ROUTE_COMMON_NAME,SERVTYPON",
               where="OPPOSTCL='K'", source="VDOT bridge list", key="VDOT closed bridges",
               read=lambda r: (_num(r.get("FEDERAL_STRUCTURE_ID")), _s(r.get("FACILITY")) or _s(r.get("ROUTE_COMMON_NAME")), _s(r.get("FEATURES_INTERSECTED")), {"K": "closed", None: None, "G": None}.get(_s(r.get("OPPOSTCL")), "open"), _ms(r.get("INSPDATE")))),
    "NC": dict(url="https://gis11.services.ncdot.gov/arcgis/rest/services/NCDOT_Structures/MapServer/0", fields="BRDG_NBR,F_CARRIED,FTR_INTRSC,POSTED_SV,SERVICEON",
               where="POSTED_SV=0", source="NCDOT bridge list", key="NCDOT closed bridges",
               read=lambda r: (None, _s(r.get("F_CARRIED")), _s(r.get("FTR_INTRSC")), "closed" if _tons(r.get("POSTED_SV")) == 0 else None if "CLOSED" in str(r.get("F_CARRIED")).upper() or _tons(r.get("POSTED_SV")) is None else "open", None)),
}
SC = dict(url="https://www.scdot.org/content/dam/scdot-legacy/inside/pdf/planning/ClosedBridgeList.pdf", source="SCDOT closed bridge list", key="SCDOT closed bridges")
SOURCES = {NBI["source"], SC["source"], *(x["source"] for x in LISTS.values())}
NEAR_M = 150.0
OLD_Y = 5            # a state's record nobody inspected for so long is of a bridge given up, not of a road closed today
_NOROAD = re.compile(r"(?i)\babandon|\brail(?:way|road|)\b|\bpedest|\bfoot\s?(?:bridge|path)|\bscales?\b|\bramps?\b|\btrail\b|\btr$|\bparking\b|\bcsx\b|\bns ry\b")


def for_cars(r, road, when=None):
    """Whether a bridge record carries a road: item 42A (highway, with rail or walkers beside it, an interchange) and a name that isn't a railway's, a
    footbridge's or a ramp's; one not inspected for OLD_Y years no longer does."""
    on = _s(r.get("SERVTYPON") if "SERVTYPON" in r else r.get("SERVICEON"))
    if on is not None and re.sub(r"\.0$", "", on).lstrip("0") not in ("1", "4", "5", "6", "7", "8"):
        return False
    return not _NOROAD.search(road or "") and (when is None or when >= dt.datetime.now() - dt.timedelta(days=365 * OLD_Y))


def _nm(v):
    return re.sub(r"(?i)\s*\((?:closed|clsd)\)|['\"]", "", str(v or "")).strip() or None


def _water(over):
    return bool(re.search(r"(?i)\b(creek|crk|river|run|branch|fork|brook|stream|kill|swamp|lake|bayou|slough|cr\.?|ck|riv\.?|br\.?|trib\w*|canal|hollow)\b", str(over or "")))


def sc_list(pdf):
    """[(route, over)] of SCDOT's closed bridges, from its list's text: "Closed 2023-3 Dec-22 4403 PICKENS S-39-277 TWELVE MILE CREEK Replace 1964"."""
    from pypdf import PdfReader
    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
    out = re.findall(r"(?m)^Closed \S+ [A-Z][a-z]{2}-\d\d \d+ [A-Z ]+? ((?:S|SC|US|I)-[\d-]+) (.+?) (?:Replace|Permanent\w*|TBD|Repair\w*|Close\w*)\b", text)
    if len(out) < 5:
        raise ValueError("SCDOT's closed bridge list has another layout")
    return [(a, " ".join(b.split())) for a, b in out]


def _same_over(a, b):
    w = lambda s: {x for x in re.findall(r"[a-z]{4,}", str(s or "").lower())} - {"creek", "river", "branch", "fork", "trib", "over", "north", "south", "east", "west", "little"}
    return bool(w(a) & w(b)) or not w(a) or not w(b)


def judge(nat, states, sc=None):
    """What stands of the national list's closed bridges and the states' own. nat: [(record, point)] of the NBI's closed ones; states: {state: [(record, point)]}
    of the state's bridges: every closed one in the area and whatever lies at a bridge of nat (None where its list wasn't read); sc: sc_list()'s, or None.
    Points in metres. Returns ([dict(source, road, over, inspected, counts, geometry)], {why: how many were left out})."""
    rows, out, used = [], {}, set()
    for r, g in nat:
        st = next((k for k, v in FIPS.items() if v == _s(r.get("STATE_CODE_001"))), None)
        road, over, pre = _nm(r.get("FACILITY_CARRIED_007")), _nm(r.get("FEATURES_DESC_006A")), _s(r.get("ROUTE_PREFIX_005B"))
        rec, said = None, None
        if states.get(st) is not None:
            L = LISTS[st]
            near = sorted(((shapely.distance(p, g), i, L["read"](q)) for i, (q, p) in enumerate(states[st]) if shapely.distance(p, g) <= NEAR_M), key=lambda x: x[:2])
            num = _num(r.get("STRUCTURE_NUMBER_008"))
            rec = next((x for x in near if x[2][0] and x[2][0] == num), None) or next((x for x in near if x[2][3] == "closed" and _same_over(x[2][2], over)), None) \
                or next((x for x in near if x[2][3] and _same_over(x[2][2], over)), None)
            said = rec[2][3] if rec else None
        elif st == "SC" and sc is not None:
            nums = set(re.findall(r"\d+", road or ""))
            said = "closed" if any(set(re.findall(r"\d+", a)) >= nums and nums and _same_over(b, over) for a, b in sc) else "unlisted"
        if said == "open":
            out["open by the state's own list"] = out.get("open by the state's own list", 0) + 1
            continue
        if said == "closed":
            if rec:
                used.add((st, rec[1]))
            if not for_cars(states[st][rec[1]][0] if rec else {}, rec[2][1] if rec else road):
                out["no road of its own (a ramp, a railway, a footbridge)"] = out.get("no road of its own (a ramp, a railway, a footbridge)", 0) + 1
                continue
            rows.append(dict(source=LISTS[st]["source"] if rec else SC["source"], road=_nm(rec[2][1]) if rec and rec[2][1] else road, over=_nm(rec[2][2]) if rec and rec[2][2] else over,
                             inspected=rec[2][4] if rec else None, counts=True, geometry=g))
            continue
        if not for_cars({}, road):
            out["no road of its own (a ramp, a railway, a footbridge)"] = out.get("no road of its own (a ramp, a railway, a footbridge)", 0) + 1
            continue
        if pre in ("1", "2") or re.match(r"(?i)(?:I|US|Interstate)[ -]?\d", road or ""):
            out["an interstate or US route in the national list only"] = out.get("an interstate or US route in the national list only", 0) + 1
            continue
        d = str(_s(r.get("DATE_OF_INSPECT_090")) or "").zfill(4)
        rows.append(dict(source=NBI["source"], road=road, over=over, inspected=d if re.fullmatch(r"(?:0[1-9]|1[0-2])\d\d", d) else None,
                         counts=pre != "3" and said != "unlisted", unlisted=said == "unlisted", geometry=g))
    for st, v in states.items():
        for i, (q, p) in enumerate(v or ()):
            _, road, over, said, when = LISTS[st]["read"](q)
            if re.match(r"(?i)\s*(?:I|Interstate)[ -]?\d", road or ""):
                continue                       # (I-40 East over NC 215, 0 tons in NCDOT's list: a new bridge, the traffic on another)
            sure = st != "NC" or bool(re.search(r"(?i)\bCLO?SE?D\b", road or ""))
            if said == "closed" and (st, i) not in used and _nm(road) and for_cars(q, road, when):
                rows.append(dict(source=LISTS[st]["source"], road=_nm(road), over=_nm(over), inspected=when, counts=sure, unsure=not sure, geometry=p))
    keep = [x for x in rows if x["road"] and (_water(x["over"]) or re.search(r"[A-Za-z]{4,}", re.sub(r"(?i)\b(road|street|route|state|county)\b", "", x["road"])))]
    if len(keep) < len(rows):
        out["over another road, its own not named"] = len(rows) - len(keep)
    one = []
    for x in keep:         # (a state's record and the nation's of one bridge, or the parts of a long one)
        if not any(y["road"].lower() == x["road"].lower() and shapely.distance(x["geometry"], y["geometry"]) < 400 for y in one):
            one.append(x)
    return one, out


def reason(x):
    """The words of a closed bridge's row."""
    over = f" over {x['over'].title()}" if x["over"] else ""
    if x.get("unsure"):
        return f"Bridge{over}: no weight allowed on it in {x['source'].replace(' bridge list', chr(39) + 's bridge list')}, so likely closed to all traffic"
    w = x["inspected"]
    when = f", inspected {w:%b %Y}" if hasattr(w, "year") else f", inspected {'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(w[:2]) - 1]} 20{w[2:]}" if w else ""
    return f"Bridge closed to all traffic{over} (national bridge list of {YEAR}{when}; {'not on the list of closed bridges of' if x.get('unlisted') else 'no word of'} the state's own)" if x["source"] == NBI["source"] else \
        f"Bridge closed to all traffic{over} ({x['source']}{when})"


def rows(states, arc_all, near, pdf):
    """The closed bridges of an area: arc_all(url, where, fields, what) -> [(record, point)] in the area; near(url, fields, what, points) -> the
    records within NEAR_M of the points; pdf(url, what) -> bytes. A list that can't be read has no say (None): its bridges are the nation's."""
    nat = [(r, shapely.centroid(g)) for r, g in arc_all(NBI["url"], NBI["where"], NBI["fields"], NBI["source"])]
    got = {}
    for st, L in LISTS.items():
        if st not in states:
            continue
        mine = [p for r, p in nat if _s(r.get("STATE_CODE_001")) == FIPS[st]]
        try:
            shut = [(r, shapely.centroid(g)) for r, g in arc_all(L["url"], L["where"], L["fields"], L["source"])]
            at = [(r, shapely.centroid(g)) for r, g in near(L["url"], L["fields"], L["source"], mine)] if mine else []
            have = {(_num(r.get("BRKEY") or r.get("FEDERAL_STRUCTURE_ID") or r.get("BRDG_NBR")), round(p.x), round(p.y)) for r, p in shut}
            got[st] = shut + [(r, p) for r, p in at if (_num(r.get("BRKEY") or r.get("FEDERAL_STRUCTURE_ID") or r.get("BRDG_NBR")), round(p.x), round(p.y)) not in have]
        except Exception as e:                          # noqa: BLE001
            print(f"  {L['source']}: not read ({str(e)[:80]}): its bridges by the national list alone")
            got[st] = None
    sc = None
    if "SC" in states and any(_s(r.get("STATE_CODE_001")) == FIPS["SC"] for r, _ in nat):
        try:
            sc = sc_list(pdf(SC["url"], SC["source"]))
        except Exception as e:                          # noqa: BLE001
            print(f"  {SC['source']}: not read ({str(e)[:80]}): its bridges by the national list alone")
    return judge(nat, got, sc)
