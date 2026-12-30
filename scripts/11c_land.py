"""Land ownership: who owns each piece of a map, for the maps' "Land ownership" layer (the user, 2026-11-24: "add another
overlay layer that specifically shows public land, private but ngo/open/ non profit land, and strictly private.
include land owner names and their contact info"). 06_map.py adds the layer to both maps when this step has run;
map_land.js draws it from land_data.js, which a page loads the first time the layer is turned on.

Four classes, from PAD-US's own fields (no list of places):
  public    owned by a federal, state or local government or a public district (PAD-US Own_Type FED, STAT, LOC, DIST,
            JNT); where PAD-US doesn't record the owner, by its manager's type (the Corps of Engineers' lakes in
            Georgia are Own_Type UNK)
  open      private conservation or open land: owned by a non-profit or land trust (NGO), or private land PAD-US records
            as open to the public (Pub_Access OA, or RA: by permit, registration or set hours), easements that give
            the public access among them
  tribal    reservations and tribal land (PAD-US's tribal boundaries and holdings): the tribe's rules apply
  private   everything else: private land under a conservation easement without public access, private holdings PAD-US
            records closed or with access unknown, land filed under a local government whose owner is a club, an
            association or a firm by its own name, and all land PAD-US doesn't list. Military land too (x: 1 on the
            piece; landwords.military()): drawn as private land is, in grey, and worded as closed unless the base says
            otherwise. It was "public" until 2026-12-30, and the California rule below said "Open to the public" of
            Beale Air Force Base, which PAD-US itself records as closed
Where PAD-US's holdings overlap (two sources' copies of one park, an easement on a land trust's own land), a piece goes
to the most public owner, then to a holding whose manager is named, then to the smaller holding.

Access is the reaches' own: 11_context.py's restricted and no-public-access holdings (output/<area>/context/
cpad_restricted.gpkg: CPAD's in California, PAD-US's elsewhere), the polygons the stream popups' "⚠ Restricted Access"
and "⚠ No Public Access" read, are cut into the pieces, and a piece inside one says so. This layer and those lines
can't disagree, whatever rule 11_context.py applies to them. On a lake the access is left to the lake's own popup
(05d_lakes.py has a rule of its own). Elsewhere PAD-US's Pub_Access: open (OA); open on foot,
with rules on use (RA that 11_context.py doesn't flag: a licence, a pass, seasons or zones); not recorded (UK). In
California the flags come from CPAD, a newer copy of the records PAD-US has there.
Every official record over a piece is heard (landwords.careful(), 2026-12-30): an agency's own layer that says its land is
open or closed speaks where PAD-US says nothing, and where two say different things the more careful one is said and both
are named. A holding most of which is closed is closed in its slivers too. Tribal land says the tribe's rules, never "open".
Each piece names its own source and day (the table "t"), not the map's list of them.

Names (the user, 2026-11-25: "i want names of owners, clearly private land, clearly public land"): every name PAD-US
gives is shown, easements and private holdings included: the holding's own name, its owner's and manager's, an
easement's holder. The popups say where each comes from and as of when. Owners of private parcels come from the
counties' and states' parcel records in 11d_parcels.py, which runs next. A name PAD-US gives only as a code or a filler
("Unknown", "Private") is left out. Contacts are for organizations only: land_contacts.csv, each organization's own
website and office phone, read from its own pages and matched by organization (agency, unit, state agency, land
trust), never by place. Never a private person's phone, e-mail or address: a private piece links to its county's
official parcel viewer (county_viewers.csv), which has them. An organization with no entry shows its name only; the
biggest of those, and counties with no viewer, are printed as NOTEs. Each named piece of a map gets label spots, which
map_land.js shows once zoomed in.

Sources: PAD-US 4.1 (USGS Gap Analysis Project, public domain; its easements from the National Conservation Easement
Database and state programs), its full-attribute "Manager Name" service: fee holdings, easements, and the tribal and
military boundaries, with their owner, manager, designation and public access. Counties: the Census Bureau's TIGERweb.
Both through netfetch.py (the last good copy when a download fails; "as of" in the popups' source line).

Writes output/<area>/land_data.js: window.LAND = {the pieces (their rings as encoded polylines, simplified together so
neighbours keep one shared edge) and the tables of names, contacts, counties and flags they point to}. A run removes the
old file first, so one that fails leaves the map without the layer, never with an old one (build_stamp.py's publish
gate: 11c_land is a step the drivers go on without).
"""
import os, re, csv, glob, json, datetime as dt, numpy as np, pandas as pd, geopandas as gpd, shapely, pyogrio
from shapely.geometry import box
from config import REGIONS, CRS, EPSG, MAP_OUT, SHARED_DERIVED, NATIONAL, has
import areaclip, netfetch, landsrc, landwords

HERE = os.path.dirname(os.path.abspath(__file__))
PADUS = "https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/Manager_Name_PADUS/FeatureServer/0"
CPAD = "https://gis.cnra.ca.gov/arcgis/rest/services/Boundaries/CPAD_AccessType/MapServer/0"
COUNTIES = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/1"
FIELDS = ("FeatClass,Own_Type,Own_Name,Loc_Own,Mang_Type,Mang_Name,Loc_Mang,Des_Tp,Unit_Nm,State_Nm,Pub_Access,"
          "EsmtHldr,EHoldTyp")
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
GRID_M = 1.0          # every outline is snapped to a 1 m grid before the pieces are cut: two sources' shared edges agree
SIMPLIFY_M = 12       # the pieces are simplified together by this much: 2-3 screen pixels at zoom 15
MIN_PIECE_M2 = 400    # a piece smaller than this after simplifying isn't drawn (a sliver between two sources' edges)
BESIDE_M = 400        # the ground this near a drawn creek that runs on past the map's outline is the layer's too
MOST = 0.5            # a holding closed on this much of its land is closed on the rest of it (slivers between two outlines)
SLIVER_M, SLIVER_M2 = 18, 40_000
NEAR_UNIT_M = 200     # pieces of one name and owner this near each other are one holding
LABEL_M2 = 150_000    # a named part this big gets its name written in it (about 25 screen pixels across at zoom 13)
OUT = f"{MAP_OUT}/land_data.js"
if not os.environ.get("LAND_WHO") and os.path.exists(OUT):
    os.remove(OUT)      # a run that fails leaves the map no land layer, never an old one (build_stamp.py's publish gate)

PUBLIC = {"FED", "STAT", "LOC", "DIST", "JNT", "TERR"}
NAMED = PUBLIC | {"NGO", "TRIB"}        # the owners whose names a piece may show
CLASSES = ["public", "open", "tribal", "private"]        # map_land.js's colours and words, in this order
KIND = {"FED": "fed", "STAT": "state", "LOC": "local", "DIST": "district", "JNT": "joint", "NGO": "ngo",
        "TRIB": "tribe", "TERR": "territory"}
# PAD-US 4 agency codes (Own_Name, Mang_Name), as the popups word them
AGENCY = {"USFS": "USDA Forest Service", "NPS": "National Park Service", "FWS": "U.S. Fish and Wildlife Service",
          "BLM": "Bureau of Land Management", "USACE": "U.S. Army Corps of Engineers", "USBR": "Bureau of Reclamation",
          "TVA": "Tennessee Valley Authority", "DOD": "Department of Defense", "DOE": "Department of Energy",
          "NRCS": "Natural Resources Conservation Service", "NOAA": "NOAA", "BOEM": "Bureau of Ocean Energy Management",
          "ARS": "Agricultural Research Service", "BIA": "Bureau of Indian Affairs",
          "SDC": "conservation department", "SDNR": "natural resources department", "SDOL": "lands department",
          "SFW": "fish and wildlife agency", "SPR": "state parks", "SLB": "state land board", "CNTY": "a county",
          }
# an owner whose name no source gives: what kind it is, said as that and never written on the map as a name
KIND_ONLY = {"CNTY": "A county", "CITY": "A city or town", "UNKL": "A local government", "REG": "A regional agency",
             "RWD": "A water district", "NGO": "A non-profit", "JNT": "Joint owners", "LOC": "A local government",
             "DIST": "A public district", "OTHF": "A federal agency"}
# PAD-US 4 designation types (Des_Tp)
DESIG = {"NF": "National Forest", "NP": "National Park", "NM": "National Monument or Landmark",
         "NRA": "National Recreation Area", "NWR": "National Wildlife Refuge", "NT": "National Scenic or Historic Trail",
         "NSBV": "National Scenic Area", "WA": "Wilderness Area", "WSA": "Wilderness Study Area",
         "WSR": "Wild and Scenic River", "IRA": "Inventoried Roadless Area", "ACEC": "Area of Critical Environmental Concern",
         "NCA": "Conservation Area", "PUB": "National Public Lands", "REC": "Recreation Management Area",
         "RMA": "Resource Management Area", "RNA": "Research Natural Area", "SDA": "Special Designation Area",
         "MIL": "Military Land", "FOTH": "Federal land", "TRIBL": "Native American Land", "SP": "State Park",
         "SW": "State Wilderness", "SCA": "State Conservation Area", "SREC": "State Recreation Area",
         "SRMA": "State Resource Management Area", "SHCA": "State Historic or Cultural Area", "SOTH": "State land",
         "LP": "Local Park", "LREC": "Local Recreation Area", "LCA": "Local Conservation Area",
         "LRMA": "Local Resource Management Area", "LHCA": "Local Historic or Cultural Area", "LOTH": "Local land",
         "PCON": "Private Conservation", "PREC": "Private Recreation or Education", "PPRK": "Private Park",
         "PFOR": "Private Forest Stewardship", "PAGR": "Private Agricultural", "PHCA": "Private Historic or Cultural",
         "POTH": "Private land", "REA": "Research or Educational Area", "HCA": "Historic or Cultural Area",
         "WPA": "Watershed Protection Area", "ACC": "Access Area", "CONE": "Conservation Easement",
         "AGRE": "Agricultural Easement", "FORE": "Forest Stewardship Easement",
         "RECE": "Recreation or Education Easement", "HCAE": "Historic or Cultural Easement", "RANE": "Ranch Easement",
         "OTHE": "Easement", "UNKE": "Easement"}
STATES = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
          "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
          "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
          "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
          "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
          "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY"}
STATE_NAMES = {   # every state and DC (a national table: a map in any state gets its name, 2026-12-03)
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
    "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
# a name field that names no one: PAD-US's codes and fillers
GENERIC = re.compile(r"(?i)^(|unknown.*|unk|unkl|unspecified|other.*|none|n/?a|private.*|pvt|ngo|stat|loc|fed|jnt|"
                     r"desg|city|cnty|county|state|sdnr|sfw|spr|sdc|oths|reg|rwd|us|trib|city land|county land|"
                     r"state fish and wildlife|other state land|state university|state department of .*|"
                     r"unknown (local|federal) government|unknown joint holder|land trust|forest service region.*|"
                     r"(the )?state of [a-z .]+|[a-z]{2,4} state|[a-z .]+ state government|state of [a-z]+ \(\w+\)|"
                     r"us federal|federal|municipality|town|.*\d{5,}.*)$")


def named(x):
    x = re.sub(r"\s+", " ", str(x if isinstance(x, str) else "")).strip()
    return "" if GENERIC.match(x) or landwords.NO_ONE.match(x) else x


def org_name(x, ngo=False):
    """A name as the map shows it (an owner's, a manager's, an easement's holder's, a holding's): '' where PAD-US gives
    only a code or a filler."""
    x = named(x)
    return x if x and re.search(r"[A-Za-z]{3}", x) and not re.fullmatch(r"[A-Z]{0,3}[\d-]+", x) else ""


# ---- the map's boxes ----
boxes = shapely.union_all([box(*v["bbox"]) for v in REGIONS.values()])
_st = areaclip.outline()
area = shapely.set_precision(boxes if _st is None else shapely.intersection(boxes, _st), GRID_M)
shapely.prepare(area)
W, S, E, N = gpd.GeoSeries([boxes], crs=CRS).to_crs(4326).total_bounds


def arcgis(url, fields, what, where="1=1"):
    """Every feature of an ArcGIS layer in the map's boxes, in the area's CRS, as 11_context.py's esri(): a page the
    server can't answer is asked for in smaller ones; the last good copy when the layer can't be read."""
    def fetch():
        feats, off, size, short = [], 0, 1000, False
        while True:
            try:
                r = netfetch.fetch("GET", f"{url}/query", tries=4, timeout=300, headers=UA, params=dict(
                    where=where, geometry=f"{W},{S},{E},{N}", geometryType="esriGeometryEnvelope", inSR=4326,
                    spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=EPSG, f="geojson",
                    resultOffset=off, resultRecordCount=size), ok=lambda r: r.ok and "features" in r.json())
            except netfetch.FetchError:
                if size <= 25:
                    raise
                size //= 4                 # a page too big for the server: smaller ones
                continue
            js = r.json()
            feats += js["features"]
            if not netfetch.more(js, len(js["features"]), size):
                return netfetch.once(feats) if short else feats
            short = short or len(js["features"]) < size
            off += len(js["features"])
    feats = netfetch.last_good(f"land-{netfetch.key(url, where, fields, W, S, E, N, EPSG)}", fetch, what)
    return gpd.GeoDataFrame.from_features(feats, crs=CRS) if feats else gpd.GeoDataFrame(geometry=[], crs=CRS)


def _snap(x):
    try:
        return shapely.set_precision(x, GRID_M)
    except shapely.errors.GEOSException:
        return shapely.set_precision(shapely.buffer(x, 0), GRID_M)


def polys(geoms):
    """Each geometry made flat (NHD's areas carry heights), valid, snapped to the grid, cut to the map and kept to its
    polygons."""
    g = shapely.make_valid(shapely.force_2d(np.asarray(geoms, dtype=object)))
    try:
        g = shapely.set_precision(g, GRID_M)
    except shapely.errors.GEOSException:          # one that snapping can't keep valid: each on its own, buffered
        g = np.asarray([_snap(x) for x in g], dtype=object)
    g = shapely.intersection(g, area)
    out = []
    for x in g:
        if x is None or x.is_empty:
            out.append(shapely.Polygon())
        elif x.geom_type in ("Polygon", "MultiPolygon"):
            out.append(x)
        else:
            ps = [p for p in shapely.get_parts(x) if p.geom_type in ("Polygon", "MultiPolygon")]
            out.append(shapely.union_all(ps, grid_size=GRID_M) if ps else shapely.Polygon())
    return np.asarray(out, dtype=object)


# ---- counties, for the private land's parcel viewer, and for the states the map lies in (land_sources.csv) ----
cty = arcgis(COUNTIES, "GEOID,NAME,STATE", "TIGERweb counties")
if len(cty):
    # the creeks go on past the map's outline by up to half a reach (areaclip.py keeps them by their middle points): the ground beside
    # them there is the layer's too, inside the counties and states the map has, and where the sources were asked (2026-12-30)
    _cg = shapely.make_valid(shapely.force_2d(cty.geometry.values))
    _own = shapely.union_all(_cg[shapely.intersects(_cg, area)])
    _st1 = areaclip.state_outline()
    _run = [gpd.read_file(p_, columns=[]).to_crs(CRS).geometry.values for p_ in sorted(glob.glob(f"{MAP_OUT}/*/streams_scored.gpkg"))]
    _run = np.concatenate(_run) if _run else np.asarray([], dtype=object)
    _run = shapely.difference(_run[~shapely.covered_by(_run, area)], area)
    _run = _run[shapely.length(_run) > 30]
    if len(_run):
        asked = gpd.GeoSeries([box(W, S, E, N).segmentize(0.02)], crs=4326).to_crs(CRS).iloc[0].buffer(-50)
        _more = shapely.intersection(shapely.intersection(shapely.union_all(shapely.buffer(_run, BESIDE_M)), _own), asked)
        _more = _more if _st1 is None else shapely.intersection(_more, _st1)
        _was, area = area.area, shapely.set_precision(shapely.union(area, _more), GRID_M)
        shapely.prepare(area)
        print(f"creeks run {shapely.length(_run).sum() / 1609.34:,.1f} mi past the outline: {(area.area - _was) / 2.59e6:,.1f} sq mi of ground beside them added")
    cty["geometry"] = polys(cty.geometry.values)
    cty = cty[cty.area > 1].reset_index(drop=True)

# ---- PAD-US: fee holdings, easements, tribal and military boundaries ----
def day(what, stated=""):
    """The day of a source as a card says it: its publisher's own, or else the day it was read (a last good copy's own day)."""
    m = re.fullmatch(r"(20\d\d)(0[1-9]|1[0-2])", stated)          # "202612", as WeConservePA writes it
    stated = f"{dt.date(int(m[1]), int(m[2]), 1):%b %Y}" if m else stated
    d = netfetch.stale(what) or dt.date.today()
    return f"as of {stated}" if stated else f"read {d:%b} {d.day}, {d.year}"


PADNAME = "PAD-US 4.1"
SRCS = {PADNAME: [f"{PADNAME} (USGS)", ""]}          # every source's name and day, by its key: what a piece's s points to
pad = arcgis(PADUS, FIELDS, "PAD-US land")
SRCS[PADNAME][1] = day("PAD-US land")
# the agencies' own fishing and wildlife lands, MAPLand access easements and the states' walk-in and access leases
# (accessareas.py, 2026-12-10), in PAD-US's fields: overlaps with PAD-US are settled by the ranking below
import accesspoints, accessareas
_extra = accessareas.holdings(set(accesspoints.area_states()), arcgis)
pad["src"], pad["says"], pad["deal"], pad["right"] = PADNAME, 0, None, None
if _extra is not None and len(_extra):
    pad = pd.concat([pad, _extra.to_crs(CRS)], ignore_index=True)
    for k_ in _extra.src.unique():
        SRCS[k_] = [k_, day(k_)]
for c in FIELDS.split(","):
    if c not in pad:
        pad[c] = None
pad["extra"] = ""
# land_sources.csv: state agencies' own boundary layers, for the states this map's counties lie in, as PAD-US holdings
_states = {STATES.get(str(c)) for c in cty.STATE} if len(cty) else set()
EXTRA = landsrc.applicable(landsrc.sources(), _states)


def told(xp):
    """Which of a state layer's holdings PAD-US has already: one record of the same kind over nearly all of it that says the same of access.
    (PAD-US took them from the same layer some years ago: a second outline a yard off cuts a thousand slivers and tells nobody anything.)"""
    have = pad[pad.src.eq(PADNAME) & (pad.FeatClass.isin(["Fee", "Easement"]) | (pad.FeatClass.eq("Proclamation") & pad.Own_Type.eq("TRIB")))]
    g, p = np.asarray(xp.geometry.values, dtype=object), np.asarray(have.geometry.values, dtype=object)
    out = np.zeros(len(g), bool)
    if not len(p) or not len(g):
        return out
    xi, pi = shapely.STRtree(p).query(g, predicate="intersects")
    word = lambda s: s.where(s.isin(["OA", "RA", "XA"]), "").values
    same = (xp.FeatClass.values[xi] == have.FeatClass.values[pi]) & ((word(xp.Pub_Access)[xi] == word(have.Pub_Access)[pi]) | (word(xp.Pub_Access)[xi] == ""))
    xi, pi = xi[same], pi[same]
    if len(xi):
        (ux, ix), (up, ip) = np.unique(xi, return_inverse=True), np.unique(pi, return_inverse=True)
        a, b = polys(g[ux]), polys(p[up])            # (valid, on one grid, and cut to the map)
        out[xi[shapely.area(shapely.intersection(a[ix], b[ip], grid_size=GRID_M)) >= 0.95 * np.maximum(shapely.area(a[ix]), 1)]] = True
    return out


for xs in EXTRA:
    try:
        xg = arcgis(xs["url"], ",".join(landsrc.fields_of(xs)), xs["name"], xs["where"] or "1=1")
    except Exception as ex:          # noqa: BLE001 (never read before, and its server is out: the map keeps its other land, as with accessareas.py's)
        netfetch.note(f"land source unavailable: {xs['name']} ({netfetch.reason(ex)})")
        continue
    if not len(xg):
        if xs["state"] != "US":            # (a layer of the whole country has nothing on most maps)
            netfetch.note(f"{xs['name']} ({xs['publisher']}): no holdings read on this map")
        continue
    xp = gpd.GeoDataFrame(landsrc.holdings(xs, xg.drop(columns="geometry").to_dict("records")),
                          geometry=xg.geometry.values, crs=CRS)
    for c in FIELDS.split(","):
        if c not in xp:
            xp[c] = None
    xp["extra"], xp["src"], xp["deal"], xp["right"] = xs["key"], xs["key"], None, None
    xp["says"] = xp.Pub_Access.isin(["OA", "RA", "XA"]).astype(int)       # its own access field speaks for it
    SRCS[xs["key"]] = [f"{xs['name']} ({xs['publisher']})", day(xs["name"], xs["as_of"] if re.search(r"\d{4}", xs["as_of"] or "") else "")]
    xp["geometry"] = shapely.make_valid(shapely.force_2d(xp.geometry.values))
    _had = told(xp)
    xp = xp[~_had]
    pad = pd.concat([pad, xp[list(pad.columns)]], ignore_index=True)
    print(f"{xs['key']}: {len(_had):,} holdings in the boxes, {int(_had.sum()):,} of them in PAD-US already")
pad = pad[pad.FeatClass.isin(["Fee", "Easement"]) | (pad.FeatClass.eq("Proclamation") & (
    pad.Own_Type.eq("TRIB") | pad.Mang_Type.eq("TRIB") | pad.Mang_Name.eq("DOD")))].reset_index(drop=True)
pad["geometry"] = polys(pad.geometry.values)
pad = pad[pad.area > 1].reset_index(drop=True)
# a right on the land filed as the land itself, by its own name (32 sq mi of North Carolina's conservation agreements were "public land"):
# an easement, held by the recorded owner; who owns the land it doesn't say
_right = pad.FeatClass.eq("Fee") & pad.Own_Type.ne("PVT") & pad.Unit_Nm.fillna("").str.contains(landwords.RIGHT_ON)
if _right.any():
    print(f"land rules: {int(_right.sum()):,} records of an easement or agreement filed as owned land")
    pad.loc[_right, "EsmtHldr"] = pad.loc[_right, "Loc_Own"]
    pad.loc[_right, "EHoldTyp"] = pad.loc[_right, "Mang_Type"] = pad.loc[_right, "Own_Type"]
    pad.loc[_right, "Mang_Name"] = pad.loc[_right, "Own_Name"]
    pad.loc[_right, ["FeatClass", "Own_Type", "Own_Name", "Loc_Own"]] = ["Easement", "UNK", None, None]
    pad.loc[_right, "Des_Tp"] = np.where(pad.loc[_right, "Unit_Nm"].str.contains(r"(?i)conserv|preserv|deed", regex=True), "CONE", "OTHE")
# and an easement is nobody's public land for its owner type: PAD-US puts the holder's there ("JNT", "STAT") on the farms of whole counties
_typed = pad.FeatClass.eq("Easement") & pad.Own_Type.isin([*PUBLIC, "NGO"]) & ~np.array([landwords.owns_under(*(
    x if isinstance(x, str) else None for x in r)) for r in zip(pad.Own_Type, pad.Loc_Own, pad.EsmtHldr, pad.EHoldTyp, pad.Des_Tp)], bool)
if _typed.any():
    print(f"land rules: {int(_typed.sum()):,} easements whose owner type is only their holder's: on private land")
    pad.loc[_typed, ["Own_Type", "Own_Name", "Loc_Own"]] = ["UNK", None, None]
FC = pad.FeatClass.values
fee, ease, procl = FC == "Fee", FC == "Easement", FC == "Proclamation"
own = pad.Own_Type.fillna("UNK").values
mng = pad.Mang_Type.fillna("UNK").values
# whose type decides: the owner's; on a holding whose owner PAD-US doesn't record, its manager's (not on an easement:
# there the manager is the holder, and the owner of the land is someone else)
typ = np.where(~ease & np.isin(own, ["UNK", "DESG"]), mng, own)
tribal = (typ == "TRIB") | (procl & ((own == "TRIB") | (mng == "TRIB")))
# the names the rules read (landwords.py): military land, and land filed as a local government's that is a club's or a firm's by name
_s = lambda c: [x if isinstance(x, str) else None for x in pad[c]]
units = [landwords.unit_name(x) for x in _s("Unit_Nm")]
military = np.array([landwords.military(*x) for x in zip(FC, *map(_s, ("Own_Name", "Mang_Name", "Loc_Own", "Loc_Mang", "Des_Tp")))], bool) & ~tribal
firm = np.array([landwords.not_public(x) for x in _s("Loc_Own")], bool) & np.isin(typ, list(PUBLIC)) & ~ease & ~procl
_club = np.array([landwords.club(u) or bool(landwords.CLUB.search(o or "")) for (u, _), o in zip(units, _s("Loc_Own"))], bool) & ~ease & ~procl
_golf = np.array([landwords.golf(u) for u, _ in units], bool) & ~ease & ~procl
members = ~military & ~tribal & (firm | _club | (_golf & ~np.isin(typ, list(PUBLIC))))
typ = np.where(members & ~np.isin(own, ["FED", "STAT"]), "PVT", typ)
hunters = pad.deal.notna().values & pad.Pub_Access.eq("H").values           # open to hunters by agreement, and nothing said of others
cls = np.select([military, tribal, (typ == "PVT") & members, procl | np.isin(typ, list(PUBLIC)), typ == "NGO",
                 pad.Pub_Access.isin(["OA", "RA"]).values], ["private", "tribal", "private", "public", "open", "open"], "private")
# what each says of its access before the others are heard (landwords.py's codes)
acc = np.where(pad.Pub_Access.isin(["OA", "RA", "XA"]), pad.Pub_Access, "UK").astype(object)
acc = np.select([military, tribal, members, hunters, _golf & np.isin(acc, ["OA", "RA", "UK"])], ["M", "T", "C", "H", "G"], acc)
for w_, n_ in (("military", military), ("a club's, an association's or a firm's by name", members), ("golf courses", acc == "G")):
    if n_.any():
        print(f"land rules: {int(n_.sum()):,} holdings {w_}")
# overlapping holdings: the most public first (a public body's land, a tribe's, a land trust's, then private land open
# to the public; fee holdings before easements), then one whose manager is named, then the smaller
known = np.array([bool(named(a)) or b not in ("UNK", "") for a, b in zip(pad.Loc_Mang, pad.Mang_Name.fillna(""))])
# military land goes before any other record of the same ground, a federal or a state park's too: the more careful word (2026-12-30)
rank = ((np.select([military, (cls == "public") | (members & np.isin(own, list(PUBLIC))), cls == "tribal", typ == "NGO", cls == "open"], [-1, 0, 1, 2, 3], 4) * 3
         + np.where(fee, 0, np.where(ease, 1, 2))) * 2 + ~known) * 1e12 + pad.area.values
rank = rank + np.where(pad.extra.values != "", 5e11, 0)       # a land_sources.csv holding yields to PAD-US's of its kind
# and one that gives an owner alone, no name and no word of access, to every other record of the ground: an easement that says "open with rules"
# and names the state forest it lies on tells a visitor more than "the state's, access not said"
rank = rank + np.where((pad.extra.values != "") & fee & pad.Unit_Nm.isna().values & ~pad.Pub_Access.isin(["OA", "RA", "XA"]).values, 1e14, 0)
pad["cls"], pad["typ"], pad["acc"] = cls, typ, acc
print(f"PAD-US 4.1: {len(pad):,} holdings in the boxes:", pad.groupby(["FeatClass", "cls"]).size().to_dict())

# ---- 11_context.py's restricted and closed holdings: the reaches' access flags. CPAD's are read whole here:
# 11_context.py's file leaves out the ones under 2,000 m2, and 283 closed or restricted holdings of water districts and the like in
# and around Los Angeles said "Open to the public" for it ----
fp = f"{MAP_OUT}/context/cpad_restricted.gpkg"
cpad = None
if has("cpad"):
    try:
        cpad = arcgis(CPAD, "ACCESS_TYP,UNIT_NAME,MNG_AGNCY", "CPAD", "ACCESS_TYP <> 'Open Access'")
    except Exception as e:      # noqa: BLE001 (no network and no copy)
        netfetch.note(f"CPAD's holdings by access not read ({netfetch.reason(e)}): the flags of 11_context.py's file, without the small ones")
if cpad is not None and len(cpad):
    flags = cpad[["ACCESS_TYP", "UNIT_NAME", "geometry"]].reset_index(drop=True)
elif os.path.exists(fp):
    flags = gpd.read_file(fp).to_crs(CRS)
else:
    netfetch.note("no context/cpad_restricted.gpkg (11_context.py not run): the land layer shows no access flags")
    flags = gpd.GeoDataFrame({"ACCESS_TYP": [], "UNIT_NAME": []}, geometry=[], crs=CRS)
flags["geometry"] = polys(flags.geometry.values)
flags = flags[flags.area > 1].reset_index(drop=True)
# CPAD's "Unknown Access" is no warning: it says that nobody recorded it (a flag until 2026-12-30)
unknown = flags.ACCESS_TYP.eq("Unknown Access").values
FLAGSRC = "CPAD" if has("cpad") else PADNAME
SRCS.setdefault(FLAGSRC, ["California Protected Areas Database (GreenInfo Network)", day("CPAD")])

# ---- water: the map's lakes (05d_lakes.py) and NHD's river areas. Water no holding covers is no one's private land:
# it isn't drawn (the Lakes layer draws the lakes). A lake inside a holding keeps the holding's words but makes no
# claim on access: the lake's own popup gives it, by 05d_lakes.py's own rule, until 05d reads publicland.py too (R13's
# follow-up, general-rules 2026-11-24) ----
wat, lake_ = [], []
if os.path.exists(f"{SHARED_DERIVED}/lakes.gpkg"):
    wat.append(gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg").to_crs(CRS).geometry.values)
    lake_.append(np.ones(len(wat[-1]), bool))
_bb = tuple(gpd.GeoSeries([boxes], crs=CRS).to_crs(4269).total_bounds)
for hu in sorted({h for v in REGIONS.values() for h in v["hu4"]}):
    p_ = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"          # as areaclip.river() reads them
    if os.path.exists(p_):
        lyr = next(l for l in pyogrio.list_layers(p_)[:, 0] if l.lower() == "nhdarea")
        a_ = gpd.read_file(p_, layer=lyr, bbox=_bb, columns=["ftype"])
        a_.columns = [c.lower() if c != "geometry" else c for c in a_.columns]
        wat.append(a_[a_.ftype == 460].to_crs(CRS).geometry.values)        # StreamRiver
        lake_.append(np.zeros(len(wat[-1]), bool))
water = polys(np.concatenate(wat)) if wat else np.asarray([], dtype=object)
is_lake = np.concatenate(lake_) if lake_ else np.zeros(0, bool)
_w = shapely.area(water) > 1 if len(water) else np.zeros(0, bool)
water, is_lake = water[_w], is_lake[_w]

# ---- what each holding says ----
STRS = {}            # the names, one table the pieces point to


def s_(x):
    if not x:
        return None
    if x not in STRS:
        STRS[x] = len(STRS)
        S_.append(x)
    return STRS[x]


S_ = []


def body(kind, code, loc, st, county):
    """The name of an owner, manager or holder: its own where PAD-US gives one, else what its code names (a federal agency, the state,
    this county); '' where no source names it (KIND_ONLY then says what kind of owner it is)."""
    if kind == "FED" and code in AGENCY:
        return AGENCY[code]
    n = org_name(loc, ngo=kind == "NGO")
    if n:
        n = landwords.owner_name(n, st)
        return CANON.get((kind, st, n.lower()), n)
    if kind == "STAT":
        return f"State of {STATE_NAMES.get(st, st)}" + (f" ({AGENCY[code]})" if code in AGENCY else "")
    if kind == "LOC" and code == "CNTY" and county:
        return county
    return ""


def kind_of(kind, code):
    """What kind of owner it is, where no source names it: "A city or town"."""
    return "" if kind == "TRIB" else KIND_ONLY.get(code) or KIND_ONLY.get(kind) or ("A federal agency" if kind == "FED" else "")


def read_csv(name, key):
    p = os.path.join(HERE, name)
    if not os.path.exists(p):
        netfetch.note(f"no {name}: the land layer has nothing from it")
        return []
    with open(p, newline="", encoding="utf-8") as f:          # (the file's own notes are its "#" lines)
        return [r for r in csv.DictReader(ln for ln in f if not ln.startswith("#")) if r.get(key)]


# contacts: the organizations' own pages, matched by organization on "kind|code|state|name|unit" (body() above)
# what the agencies' and owners' own pages say of their land ("a State Forest Use Permit is needed from age 16"): data/access_rules.csv's rows
# with a `land`, matched on "name @ owner" as accesssites.on_land() does, said on the land's card with the page and the day it was read
import accesswords
RULES, RULED = [(re.compile(r["land"]), (r["words"], r["src"], r["url"], r["read"])) for r in accesswords.table() if r.get("land")], {}
CONTACTS = [(re.compile(r["match"], re.I), r) for r in read_csv("land_contacts.csv", "match")]
VIEWERS = {r["geoid"]: r for r in read_csv("county_viewers.csv", "geoid")}
ORGS, CTY, FLAGS, missing = {}, {}, {}, {}


def contact(who):
    for i, (rx, r) in enumerate(CONTACTS):
        if rx.search(who):
            return ORGS.setdefault(i, len(ORGS))
    return None


def county_ix(c):
    if c < 0:
        return None
    r = cty.iloc[c]
    geoid = str(r.GEOID)
    if geoid not in CTY:
        v = VIEWERS.get(geoid) or VIEWERS.get(geoid[:2]) or {}
        CTY[geoid] = (len(CTY), [f"{r.NAME}, {STATES.get(str(r.STATE), str(r.STATE))}", v.get("name", ""),
                                 v.get("url", ""), v.get("at_point", "")])
    return CTY[geoid][0]


def flag_ix(g, own_name=""):
    """The flag's entry: its status and its holding's name, as 11_context.py's file gives them, and its date."""
    u = flags.UNIT_NAME.iloc[g] if isinstance(flags.UNIT_NAME.iloc[g], str) else ""
    asof = re.search(r"\s*\(as of [^)]*\)$", u)
    unit = u[:asof.start()].strip() if asof else u.strip()
    key = (flags.ACCESS_TYP.iloc[g], unit, asof.group(0).strip() if asof else "")
    return FLAGS.setdefault(key, len(FLAGS))


# one state agency, one name: the spellings land_contacts.csv holds to be one agency ("CT Department of Environmental Protection", "State of
# Connecticut - DEEP") take the name the agency's own layer gives it, else the one most of the holdings have
CANON, _sp = {}, {}
_stof = [x if isinstance(x, str) else "" for x in pad.State_Nm]
for t_, c_, l_, st_, src_ in [*zip(own, pad.Own_Name, pad.Loc_Own, _stof, pad.src), *zip(mng, pad.Mang_Name, pad.Loc_Mang, _stof, pad.src)]:
    if t_ == "STAT" and org_name(l_):
        n_ = landwords.owner_name(org_name(l_), st_)
        who_ = f"state||{st_ or next(iter(_states), '')}|{named(l_)}|"
        i_ = next((i for i, (rx, r) in enumerate(CONTACTS) if rx.search(who_)), None)
        if i_ is not None:
            _sp.setdefault((i_, st_), {}).setdefault(n_, [0, 0])[src_ != PADNAME] += 1
for (_, st_), ns_ in _sp.items():
    best_ = max(ns_, key=lambda n: (ns_[n][1] > 0, sum(ns_[n]), len(n), n))
    for n_ in ns_:
        CANON[("STAT", st_, n_.lower())] = CANON[("STAT", "", n_.lower())] = best_

# The words of each holding: its class, name, owner, manager, kind, public access, easement holder and contact; the
# pieces it covers take them, with their county's parcel viewer and the access flags over them (below)
cty_of = np.full(len(pad), -1)
if len(cty) and len(pad):
    hi, ci = shapely.STRtree(cty.geometry.values).query(shapely.point_on_surface(pad.geometry.values), predicate="within")
    cty_of[hi] = ci
HP, WHO = [], []
for h, r in enumerate(pad.itertuples()):
    c = int(cty_of[h])
    county = cty.NAME.iloc[c] if c >= 0 else ""
    st = r.State_Nm if isinstance(r.State_Nm, str) and r.State_Nm else STATES.get(str(cty.STATE.iloc[c]), "") if c >= 0 else ""
    p = {"c": CLASSES.index(r.cls), "a": r.acc}
    if military[h]:
        p["x"] = 1                 # military: drawn as private land is, in grey (map_land.js)
    unit, its_owner = units[h]
    d = DESIG.get(r.Des_Tp if isinstance(r.Des_Tp, str) else "")
    who = ""
    if r.typ in NAMED or r.FeatClass == "Proclamation":
        # a public, tribal or non-profit holding: its name, its owner, and its manager where that is another
        p["n"] = s_(org_name(unit))
        # one body when owner and manager are of one type and code (two wordings of one agency): its better name
        same = own[h] == mng[h] and str(r.Own_Name) == str(r.Mang_Name)
        o_loc = r.Loc_Own if org_name(r.Loc_Own) or not same else r.Loc_Mang
        o_ = body(own[h], r.Own_Name, o_loc, st, county) if own[h] in NAMED else ""
        m_ = body(mng[h], r.Mang_Name, r.Loc_Mang, st, county) if mng[h] in NAMED and not ease[h] and not same else ""
        p["o"] = s_(o_)
        if not o_ and (kind_of(own[h], r.Own_Name) if own[h] in NAMED else ""):
            p["w"] = s_(kind_of(own[h], r.Own_Name))        # nobody's name in the record: what kind of owner it is
        if m_ and m_.lower() != o_.lower():
            p["m"] = s_(m_)
        if p["n"] is not None and S_[p["n"]].lower() in (o_.lower(), m_.lower()):
            p.pop("n")                 # the holding is named for its owner: said once
        # whom to ask: the manager, else the owner. "kind|code|state|names|unit": what land_contacts.csv matches
        k_, c_ = (mng[h], r.Mang_Name) if m_ else (own[h], r.Own_Name)
        if k_ not in NAMED and mng[h] in NAMED:
            k_, c_ = mng[h], r.Mang_Name
        if k_ in NAMED:
            nms = (r.Loc_Mang, r.Loc_Own) if m_ else (r.Loc_Own, r.Loc_Mang)
            who = (f"{KIND.get(k_, k_.lower())}|{c_}|{st}|" + " / ".join(dict.fromkeys(named(x) for x in nms if named(x)))
                   + f"|{named(r.Unit_Nm)}")
        if d:
            p["d"] = s_(d)
    else:
        # a private holding (or one whose owner PAD-US doesn't record): its name and its owner's, as PAD-US gives them
        p["n"] = s_(org_name(unit))
        o_ = landwords.owner_name(org_name(r.Loc_Own) or its_owner, st) if (org_name(r.Loc_Own) or its_owner) else ""
        if o_:
            p["o"] = s_(o_)
        if p["n"] is not None and o_ and S_[p["n"]].lower() == o_.lower():
            p.pop("n")
        if r.FeatClass != "Easement" and r.cls == "open":
            p["d"] = s_("Private land open to the public")
    if isinstance(r.deal, str):
        p["u"] = s_(r.deal)        # the owner lets the public on by an agreement: no easement, and the agency doesn't hold the land
        p.pop("d", None)
    elif ease[h]:
        # an easement: the land's owner keeps the land, the holder (a land trust, an agency) holds the easement
        p["e"] = 1
        ht = r.EHoldTyp if isinstance(r.EHoldTyp, str) else ""
        hc = r.Mang_Name if mng[h] == ht and isinstance(r.Mang_Name, str) else ""         # the holder's agency code
        hn = org_name(r.EsmtHldr)
        hn = landwords.owner_name(hn, st) if hn else body(ht, hc, "", st, county) if ht in NAMED else ""
        hn = CANON.get((ht, st, hn.lower()), hn)
        if hn:
            p["h"] = s_(hn)
        words_ = landwords.right_words(r.Des_Tp, r.right)
        if words_ != "a conservation easement":
            p["z"] = s_(words_)        # a farm easement, an access easement, a right of way: said as what it is
        if ht in NAMED:
            who = f"easement|{ht}|{st}|{named(r.EsmtHldr)}|{hc}"
        if d and "d" not in p:
            p["d"] = s_(d)
    if who:
        k = contact(who)
        if k is not None:
            p["k"] = k
    p["s"] = list(SRCS).index(r.src)
    if not military[h] and not tribal[h]:
        said_ = f"{org_name(unit) or ''} @ {S_[p['o']] if p.get('o') is not None else ''}".lower()
        ru_ = [RULED.setdefault(r_, len(RULED)) for rx, r_ in RULES if rx.search(said_)]
        if ru_:
            p["ru"] = ru_
    if members[h] and not firm[h] and own[h] in PUBLIC:
        p["q"] = 1                 # filed under a public owner, and a members' club by its name: the card says both
    p["_y"] = r.typ not in NAMED and not military[h]       # land a private owner keeps (or one PAD-US doesn't name): the parcel viewer
    HP.append(p)
    WHO.append(who)
pad["who"] = WHO
if os.environ.get("LAND_WHO"):
    # the organizations and their area on this map, matched or not: for writing land_contacts.csv
    w = pad[pad.who.ne("")].assign(sqmi=pad.area / 2.59e6).groupby("who").sqmi.sum().sort_values(ascending=False)
    hit = {x: next((r["name"] for rx, r in CONTACTS if rx.search(x)), "") for x in w.index}
    pd.DataFrame({"area": os.environ.get("AREA", ""), "who": w.index, "sqmi": w.round(2).values,
                  "contact": [hit[x] for x in w.index]}).to_csv(os.environ["LAND_WHO"], index=False)
    print(f"{len(w):,} organizations, {sum(map(bool, hit.values())):,} with a contact: {os.environ['LAND_WHO']}")
    raise SystemExit(0)

# ---- the pieces: every outline cut against every other ----
# (the owners' own rules of closed land inside a forest or a city's land, a condor sanctuary, a town's drinking water, are cut out of it too:
# closedwaters.py's table, which the creeks and places read)
import closedwaters
SHUT = [(row_, polys([g_.buffer(-edge_)])[0]) for row_, g_, edge_ in closedwaters.areas(CRS, land=True) if g_.intersects(area)]
SHUT = [(row_, g_) for row_, g_ in SHUT if not g_.is_empty]
lines = shapely.boundary(np.concatenate([[area], pad.geometry.values, flags.geometry.values, [g_ for _, g_ in SHUT], water,
                                         cty.geometry.values if len(cty) else []]).astype(object))
net = shapely.union_all(lines[~shapely.is_empty(lines)], grid_size=GRID_M)
faces = np.asarray(shapely.get_parts(shapely.polygonize(shapely.get_parts(net))))
pts = shapely.point_on_surface(faces)
keep = shapely.contains_xy(area, shapely.get_x(pts), shapely.get_y(pts))
faces, pts = faces[keep], pts[keep]


def covering(geoms, order):
    """For each piece, the index of the holding of `geoms` that covers it and comes first by `order`; -1 for none."""
    out = np.full(len(pts), -1)
    if len(geoms):
        pi, gi = shapely.STRtree(geoms).query(pts, predicate="within")
        d = pd.DataFrame({"p": pi, "g": gi, "o": np.asarray(order)[gi]}).sort_values(["p", "o", "g"]).drop_duplicates("p")
        out[d.p.values] = d.g.values
    return out


hold = covering(pad.geometry.values, rank)
wet = covering(water, np.where(is_lake, 0, 1))          # a lake before a river area where both are
cnty = covering(cty.geometry.values, np.arange(len(cty))) if len(cty) else np.full(len(pts), -1)
# every flagged holding over a piece, "No Public Access" first: a reach there names one of them
fl_of, un_of = [[] for _ in range(len(pts))], np.zeros(len(pts), bool)
if len(flags):
    pi, gi = shapely.STRtree(flags.geometry.values).query(pts, predicate="within")
    for p_, g_ in sorted(zip(pi, gi), key=lambda t: (t[0], flags.ACCESS_TYP.iloc[t[1]] != "No Public Access", t[1])):
        if unknown[g_]:
            un_of[p_] = True
        else:
            fl_of[p_].append(g_)
print(f"{len(faces):,} pieces cut; {int((hold >= 0).sum()):,} in PAD-US holdings, "
      f"{sum(map(bool, fl_of)):,} under access flags")
# what else is recorded of the ground of each piece: an agency's own layer that speaks of access, and another record of the same holding
_un = [landwords.unit_key(u, "") for u, _ in units]
_says, _src = pad.says.values == 1, pad.src.values
heard = [[] for _ in range(len(pts))]
if len(pad):
    pi, gi = shapely.STRtree(pad.geometry.values).query(pts, predicate="within")
    for p_, g_ in sorted(zip(pi.tolist(), gi.tolist())):
        h_ = hold[p_]
        # (an easement's word is of the right it holds, not of the land: "Closed" on a trust's easement doesn't close the national forest under it)
        if g_ != h_ and not (FC[g_] == "Easement" and h_ >= 0 and FC[h_] != "Easement") and acc[g_] in ("OA", "RA", "XA") and (_says[g_] or (_un[g_] and _un[g_] == _un[h_])):
            heard[p_].append((acc[g_], _src[g_]))

shut_by = [[] for _ in range(len(pts))]
for row_, core_ in SHUT:
    in_ = np.flatnonzero(shapely.within(pts, core_))
    if len(in_):
        d_ = dt.date.fromisoformat(row_["d"]) if row_.get("d") else None
        SRCS[row_["s"]] = [row_["s"], f"read {d_:%b} {d_.day}, {d_.year}" if d_ else ""]
        i_ = RULED.setdefault((row_["t"], row_["s"], row_["u"], row_["d"]), len(RULED))
        for p_ in in_:
            heard[p_].append(("XA", row_["s"]))
            shut_by[p_].append(i_)

says = [None] * len(faces)          # (code, its source, (another code, its source) or None)
for i in range(len(faces)):
    h = int(hold[i])
    if h < 0:
        continue
    if acc[h] in ("M", "T", "C", "H"):
        filed = pad.Pub_Access.iloc[h]
        says[i] = (acc[h], _src[h], (filed, _src[h]) if acc[h] == "C" and filed in ("OA", "RA") else None)
        continue
    if wet[i] >= 0 and is_lake[wet[i]]:
        says[i] = ("L", _src[h], None)             # access on a lake: its own popup's (above)
        continue
    own_word = "OA" if acc[h] == "G" else acc[h]
    said = [(own_word, _src[h])] + [({"No Public Access": "XA"}.get(flags.ACCESS_TYP.iloc[g], "RA"), FLAGSRC) for g in fl_of[i]] + heard[i]
    code, src_, other = landwords.careful(said)
    if un_of[i] and code == "OA" and not heard[i]:
        code, src_, other = "UK", FLAGSRC, ("OA", _src[h])      # CPAD, the newer record, doesn't know it as open
    says[i] = ("G" if acc[h] == "G" and code == "OA" else code, src_, other)

# one holding, one word: where most of a holding (its pieces of one name and owner, near each other) is closed, what is left of it
# between two sources' outlines is closed too (an easement's edge that runs a few yards inside the park's)
_ar = shapely.area(faces)
_of = {}
for i in range(len(faces)):
    h = int(hold[i])
    if says[i] and says[i][0] in ("OA", "RA", "UK", "XA", "G") and cls[h] in ("public", "open"):
        k_ = landwords.unit_key(units[h][0], pad.Loc_Own.iloc[h]) or ("", h)
        _of.setdefault(k_, []).append(i)
evened = 0
for k_, ix in _of.items():
    if not {"XA"} < {says[i][0] for i in ix}:
        continue
    ix = np.array(ix)
    near_ = shapely.get_parts(shapely.union_all(shapely.buffer(shapely.envelope(faces[ix]), NEAR_UNIT_M / 2)))
    where_ = shapely.STRtree(near_).query(pts[ix], predicate="within")
    for n_ in range(len(near_)):
        me = ix[where_[0][where_[1] == n_]]
        shut = np.array([says[i][0] == "XA" for i in me], bool)
        if len(me) and _ar[me][shut].sum() >= MOST * _ar[me].sum():
            by = next(iter([says[i][1] for i in me if says[i][0] == "XA"]), None)
            # (a sliver: a strip under 20 yards wide, or a corner under 10 acres and a twentieth of what is closed; a bigger part keeps its own word)
            thin = 2 * _ar[me] / np.maximum(shapely.length(faces[me]), 1) < SLIVER_M
            small = _ar[me] <= min(SLIVER_M2, 0.05 * _ar[me][shut].sum())
            for i in me[~shut & (thin | small)]:
                says[i], evened = ("XA", by, (says[i][0].replace("G", "OA"), says[i][1]) if says[i][0] != "UK" else None), evened + 1
if evened:
    print(f"{evened:,} slivers of holdings most of which is closed say so too")

props = []
_ix = {k: i for i, k in enumerate(SRCS)}
for i in range(len(faces)):
    h = int(hold[i])
    if h >= 0:
        p = dict(HP[h])
        if p.pop("_y"):
            p["y"] = county_ix(int(cnty[i]))
        if "k" not in p and WHO[h]:
            missing[WHO[h]] = missing.get(WHO[h], 0) + faces[i].area
    elif wet[i] >= 0:
        props.append(None)             # water no holding covers: not drawn
        continue
    else:
        p = {"c": 3, "y": county_ix(int(cnty[i]))}
    if p.get("y") is None:
        p.pop("y", None)
    on_lake = h >= 0 and wet[i] >= 0 and is_lake[wet[i]]
    if h >= 0:
        p["a"], by_, other = says[i]
        if other or by_ != _src[h]:          # said by another record than the holding's own, or said otherwise by another: named
            p["v"] = [_ix[by_]] + ([other[0], _ix[other[1]]] if other else [])
        if p["c"] == 1 and typ[h] != "NGO" and p["a"] in ("XA", "UK"):
            p["c"] = 3                       # private land that was "open" by one record alone, and another says it is closed
            p.pop("d", None) if FC[h] != "Easement" else None
    if shut_by[i] and not on_lake:
        p["ru"] = p.get("ru", []) + shut_by[i]
    own_nm = S_[p["n"]] if h >= 0 and p.get("n") is not None else ""
    fl = [] if on_lake else [flag_ix(g, own_nm) for g in fl_of[i]]
    if fl:
        p["g"] = list(dict.fromkeys(fl))
    props.append(p)

# ---- merged by what they say, simplified together, smallest dropped ----
key = pd.Series([json.dumps(p, sort_keys=True) if p is not None else "" for p in props])
groups = {k: v for k, v in key.groupby(key).indices.items() if k}
gkeys = list(groups)
geoms = np.asarray([shapely.coverage_union_all(faces[groups[k]]) for k in gkeys], dtype=object)
geoms = shapely.coverage_simplify(geoms, SIMPLIFY_M)
parts, pkeys = [], []
for k, g in zip(gkeys, geoms):
    for q in shapely.get_parts(g):
        if q.geom_type == "Polygon" and q.area >= MIN_PIECE_M2:
            parts.append(q)
            pkeys.append(k)
land = gpd.GeoDataFrame({"k": pkeys}, geometry=parts, crs=CRS)
land["c"] = [json.loads(k)["c"] for k in land.k]
# where a piece's name is written (map_land.js, once zoomed in): inside each of its parts big enough to hold it
_nm = np.asarray([json.loads(k).get("n") is not None or json.loads(k).get("o") is not None for k in land.k])
_big = _nm & (land.area.values >= LABEL_M2)
land["lab"] = None
if _big.any():
    import shapely.ops
    land.loc[_big, "lab"] = gpd.GeoSeries([shapely.ops.polylabel(q, 10) for q in land.geometry.values[_big]],
                                          crs=CRS).to_crs(4326).values
tot = land.area.sum()
print("land:", ", ".join(f"{CLASSES[c]} {land.area[land.c == c].sum() / 2.59e6:,.0f} sq mi "
                         f"({land.area[land.c == c].sum() / tot:.0%})" for c in range(4)),
      f"| {len(land):,} polygons in {len(gkeys):,} groups")


# ---- written out: encoded polylines (Google's, 1e-5 degrees, as map_routes.js) ----
def enc(ring):
    out, la0, lo0 = [], 0, 0
    for lo, la in ring:
        la1, lo1 = round(la * 1e5), round(lo * 1e5)
        if (la1, lo1) == (la0, lo0) and out:
            continue
        for d in (la1 - la0, lo1 - lo0):
            v = ~(d << 1) if d < 0 else d << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        la0, lo0 = la1, lo1
    return "".join(out)


ll = land.to_crs(4326)
feats = []
for k, gk in ll.groupby("k", sort=False):
    p = json.loads(k)
    p["r"] = [[enc(list(q.exterior.coords)[:-1])] + [enc(list(h.coords)[:-1]) for h in q.interiors] for q in gk.geometry]
    labs = [[round(q.y * 1e5), round(q.x * 1e5)] for q in gk.lab if q is not None]
    if labs:
        p["l"] = labs
    feats.append(p)
crow = {i: r for i, (rx, r) in enumerate(CONTACTS)}
_xs = [x for x in EXTRA if (pad.extra == x["key"]).any()]
LAND = {"built": dt.date.today().isoformat(), "src": "PAD-US 4.1 (USGS)" + netfetch.asof("PAD-US land") +
        "".join(f"; {x['name']} ({x['publisher']})" for x in _xs),
        "t": list(SRCS.values()), "cpad": has("cpad"), "s": list(STRS),
        "o": [[crow[i]["name"], crow[i].get("url", ""), crow[i].get("phone", "")] for i in sorted(ORGS, key=ORGS.get)],
        "y": [v for _, v in sorted(CTY.values())], "g": [list(k) for k in FLAGS],
        "ru": [list(k) for k in RULED], "f": feats}
with open(OUT + ".tmp", "w") as f:
    f.write("window.LAND=" + json.dumps(LAND, separators=(",", ":"), ensure_ascii=False) + ";\n")
os.replace(OUT + ".tmp", OUT)
print(f"land_data.js {os.path.getsize(OUT) / 1e6:.2f} MB: {len(feats):,} pieces, {len(ORGS)} contacts, "
      f"{len(CTY)} counties ({sum(1 for _, v in CTY.values() if v[2])} with a parcel viewer), {len(FLAGS)} flags")
for w_, a_ in sorted(missing.items(), key=lambda t: -t[1])[:12]:
    if a_ > 2e6:
        netfetch.note(f"no contact in land_contacts.csv for {w_}: {a_ / 2.59e6:,.1f} sq mi of the map")
for g_, (_, v) in sorted(CTY.items()):
    if not v[2]:
        netfetch.note(f"no parcel viewer in county_viewers.csv for {v[0]} ({g_})")

# ---- what the agencies say of their own access sites today (closed and why, the season, a fee, whose site), for the places' cards: read with the
# land each build, later than 02e_access.py's points, which 06_map.py puts it on (accesswords.py, accesssites.py) ----
try:
    import accesswords, accesspoints
    accesswords.save(f"{MAP_OUT}/context/access_words.json", accesspoints.area_states(), accesspoints.area_bounds())
except Exception as e:          # (the land layer above is written: it never fails for this)
    netfetch.note(f"the agencies' words on their access sites were not read ({netfetch.reason(e)}): the cards have 02e_access.py's few")
