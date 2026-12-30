"""What the states and their agencies say of their roads (02e_access.py): who may drive one, whose it is, how it is kept. One table (LISTS), a row a list: a new
state's is a row, with a reader that says what its columns mean, not a script. The Forest Service's own records are in 02e_access.py.

Every reader returns, of one record, a dict of what it says and nothing it doesn't:
  car    "no": closed to cars (blocked, given up by its town, an agency's own service road, open in other months only). "yes": a public road. None: it doesn't say
  whose  "public": a public road that its keeper keeps up for any car. "private": on private land, or a private road: no way in starts there
         (drivenet.doubtful), and nobody is told he may drive it. (join's table also has "open land": private on the list, on open public land; on_open_land)
  cls    what it takes at the least, where the record says more than OpenStreetMap's mappers: "high_clearance", "4wd"
  dates  when it is open to cars, as the Forest Service's vehicle map writes it ("cars 09/20-01/31")
  why    the card's words, in the agency's sense ("closed to cars by the Pennsylvania Game Commission")
  bike   False: the agency says no bikes
A list says nothing of a road it doesn't have: no record is never "closed" and never "open".
"""
import datetime as dt, re
import geopandas as gpd, numpy as np, pandas as pd, shapely

UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}


def _day(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc) if isinstance(ms, (int, float)) and ms == ms else None


# ---- Vermont: AOTCLASS, the class a town or the state gives a highway, and SURFACETYPE ----
VT_PUBLIC = set(range(1, 4)) | set(range(11, 48)) | {5, 6, 20, 49, 60, 93} | set(range(50, 60))
def vermont(r):
    k, s = r.get("AOTCLASS"), r.get("SURFACETYPE")
    shut = str(r.get("ROADCLOSED") or "").strip()
    if shut in ("Closed", "Closed_AVO"):
        return dict(car="no", why="closed to cars on Vermont's road map")
    if k == 4:               # 19 V.S.A. 302: a public road its town need not keep up
        return dict(car=None if s == 6 else "yes", cls="4wd" if s == 6 else "high_clearance" if s != 1 else None, why="a class 4 town road: public, not kept up in winter and often rough")
    if k in (7, 70):         # 19 V.S.A. 301(8): a public right-of-way, not a highway
        return dict(car="no", why="a legal trail: a public way, not a road for cars")
    if k == 96:
        return dict(car="no", whose="private", why="given up as a road by its town: it may be private now")      # (its neighbours' land again, unlike a legal trail)
    if k in (8, 9, 10, 89, 97):
        return dict(whose="private", why="a private road on Vermont's road map")
    if k == 92:
        return dict(car="no", bike=False, why="military land, no public access")
    return dict(car="yes", whose="public") if k in VT_PUBLIC and s not in (5, 6) else {}      # (class 3: "negotiable under normal conditions all seasons")


# ---- Oregon: the Department of Forestry's road file. Its columns are filled by many hands: owners spelled out, coded or left out ----
OR_PUBLIC = re.compile(r"(?i)^(?:cnty|county|city|municipal|local government|state|odot|odf|oregon dep.*|usfs|us forest service|blm|(?:us )?bureau of land management|fed|federal|osu|other agency|ota)$")
OR_UNKNOWN = re.compile(r"(?i)^(?:u|nkn|not known|unknown|other|null|n/?a|)$")
# only the rows that say something: 12,600 of the 129,000 over the Oregon Cascades map
OR_WHERE = ("Ownership NOT IN ('CNTY','County','CITY','Municipal','Local Government','STATE','ODOT','ODF','Oregon Department of Forestry','USFS','BLM','US Bureau of Land Management',"
            "'Bureau of Land Management','FED','Federal','OSU','Other Agency','OTA','U','NKN','Not Known','Unknown','Other','OTHER') "
            "OR Status IN ('B','Blocked','Gated','Closed','V','Vacated','Dormant','Abadoned','Private','Skid Trail') OR Class='D'")
OR_NAMES = {"Weyco": "Weyerhaeuser", "Jeldwen": "Jeld-Wen", "Jen Weld": "Jeld-Wen"}       # (as the file writes them, as a reader knows them)
OR_SHUT = re.compile(r"(?i)^(?:b|blocked|gated|closed|v|vacated|dormant|aba?n?doned|de - .*|skid trail)$")
def oregon(r):
    own, st, cl = (str(r.get(c) or "").strip() for c in ("Ownership", "Status", "Class"))
    out, firm = {}, not OR_PUBLIC.match(own) and not OR_UNKNOWN.match(own)
    if OR_SHUT.match(st):
        out = dict(car="no", why="blocked to cars on the Oregon Department of Forestry's road map")
    if firm or st == "Private" or cl == "D":
        out.update(whose="private")
        out.setdefault("why", "a private road on the Oregon Department of Forestry's road map" + (f" ({OR_NAMES.get(own, own)})" if firm and len(own) > 4 and not own.lower().startswith("private") else ""))
    return out


# ---- Pennsylvania: the Game Commission's roads (58 Pa. Code 135.41: public vehicles on its open roads only) and the state parks' ----
def game_lands(r):
    k = str(r.get("road_classification") or "").split(" ")[0]
    bike = {"Yes": True, "No": False}.get(r.get("recreation_bicycle"))
    if str(r.get("road_exists") or "Yes") != "Yes":
        return {}
    if k == "I":
        return dict(car="yes", whose="public")
    if k == "II":
        w = [(a, b) for a, b in ((_day(r.get("date_opened_fall")), _day(r.get("date_closed_fall"))), (_day(r.get("date_opened_spring")), _day(r.get("date_closed_spring")))) if a and b]
        d = "cars " + ",".join(sorted(f"{a:%m/%d}-{b:%m/%d}" for a, b in w)) if w else None
        return dict(car="no" if not w else None, dates=d, bike=bike, why="a game land road open to cars in hunting season only")
    if k in ("III", "IV"):
        return dict(car="no", bike=bike, why="closed to cars by the Pennsylvania Game Commission")
    return {}


def state_parks(r):
    if str(r.get("Archived") or "No") == "Yes" or str(r.get("Status") or "") in ("Proposed", "Retired", "Unknown"):
        return {}
    if r.get("OwnershipType") == "Private":
        return dict(whose="private", why="a private road inside a state park")
    if r.get("Automobile") == "Prohibited" or r.get("Class") == "Restricted Use" or str(r.get("Status") or "").startswith("Closed"):
        return dict(car="no", why="closed to cars by the state park")
    return dict(car="yes", whose="public") if r.get("Automobile") in ("Permitted", "Promoted") else {}


L = lambda key, states, url, fields, name, read, who, page, **k: dict(key=key, states=states, url=url, fields=fields, name=name, read=read, who=who, page=page, draw=False, where="1=1", fmt="geojson") | k
LISTS = [
    L("VTrans", ("VT",), "https://maps.vtrans.vermont.gov/arcgis/rest/services/Master/General/FeatureServer/39", "OBJECTID,AOTCLASS,SURFACETYPE,ROADCLOSED,PRIMARYNAME,RDFLNAME,RTNAME",
      ("RDFLNAME", "PRIMARYNAME", "RTNAME"), vermont, "the Vermont Agency of Transportation", "https://geodata.vermont.gov", fmt="json"),
    L("ODF", ("OR",), "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Transportation_Road/FeatureServer/0", "OBJECTID,Official_Name,Ownership,Status,Class",
      ("Official_Name",), oregon, "the Oregon Department of Forestry", "https://geo.maps.arcgis.com", where=OR_WHERE),
    # draw: the roads OpenStreetMap lacks join the road layer (trailrules.usfs_only's rules)
    L("PGC", ("PA",), "https://services1.arcgis.com/k8yxvICm95iIFicb/arcgis/rest/services/PGC_Roads/FeatureServer/200",
      "OBJECTID,road_classification,road_name,road_surface,date_opened_fall,date_closed_fall,date_opened_spring,date_closed_spring,recreation_bicycle,road_exists",
      ("road_name",), game_lands, "the Pennsylvania Game Commission", "https://pgcmaps.pa.gov", draw=True, surface="road_surface"),
    L("PA state parks", ("PA",), "https://www.gis.dcnr.pa.gov/agsprod/rest/services/Parks/StateParkRoadsMASTER/MapServer/0", "OBJECTID,Name,Automobile,Class,Status,Archived,OwnershipType,Surface",
      ("Name",), state_parks, "Pennsylvania's state parks", "https://www.dcnr.pa.gov/StateParks", draw=True, surface="Surface")]
_NONAME = re.compile(r"(?i)^\s*(?:un-?named.*|un-?known.*|no name.*|private|driveway|n/?a|null|none|)\s*$")


def rows(spec, d):
    """One list's records as roads: name, id (what it says: a road cut at every crossing is one record to roadrules.marks where its pieces say the same), what its
    reader says of each, surface, geometry. Records that say nothing are left out."""
    if not len(d):
        return gpd.GeoDataFrame({c: [] for c in ("name", "id", "car", "whose", "cls", "dates", "why", "bike", "surface", "list", "who", "draw")}, geometry=[], crs=d.crs)
    at = d.drop(columns="geometry").astype(object).where(d.drop(columns="geometry").notna(), None).to_dict("records")
    say = [spec["read"](r) for r in at]
    nm = lambda r: next((str(r[c]).strip() for c in spec["name"] if r.get(c) and not _NONAME.match(str(r[c]))), None)
    out = gpd.GeoDataFrame({"name": [nm(r) for r in at], "id": [f"{s.get('car')} {s.get('whose')} {s.get('cls')}" for s in say], **{c: pd.Series([s.get(c) for s in say], dtype=object) for c in ("car", "whose", "cls", "dates", "why", "bike")},
                            "surface": [r.get(spec["surface"]) if spec.get("surface") else None for r in at], "list": spec["key"], "who": spec["who"], "draw": spec["draw"]}, geometry=d.geometry.values, crs=d.crs)
    return out[[bool(s) for s in say]].explode(index_parts=False).reset_index(drop=True)


def read(states, bboxes, crs, esri, note):
    """Every list of these states over the boxes (lon/lat), in crs, stacked. esri: geomatch.esri. A list no server and no saved copy gives is a note, not a stop:
    its roads stay as OpenStreetMap and the Forest Service have them."""
    out = []
    for s in LISTS:
        if not set(s["states"]) & set(states):
            continue
        try:
            d = [esri(s["url"], bb, s["fields"], where=s["where"], pause=1, may_empty=True, ua=UA, fmt=s["fmt"]) for bb in bboxes]
        except Exception as e:
            note(f"{s['who']}'s roads were not read ({str(e)[:140]}): its classes are missing from this map's roads")
            continue
        d = [x for x in d if len(x)]
        if d:
            g = gpd.GeoDataFrame(pd.concat(d, ignore_index=True), crs=4326).drop_duplicates("OBJECTID").to_crs(crs).reset_index(drop=True)
            out.append(rows(s, g))
    return gpd.GeoDataFrame(pd.concat(out, ignore_index=True), crs=crs) if out else None


WHOLE, NEARER_M = 0.9, 1.0     # an open record runs along the whole road, and lies this much nearer to it than the closed one
def _away(lines, recs, at):
    """How far each line lies from its record, on average (m): recs' row at[i], with the list's other pieces that say the same."""
    out = np.zeros(len(lines))
    for i, (g, j) in enumerate(zip(lines, at)):
        q = recs.geometry.values[(recs["id"] == recs["id"].iat[j]).to_numpy(bool)]
        q = shapely.union_all(q[shapely.dwithin(q, g, 100.0)])
        out[i] = shapely.distance(shapely.line_interpolate_point(g, np.linspace(0.02, 0.98, 25), normalized=True), q).mean()
    return out


def join(rd, lists, marks):
    """What the lists say of each road rd (rows of 02e's): a DataFrame (car, whose, cls, dates, why, bike, list) by rd's index, empty where none has it.
    marks: roadrules.marks, whose record a road is by where it lies and what it is called. A list that closes a road, or calls it private, does it by the rule
    for closing: never a highway or a street of another name, and not a short piece at a crossing whose own record, along the whole of it and nearer, is an
    open one (the first 90 ft of the Scotia Range Road took a side road's closing, and no car reached the range, 2026-12-30)."""
    cols = ["car", "whose", "cls", "dates", "why", "bike", "list", "who", "surface"]
    out = pd.DataFrame({c: pd.Series([None] * len(rd), dtype=object) for c in cols})
    share = np.zeros(len(rd))
    if lists is not None:
        for k, g in lists.groupby("list", sort=False):
            hard, shut = g.car.eq("no") | g.whose.eq("private"), None
            for closing in (True, False):
                q = g[hard == closing].reset_index(drop=True)
                if not len(q):
                    continue
                at, s = marks(rd, q, closing=closing)
                ok = (at >= 0) & (s > share)
                if closing:
                    shut = q, np.where(ok, at, -1)
                elif shut:
                    i = np.flatnonzero((at >= 0) & ~ok & (s >= WHOLE) & (shut[1] >= 0))
                    if len(i):
                        lines = rd.geometry.values[i]
                        ok[i] = _away(lines, q, at[i]) + NEARER_M < _away(lines, shut[0], shut[1][i])
                out.loc[ok, cols] = q.loc[at[ok], cols].to_numpy(object)
                share[ok] = s[ok]
    out.index = rd.index
    return out


OPEN_AT, OPEN_OF = np.linspace(0.1, 0.9, 5), 4      # a road is on open land where at least 4 of 5 points along it are: a corner or a crossing is not enough
def on_open_land(said, lines, land):
    """What the lists say (join's table), less "private" where the road runs over a government's land that is open to all (land: drivenet.public_land(open_only=True),
    None when no copy is kept): a list that has every road no town keeps as private has a national forest's too (Texas Falls Road, the timber companies'
    roads over the Bureau of Land Management's land; 2026-12-30). A closing stands, and the card says both."""
    i = np.flatnonzero(said.whose.eq("private"))
    if land is None or not len(land) or not len(i):
        return said
    pts = shapely.line_interpolate_point(np.asarray(lines, dtype=object)[i][:, None], OPEN_AT[None, :], normalized=True)
    on = np.zeros(pts.size, bool)
    on[np.unique(shapely.STRtree(land).query(pts.ravel(), predicate="intersects")[0])] = True
    k = said.index[i[on.reshape(pts.shape).sum(1) >= OPEN_OF]]
    said = said.copy()
    shut = said.loc[k, "car"].eq("no")
    said.loc[k, "why"] = np.where(shut, said.loc[k, "why"].str.replace(": it may be private now", "", regex=False), "on public land, but " + said.loc[k, "why"].astype(str))
    said.loc[k, "whose"] = "open land"
    return said
