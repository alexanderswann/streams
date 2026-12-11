"""Recreation.gov's Recreation Information Database (RIDB), its full export: the federal agencies' facilities (Forest
Service, BLM, Park Service, Corps of Engineers, Reclamation, TVA, Fish and Wildlife Service ...), for accesstable.py
(inventory row 493, read 2026-12-10 under the user's "everything" rule).

The export (one zip of CSVs, about 250 MB) is kept under data/raw/_national/ridb and fetched again when older than
REFRESH_DAYS; a failed fetch keeps the copy at hand (netfetch.keep_old). From it: the facilities that aren't
campgrounds, permits or passes, with a point, and what they are by name and by their listed activities:
  boat ramp / boat launch / boat landing / launch site      -> access, boat ramp (hand launch for canoe or kayak)
  fishing access / fishing site / fishing pier, or a facility whose only water activity is FISHING -> access, walk-in
  trailhead (by name)                                       -> trailhead
  day use / picnic area with FISHING among its activities   -> parking (a public lot by the water)
Campgrounds are left out (the maps' route starts are day-use places; a campground's lot is for its campers).
"""
import os, re, zipfile, datetime as dt
import pandas as pd, geopandas as gpd

URL = "https://ridb.recreation.gov/downloads/RIDBFullExport_V1_CSV.zip"
REFRESH_DAYS = 30
TYPES = {"Facility", "Visitor Center"}
BOAT = re.compile(r"(?i)\b(boat|canoe|kayak|paddle)\s*(ramp|launch|landing|access|put[- ]?in)|\blaunch\s*(site|area|ramp)\b")
HAND = re.compile(r"(?i)\b(canoe|kayak|paddle|hand|carry)")
FISH = re.compile(r"(?i)\b(fishing|angler\w*)\s*(access|site|area|pier|platform|dock)\b|\bfishing\b")
TRAIL = re.compile(r"(?i)\btrail\s*head\b|\btrailhead\b")
DAY = re.compile(r"(?i)\bday[- ]use\b|\bpicnic\b|\briver access\b|\bwater access\b")


def path():
    from config import NATIONAL
    return f"{NATIONAL}/ridb/RIDBFullExport_V1_CSV.zip"


def _fetch(p):
    import netfetch
    os.makedirs(os.path.dirname(p), exist_ok=True)
    netfetch.urlretrieve(URL, p + ".part", read=120, limit=3600)
    if not zipfile.is_zipfile(p + ".part"):
        raise OSError("RIDB: not a whole zip")
    os.replace(p + ".part", p)


def export():
    """The export's path, fetched when missing or older than REFRESH_DAYS (a failed fetch keeps the old copy)."""
    import netfetch
    p = path()
    if not os.path.exists(p) or dt.datetime.now() - dt.datetime.fromtimestamp(os.path.getmtime(p)) > dt.timedelta(days=REFRESH_DAYS):
        netfetch.keep_old(p, lambda: _fetch(p), "RIDB (Recreation.gov)")
    return p


def points(bounds_ll, kinds=("access", "trailhead", "parking")):
    """The facilities in the lon/lat box as accesstable.read()'s rows (EPSG:4326)."""
    W, S, E, N = bounds_ll
    z = zipfile.ZipFile(export())
    f = pd.read_csv(z.open("Facilities_API_v1.csv"), dtype=str, usecols=[
        "FacilityID", "OrgFacilityID", "ParentOrgID", "ParentRecAreaID", "FacilityName", "FacilityTypeDescription", "FacilityLongitude", "FacilityLatitude",
        "Enabled"])
    f["x"], f["y"] = pd.to_numeric(f.FacilityLongitude, errors="coerce"), pd.to_numeric(f.FacilityLatitude, errors="coerce")
    f = f[f.FacilityTypeDescription.isin(TYPES) & f.x.between(W, E) & f.y.between(S, N) & f.Enabled.ne("false")]
    if not len(f):
        return None
    a = pd.read_csv(z.open("EntityActivities_API_v1.csv"), dtype=str, usecols=["ActivityID", "EntityID", "EntityType"])
    acts = a[a.EntityID.isin(f.FacilityID)].groupby("EntityID").ActivityID.apply(set)
    org = pd.read_csv(z.open("Organizations_API_v1.csv"), dtype=str).set_index("OrgID").OrgName
    # the facility's agency: OrgFacilityID holds it in this export (131 = USDA Forest Service); else its parent org, else
    # its recreation area's
    area_org = pd.read_csv(z.open("RecAreas_API_v1.csv"), dtype=str, usecols=["RecAreaID", "ParentOrgID"]) \
        .drop_duplicates("RecAreaID").set_index("RecAreaID").ParentOrgID
    rows = []
    for r in f.itertuples():
        nm = re.sub(r"\s+", " ", str(r.FacilityName or "")).strip()
        if not nm:
            continue
        ac = acts.get(r.FacilityID, set())
        if BOAT.search(nm):
            k, at = "access", "hand launch" if HAND.search(nm) else "boat ramp"
        elif re.search(r"(?i)fishing|angler", nm) or ac & {"11"} and not ac - {"11", "20", "32", "26"}:
            k, at = "access", "fishing pier" if re.search(r"(?i)pier|platform|dock", nm) else "walk-in access"
        elif TRAIL.search(nm):
            k, at = "trailhead", None
        elif DAY.search(nm) and "11" in ac:
            k, at = "parking", None
        else:
            continue
        if k not in kinds:
            continue
        rows.append(dict(name=nm.title() if nm.isupper() else nm, kind=k, atype=at, water=None,
                         source=f"RIDB ({next((org[o] for o in (r.OrgFacilityID, r.ParentOrgID, area_org.get(r.ParentRecAreaID)) if isinstance(o, str) and o in org.index), 'federal')})",
                         url="https://www.recreation.gov/", parking=True if k != "trailhead" else None, status=None,
                         note=None, geometry=gpd.points_from_xy([r.x], [r.y])[0]))
    return gpd.GeoDataFrame(rows, crs=4326) if rows else None
