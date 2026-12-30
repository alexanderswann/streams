"""The lake layer of the maps, called by 06_map.py: 05d_lakes.py's lakes with their approach and drive times
(08_hike.py writes hike_lakes.csv per range, 09_drive.py the trailheads' drive times), wilderness, the 2D layer with
popups and tooltips, the same features for the 3D map (X3D["lakes"], X3D["lake_depth"]), and lakes.csv / lakes.gpx.
Measured depth contours (lake_bathymetry.py's lake_depth.gpkg) are their own layer. Areas without lakes.gpkg get
nothing.

Fill: blue where the fisheries agency lists game fish or the newest record is of trout there, grey where the agency lists
none or the newest survey that could have caught trout caught none (lakesurveys.verdict: headline, colour, tooltip and
species filter by one rule), pale blue where nothing says either way. A dashed edge marks a lake whose lidar showed no
level water (it may be dry or marsh part of the year).
Each lake also carries its trout species for the maps' species filter (map_filter.js), as the reaches do ("sp",
06_map.py): a capital where a dated record at the lake names one (its records, the agency's surveys and stocking at it),
the small letter where the fisheries agency's list of its game fish does (Wyoming's); X3D["lake_species"] counts them.
"""
import os, re, json, numpy as np, pandas as pd, geopandas as gpd, shapely, folium
import landnames     # a holding's name only where the maps may print it: never a private individual's
from html import escape as hesc
from branca.element import MacroElement, Template
from config import REGIONS, MAP_OUT, SHARED, SHARED_DERIVED, HOME, CRS
from units import ft, mi, acres     # what the maps show is imperial (units.py)

FILL = {"fish": "#1c7ed6", "none": "#adb5bd", "unknown": "#a5d8ff"}
EDGE = {"fish": "#0b4f8a", "none": "#5c636a", "unknown": "#4a90c2"}
FT = 3.28084
# Wyoming Game & Fish's lake classes, as the popups say them
KIND = {"Alpine Lakes": "alpine lake (Game & Fish class)", "Lowland Lakes": "lowland lake (Game & Fish class)",
        "Lowland Reservoirs": "lowland reservoir (Game & Fish class)", "Trout Farm Ponds": "trout farm pond",
        "Unsuitable Standing Waters": "standing water Game & Fish rates unsuitable for fish"}
from lakedata import SALMONIDS as SCI     # the trout family's names, as the popups say them
import closedwaters  # land closed to entry
import lakeaccess    # may you go there: access points on its shore, closed areas, water supply
import lakedepth     # a lake's depth, and what the number is
import lakesurveys   # what a lake's records come to: the headline, and whose survey a survey was
import fishspecies, spread, troutspecies   # the trout species a record or a list names (map_filter.js's species filter, 2026-11-30)


def _flown(d):
    """A lidar survey's dates, '2017-04-14 to 2018-05-25', as months: '2017-04 to 2018-05', or one month."""
    s, e = (d.split(" to ") + [d])[:2]
    return s[:7] if s[:7] == e[:7] else f"{s[:7]} to {e[:7]}"


class ContourClick(MacroElement):
    """A click on a depth contour opens its lake's popup: over a deep lake the lines cover much of the water."""
    _template = Template("""{% macro script(this, kwargs) %}
{{ this.contours }}.on('click', function (e) {
  var lid = e.layer && e.layer.feature && e.layer.feature.properties.lid;
  if (!lid) return;
  {{ this.lakes }}.eachLayer(function (l) {
    if (l.feature && l.feature.properties.lid === lid) l.fire('click', {latlng: e.latlng}, true);
  });
});
{% endmacro %}""")

    def __init__(self, contours, lakes):
        super().__init__()
        self.contours, self.lakes = contours, lakes


def _named_reaches(done, crs, key):
    """The drawn reaches that carry a name, in crs, with the name as key() reads it (column k); None without any."""
    parts = [gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg", columns=["name"])
             for r in done if os.path.exists(f"{MAP_OUT}/{r}/streams_scored.gpkg")]
    parts = [p_[p_.name.notna()] for p_ in parts if "name" in p_]
    parts = [p_ for p_ in parts if len(p_)]
    if not parts:
        return None
    st = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=parts[0].crs).to_crs(crs)
    st["k"] = [key(n) for n in st.name]
    return st[st.k != ""].reset_index(drop=True)


def _record_label(kind, year, species):
    """The line a lake's popup shows for a fish sample: its source and year, then the shown species."""
    return f"{kind} {int(year) if pd.notna(year) else ''}: {', '.join(species)}".replace("  ", " ").replace(" :", ":")


def _on_reach(st, pt, k, within=150):
    """Whether the point lies within `within` m of a named reach whose name reads k."""
    if st is None or not k:
        return False
    return any(st.k.iat[j] == k for j in st.sindex.query(pt.buffer(within), predicate="intersects"))


SURVEY_M = 20      # how far outside a lake's outline a survey of it can have its point (the outline's own error)
SIGHT_M = 100      # 11_context.py: a sighting this near a lake of 2 ha or more (or by a stocked one) scores no creek
CREEK_M = 150      # spread.ANCHOR_M: how near a sighting's point must lie to its reach


def _creeks(done, crs):
    """The drawn reaches outside the lakes (a line through a lake has no popup of its own), in crs; None without any."""
    st = [gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg", columns=["in_lake"]) for r in done
          if os.path.exists(f"{MAP_OUT}/{r}/streams_scored.gpkg")]
    st = [s_[~s_.in_lake.fillna(False).astype(bool)] if "in_lake" in s_ else s_ for s_ in st]
    return gpd.GeoDataFrame(pd.concat(st, ignore_index=True), crs=st[0].crs).to_crs(crs) if st else None


def _nameless_at(e, near, lk, st):
    """The lake (its row) an agency's sample that names no water was taken at: the nearest drawn lake within SIGHT_M,
    where no creek within that distance is nearer; None otherwise. Alaska's Freshwater Fish Inventory names no water at
    any of its sites: a sample out on a lake went to the line through the lake, which has no popup, so the lake's
    sockeye, whitefish and lake trout showed nowhere (kenai fish_recall, 2026-12-28). Not GBIF's points (05d_lakes.py
    gives a lake its own, sightings() the rest) nor one good only to 0.75 mi."""
    if e.kind.startswith(("GBIF record", "iNaturalist")) or not near:
        return None
    d = {i: lk.geometry.iat[i].distance(e.geometry) for i in near}
    i = min(d, key=d.get)
    if d[i] > SIGHT_M:
        return None
    if d[i] > 0 and st is not None and len(st.sindex.query(e.geometry, predicate="dwithin", distance=d[i])):
        return None
    return i


def sightings(done, lk=None):
    """The sightings 11_context.py leaves to a lake (iNaturalist's and GBIF's records of trout_evidence.gpkg and
    salmon_evidence.gpkg, their "lake") that no lake drawn within SIGHT_M names, with where the maps show each (home):
      lake     the drawn lake within SIGHT_M is the nearest water: load() adds it to that lake's records
      creek    a creek within CREEK_M is nearer than that lake: 06_map.py shows it on the creek
      nearby   no drawn lake within SIGHT_M (the lake it lay at isn't drawn): the water around it, reported nearby
    Display only: none of them scores a creek. Before, they were in no popup at all: 05d_lakes.py takes GBIF's records
    within 50 m of a shore, 11_context.py keeps a sighting within 100 m of one off the creeks (kenai_test, 2026-12-25:
    two rainbow trout 6 and 8 m from a creek, 81 and 94 m from a lake; 464 of the 14 live maps' 1,582 lake
    sightings, 186 of them one rounded point: gbiffish.rounded, 06_map.py's). None without any."""
    import gbiffish
    p = f"{SHARED_DERIVED}/lakes.gpkg"
    lk = lk if lk is not None else gpd.read_file(p) if os.path.exists(p) else None
    parts = []
    for n in ("trout_evidence", "salmon_evidence"):
        if os.path.exists(f"{MAP_OUT}/context/{n}.gpkg"):
            e = gpd.read_file(f"{MAP_OUT}/context/{n}.gpkg").to_crs(4326)
            e = e[e.kind.isin(["iNaturalist", "GBIF record"]) & e.lake.fillna(False).astype(bool)
                  & e.trout.fillna(False).astype(bool)]
            e = e[~gbiffish.rounded(e.geometry.y, e.geometry.x)]
            parts.append(e[["kind", "year", "trout", "label", "geometry"]].assign(water=None))
    parts = [e for e in parts if len(e)]
    if not parts:
        return None
    crs = lk.crs if lk is not None else CRS
    sg = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326).to_crs(crs)
    one = lambda s: s | ({"sockeye", "kokanee"} if s & {"sockeye", "kokanee"} else set())       # (one species, two forms)
    spp = [one(troutspecies.named(str(l_)) & set(troutspecies.SPECIES)) for l_ in sg.label]
    sg = sg[[bool(s_) for s_ in spp]].reset_index(drop=True)
    spp = [s_ for s_ in spp if s_]
    near = {i: [] for i in range(len(sg))}
    if lk is not None and len(lk) and len(sg):
        for i, j in zip(*lk.sindex.query(sg.geometry.values, predicate="dwithin", distance=SIGHT_M)):
            near[i].append(j)
    named = {j: one(set().union(*_lake_named(lk.iloc[j]))) for j in {j for v in near.values() for j in v}}
    keep = [i for i in range(len(sg)) if not (spp[i] <= set().union(set(), *[named[j] for j in near[i]]))]
    st = _creeks(done, crs)
    home = []
    for i in keep:
        pt = sg.geometry.iat[i]
        dl = min((lk.geometry.iat[j].distance(pt) for j in near[i]), default=None)
        q = st.sindex.query(pt, predicate="dwithin", distance=CREEK_M) if st is not None else []
        dc = min((st.geometry.iat[j].distance(pt) for j in q), default=None)
        home.append("nearby" if dl is None else "creek" if dc is not None and dc < dl else "lake")
    return sg.iloc[keep].assign(home=home).reset_index(drop=True)


def load(done, places=None):
    """lakes.gpkg (the area's CRS) with access, drive and wilderness columns and lat / lon of a point inside, or None."""
    p = f"{SHARED_DERIVED}/lakes.gpkg"
    if not os.path.exists(p):
        return None
    lk = gpd.read_file(p)
    if "rules" in lk and lk["rules"].fillna("").str.contains("Seasonally closed water", regex=False).any():
        import lakesources
        lk = lakesources.vt_closed_only(lk, lakesources.vt_closed_ponds(tuple(lk.to_crs(4326).buffer(0.03).total_bounds)))
    # each lake's drainage and fork: 05c_drainages.py's outlines at the lake's label point (05d_lakes.py: its outlet,
    # or a point inside it). Looked up here since 2026-11-21, so that 05d_lakes.py can run before the reaches are made
    dparts = [gpd.read_file(f"{MAP_OUT}/{r}/drainages.gpkg") for r in done if os.path.exists(f"{MAP_OUT}/{r}/drainages.gpkg")]
    if dparts and "label_x" in lk and lk.label_x.notna().any():
        dr = gpd.GeoDataFrame(pd.concat(dparts, ignore_index=True), crs=dparts[0].crs).to_crs(lk.crs)
        at = gpd.GeoDataFrame(geometry=gpd.points_from_xy(lk.label_x, lk.label_y), index=lk.index, crs=lk.crs)
        j = gpd.sjoin(at[lk.label_x.notna().values], dr[["drainage", "fork", "geometry"]], how="left", predicate="within")
        j = j[~j.index.duplicated()]
        lk["drainage"], lk["fork"] = j.drainage.reindex(lk.index).values, j.fork.reindex(lk.index).values
    parts = [pd.read_csv(f"{MAP_OUT}/{r}/hike_lakes.csv") for r in done if os.path.exists(f"{MAP_OUT}/{r}/hike_lakes.csv")]
    if parts:   # a lake on a box edge is reached from the box with the quicker approach
        h = pd.concat(parts, ignore_index=True).sort_values("approach_min", na_position="last").drop_duplicates("lid")
        lk = lk.merge(h, on="lid", how="left")
        ths = [gpd.read_file(f"{MAP_OUT}/{r}/trailheads.gpkg") for r in done if os.path.exists(f"{MAP_OUT}/{r}/trailheads.gpkg")]
        if ths:
            th = gpd.GeoDataFrame(pd.concat(ths, ignore_index=True), crs=ths[0].crs).to_crs(4326)
            lk = lk.merge(pd.DataFrame({"th_id": th.th_id, "th_road": th.road, "drive_min": th.get("drive_min"),
                                        "drive_km": th.get("drive_km"), "th_lat": th.geometry.y.round(6),
                                        "th_lon": th.geometry.x.round(6), "th_closed": th.get("closed_now")}),
                          on="th_id", how="left")
    for c in ("approach_min", "bike_min", "walk_min", "bike_check", "bike_check_min", "route_km", "th_road", "drive_min",
              "drive_km", "th_lat", "th_lon", "th_id", "th_closed"):
        if c not in lk:
            lk[c] = np.nan if c not in ("bike_check", "th_road", "th_id", "th_closed") else None
    # wilderness, from 11_context.py
    lk["wilderness"] = None
    wp = f"{MAP_OUT}/context/wilderness.gpkg"
    if os.path.exists(wp):
        wd = gpd.read_file(wp).to_crs(lk.crs)
        for i, g in zip(lk.index, lk.geometry):
            hit = wd[wd.intersects(g)]
            if len(hit):
                lk.loc[i, "wilderness"] = hit.loc[hit.geometry.intersection(g).area.idxmax(), "wilderness"]
    # the state agency's stocking and survey records at the lake (11_context.py's trout evidence; iNaturalist comes
    # through GBIF already): a lake record within 150 m of the shore, or one naming the lake within 2 km
    # (agency_ev: every one of them, [year or 0, line, found trout, a stocking]; agency_recs: the lines lakes.csv keeps)
    lk["agency_recs"], lk["agency_ev"], lk["frogs"] = None, None, False
    tp = f"{MAP_OUT}/context/trout_evidence.gpkg"
    # and the lake-only records 05d_lakes.py writes beside the lakes (New York: DEC's stocking list and lake fishing list)
    rp = f"{SHARED_DERIVED}/lake_records.gpkg"
    tparts = [gpd.read_file(p_).to_crs(lk.crs) for p_ in (tp, rp) if os.path.exists(p_)]
    if tparts:
        te = gpd.GeoDataFrame(pd.concat(tparts, ignore_index=True), crs=lk.crs)
        te = te[te.kind != "iNaturalist"]
        # ... but a sighting beside the lake that its GBIF records don't have is the lake's to show (sightings)
        sg = sightings(done, lk)
        sg = sg[sg.home == "lake"] if sg is not None else None
        if sg is not None and len(sg):
            te = gpd.GeoDataFrame(pd.concat([te, sg.assign(lake=True).drop(columns="home")], ignore_index=True), crs=lk.crs)
        # the shown species of samples no trout record carries (11_context.py's fish_evidence: report tables, GBIF records,
        # the other agencies' surveys): at a lake only by its name, as a lake's own record (fish_recall, feather_yuba,
        # 2026-12-18: Rollins Reservoir's brown trout and kokanee, a report table's, were in no lake's popup)
        fp = f"{MAP_OUT}/context/fish_evidence.gpkg"
        if os.path.exists(fp):
            fe = gpd.read_file(fp).to_crs(lk.crs)
            fe = fe[~fe.kind.isin({"iNaturalist", "iNaturalist (GBIF)"})]
            fe = fe[[not troutspecies.named(k_) for k_ in fe.kind]]
            sh = [[x for x in str(v).split(", ") if x and fishspecies.shown(x)] for v in fe.species]
            # a sample the trout evidence already carries is not added again, but by sample and species, not by the kind
            # of source: CT DEEP's electrofishing samples are in both files (the trout evidence keeps the stocked ones
            # and a few others, labelled by kind "CT DEEP survey"), and cutting every sample of that kind dropped
            # Mashapaug Pond's rainbow and brook trout (1992-2011), Beach Pond's brook trout, Roseland Lake's brown
            # trout (ne_ct fish_recall 2026-12-21). A sample is dropped only where a trout record of its kind, year and
            # place already names every species it shows.
            had = {}
            for k_, y_, g_, l_ in zip(te.kind, te.year, te.geometry.centroid, te.label):
                had.setdefault((k_, y_ if pd.notna(y_) else 0, round(g_.x), round(g_.y)), set()).update(troutspecies.named(l_, "kokanee"))
            sh = [x if set().union(set(), *[troutspecies.named(s_, "kokanee") for s_ in x])
                  - had.get((k_, y_ if pd.notna(y_) else 0, round(g_.x), round(g_.y)), set()) else []
                  for x, k_, y_, g_ in zip(sh, fe.kind, fe.year, fe.geometry.centroid)]
            # (cut first, then named: named from the uncut table, a record carried another record's agency and year, right
            # species but "NJDEP survey record 2022" on Pennsylvania's Chambers Lake; 2026-12-18 to 12-25)
            fe = fe[[bool(x) for x in sh]]
            # (a GBIF record by its dataset, which its label names: "MARIS (state agency surveys)")
            who_ = [re.sub(r"\s*\d{4}$", "", l_) if k_.startswith("GBIF record") and isinstance(l_, str) and l_ else k_ for k_, l_ in zip(fe.kind, fe.label if "label" in fe else fe.kind)]
            fe = fe.assign(label=[_record_label(k_, y_, x) for k_, y_, x in zip(who_, fe.year, [x for x in sh if x])],
                           trout=True, lake=False)
            # a record that stands for a square (spread.SQUARE) is the lake's where that lake is all the water in it
            sq_ = np.flatnonzero(fe.kind.eq(spread.SQUARE))
            if len(sq_):
                st_ = _creeks(done, lk.crs)
                at_ = spread.lake_alone(fe.geometry.iloc[sq_], st_ if st_ is not None else lk.iloc[:0][["geometry"]], lk.geometry.values)
                g_, l_ = fe.geometry.to_numpy().copy(), np.zeros(len(fe), bool)
                for i, j in zip(sq_, at_):
                    if j is not None:
                        g_[i], l_[i] = lk.geometry.iat[j].representative_point(), True
                fe = fe.set_geometry(gpd.GeoSeries(g_, index=fe.index, crs=fe.crs)).assign(lake=l_)
            if len(fe):
                te = gpd.GeoDataFrame(pd.concat([te, fe[["kind", "water", "year", "trout", "lake", "label", "geometry"]]],
                                                ignore_index=True), crs=lk.crs)
        key = lambda v: "".join(ch for ch in str(v).lower() if ch.isalnum()) if isinstance(v, str) else ""
        # the same name in another word order or with a filler word: "Gregory Lake" is Lake Gregory, "Hansen Dam
        # Lake" is Hansen Dam Recreation Lake
        words = lambda v: frozenset(re.findall(r"[a-z0-9]+", v.lower())) - {"the", "recreation", "area"} if isinstance(v, str) else frozenset()
        names = [{key(n) for n in (r.name, r.gnis_name, r.agency_name) if isinstance(n, str)} for r in lk.itertuples()]
        wsets = [{words(n) for n in (r.name, r.gnis_name, r.agency_name) if isinstance(n, str)} for r in lk.itertuples()]
        st = _named_reaches(done, lk.crs, key)
        creeks = _creeks(done, lk.crs)
        got, named_by = {}, {}
        # CDFW's surveys of its high mountain lakes: the water each was of, by its number, area and point (lakesurveys.py), not the
        # drawn lake nearest to it
        hl, at_hl = lakesurveys.high_lakes(lk.crs, lk.buffer(2000).total_bounds), None
        hl_of, elsewhere = {}, 0
        if hl is not None:
            at_hl = lakesurveys.drawn(hl, lk, lambda n, i: bool(key(n)) and (key(n) in names[i] or words(n) in wsets[i]))
            lk.loc[lk.index[sorted({i for i, f in zip(at_hl, hl.frogs) if f and i >= 0})], "frogs"] = True
            cd = np.flatnonzero(te.kind.eq(lakesurveys.CDFW))
            a_, b_ = hl.sindex.nearest(te.geometry.iloc[cd], max_distance=5, return_all=False)
            hl_of = {cd[k]: j for k, j in zip(a_, b_)}
        for n_, e in enumerate(te.itertuples()):
            if n_ in hl_of:
                h = hl.iloc[hl_of[n_]]
                i, (how, found) = at_hl[hl_of[n_]], h.surveys.get(int(e.year), ("", "t" if e.trout else ""))
                if i < 0:                             # a water the map doesn't draw: nobody else's
                    elsewhere += 1
                    continue
                part = h.ha < 0.5 * lk.ha.iat[i]
                line, trout = lakesurveys.words(str(e.label), how, found, part) if found else (str(e.label), bool(e.trout))
                got.setdefault(i, []).append((int(e.year), line, trout, False))
                if isinstance(e.water, str) and e.water.strip() and not part:
                    named_by.setdefault(i, set()).add(e.water.strip())
                continue
            near = [i for i in lk.sindex.query(e.geometry.buffer(2000), predicate="intersects")]
            if not near:
                continue
            named = [i for i in near if key(e.water) and (key(e.water) in names[i] or words(e.water) in wsets[i])]
            # by position only a lake's own record: a stream's stocking or survey point beside a pond is the stream's
            # (the Blue Ridge tailwater's stocking point lies in a 5 ha pool of the Toccoa; CT DEEP's stream surveys
            # sit at the inlets and outlets of 44 Connecticut ponds)
            lake_rec = getattr(e, "lake", False)
            lake_rec = bool(lake_rec) if pd.notna(lake_rec) else False
            survey = "survey" in str(e.kind) and "stock" not in str(e.kind)
            # ("Andover Lake, Unnamed tributary to", "Beach Pond Trib": a sample of the creek, whatever its reader said)
            if survey and re.search(r"(?i)\btrib(?:utar(?:y|ies))?\b|\bou?t?flow\b", str(e.water or "")):
                continue
            # and by name not a creek's record at a water body that carries the creek's name (NHD's wide spots and
            # mill ponds: "Butte Creek", 0.2 acres, had the creek's three ODFW surveys from 5,079 ft up the valley,
            # "Table Rock Fork", 0.3 acres, seven from up to 6,382 ft: or_cascades 2026-12-23). A record that is not a
            # lake's own, lies over 150 m from the water body and on a drawn reach of that name is the stream's
            if named and not lake_rec and _on_reach(st, e.geometry, key(e.water)):
                named = [i for i in named if lk.geometry.iat[i].distance(e.geometry) <= 150]
            # (a stocking point lies at the ramp, a survey's in the lake: farther off it was of another water)
            close = [i for i in near if lk.geometry.iat[i].distance(e.geometry) <= (SURVEY_M if survey else 150)] if lake_rec else []
            pick = named or close
            if not pick and not key(e.water):
                at = _nameless_at(e, near, lk, creeks)
                pick = [] if at is None else [at]
            if pick:
                i = min(pick, key=lambda i: lk.geometry.iat[i].distance(e.geometry))
                got.setdefault(i, []).append((int(e.year) if pd.notna(e.year) else 0, str(e.label), bool(e.trout),
                                              bool(re.search(r"(?i)stock", str(e.kind)))))
                if lake_rec and isinstance(e.water, str) and not named:
                    named_by.setdefault(i, set()).add(e.water.strip())
        for i, v in got.items():
            v = sorted(set(v), reverse=True)
            # the 6 newest, and any older one that names a species (or kind) none of those kept does: the lake's
            # species are read from these (species_code), so a record cut off would drop its species (la 2026-12-18:
            # Silverwood Lake's brown trout, NAS 2000, behind six newer stockings)
            keep, seen = [], set()
            for n_, (_, l_, *_) in enumerate(v):
                sp_ = troutspecies.named(l_, "kokanee", with_kinds=True)
                if n_ < 6 or sp_ - seen:
                    keep.append(l_)
                    seen |= sp_
            lk.loc[lk.index[i], "agency_recs"] = json.dumps(keep)
            lk.loc[lk.index[i], "agency_ev"] = json.dumps(v)
        if elsewhere:
            print(f"lakes: {elsewhere:,} of CDFW's lake surveys were of waters this map doesn't draw (left off the lakes beside them)")
        # a lake without a name takes the one its own stocking or survey record gives it (Yucaipa Lake, CDFW)
        for i, w in named_by.items():
            if not isinstance(lk.name.iat[i], str) and len(w) == 1:
                lk.loc[lk.index[i], ["name", "name_src"]] = [w.pop(), "agency list"]
    for c in ("name", "agency_name"):          # an agency's empty cell is no name ("<Null>", NCWRC)
        if c in lk:
            lk.loc[lk[c].astype("string").str.fullmatch(r"(?i)\s*<?(null|none|n/a)>?\s*").fillna(False).to_numpy(bool), c] = None
    lk["depth_report"] = lakedepth.reports(lk)
    pk, nid = f"{SHARED}/parking_trailheads.gpkg", f"{MAP_OUT}/context/nid_dams.gpkg"
    pk = places if places is not None else gpd.read_file(pk) if os.path.exists(pk) else None        # (accesssites.clean's, at the map step)
    lk["shore_access"] = lakeaccess.shore(lk, pk)
    lk["site_shut"] = lakeaccess.shut_sites(lk, pk)
    lakeaccess.other_names(lk, pk)
    lk["closed"] = lakeaccess.closed(lk, closedwaters.areas(lk.crs, f"{SHARED}/netcache"))
    lk["supply"] = lakeaccess.supply(lk, gpd.read_file(nid) if os.path.exists(nid) else None)
    pt = lk.geometry.representative_point().to_crs(4326)
    lk["lat"], lk["lon"] = pt.y.round(6).values, pt.x.round(6).values
    # Oncorhynchus nerka at the lake by its scientific name (troutspecies.named's nerka): sockeye where a water a source
    # lists for sockeye (11_context.py's salmon and trout waters) reaches the lake, kokanee, the lake form, elsewhere
    lk["nerka"] = "kokanee"
    sw = [gpd.read_file(p_).to_crs(lk.crs) for p_ in (f"{MAP_OUT}/context/salmon_waters.gpkg",
                                                     f"{MAP_OUT}/context/wild_trout_waters.gpkg") if os.path.exists(p_)]
    sw = [w_[[("sockeye" in troutspecies.named(d_)) for d_ in w_.Designation]] for w_ in sw if "Designation" in w_]
    sw = [w_ for w_ in sw if len(w_)]
    if sw:
        su = shapely.union_all(np.concatenate([w_.geometry.values for w_ in sw]))
        lk.loc[lk.distance(su).to_numpy() <= 100, "nerka"] = "sockeye"
    return lk


def _events(r):
    """The lake's fish records, newest first, as lakesurveys.verdict reads them: (year or 0, line, found trout, a stocking, good
    only to 0.75 mi), the agencies' (agency_ev) before GBIF's (records: one line per species and source) of the same year."""
    ev = [(*e, False) for e in json.loads(r.agency_ev)] if isinstance(getattr(r, "agency_ev", None), str) else []
    seen = set()
    for x in json.loads(r.records) if isinstance(getattr(r, "records", None), str) else []:         # newest first
        k = (x["species"], x["source"], bool(x.get("near")))
        if k in seen:
            continue
        seen.add(k)
        ev.append((x.get("year") or 0, f"{SCI.get(x['species'], x['species'])}: {x['source']}" + (f" {x['year']}" if x.get("year") else "")
                   + (", within 0.75 mi" if x.get("near") else ""), True, False, bool(x.get("near"))))       # (05d_lakes.py)
    return sorted(ev, key=lambda e: -e[0])


def _fish(r):
    """(class, headline, the record lines newest first, the tooltip's words) for a lake row. Wyoming lists every lake's game
    fish ("None" too): its list is the headline there."""
    ev = _events(r)
    v = lakesurveys.verdict(ev)
    every = lakesurveys.lines(ev, v["show"])
    if isinstance(r.game_fish, str) and r.game_fish != "None":
        return "fish", f"{r.game_fish} ({r.agency})", every, r.game_fish
    if r.game_fish == "None":
        return "none", f"No game fish ({r.agency})", every, "no game fish listed"      # (a record against it: the conflict line)
    if getattr(r, "agency", None) == "Wyoming Game & Fish" and v["short"] == "no trout record":
        v["short"] = "no fish record"
    return v["cls"], v["head"], every, v["short"]


def species_code(r):
    """The lake's trout species for the species filter, in the reaches' code (06_map.py "sp"; troutspecies.CODE): the
    capital where a dated record at the lake names it (05d_lakes.py's records by their scientific names; the state
    agency's survey and stocking labels at it), the small letter where the agency's list of its game fish does
    (Wyoming Game & Fish's: Toppings Lake 1, "Grayling"). None for a lake neither names one. Salmon, steelhead and char
    the same way (2026-12-02); a record of Oncorhynchus nerka is the lake's nerka (load: sockeye or kokanee)."""
    found, listed = _lake_named(r)
    c = "".join((troutspecies.CODE[x] if x in found else "") + (troutspecies.CODE[x].lower() if x in listed else "")
                for x in troutspecies.SPECIES)
    return c or None


def _lake_named(r):
    """The species and kinds (troutspecies.KINDS) a dated record at the lake names, and those its agency's list does. A record
    that may be another water's (within 0.75 mi) names none here, nor one older than the last survey that caught no trout
    (lakesurveys.verdict: the filter finds the lakes whose headline has trout)."""
    ev = _events(r)
    v = lakesurveys.verdict(ev)
    nk = getattr(r, "nerka", "kokanee") or "kokanee"
    # (a dated record of a species added on 2026-12-02 counts from troutspecies.RECORDS_SINCE on, as on the streams)
    old_ = set(troutspecies.ADDED) | {k for k, w in troutspecies.KINDS.items() if w[0] in troutspecies.ADDED}
    found = set()
    for x in json.loads(r.records) if isinstance(getattr(r, "records", None), str) else []:
        if v["cls"] != "none" and not x.get("near") and (x.get("year") or 0) >= v["since"]:
            found |= troutspecies.named(x.get("species"), nk, with_kinds=True) - (old_ if (x.get("year") or 0) < troutspecies.RECORDS_SINCE else set())
    for y, line, trout, *_ in json.loads(r.agency_ev) if isinstance(getattr(r, "agency_ev", None), str) else []:
        if v["cls"] != "none" and trout and y >= v["since"]:
            found |= troutspecies.named(line, nk, with_kinds=True)
    gf = getattr(r, "game_fish", None)
    if gf == "None":                       # (the headline: no game fish)
        return set(), set()
    return found, troutspecies.named(gf, nk, with_kinds=True) if isinstance(gf, str) else set()


def kinds_code(r):
    """The lake's kinds (subspecies, runs, a whitefish species) as the reaches' "ssp" (06_map.py): ",SNC,yct,", the
    capital where a dated record at the lake names it, small where only its agency's list does. None for none."""
    found, listed = _lake_named(r)
    t = [k.upper() for k in troutspecies.KINDS if k in found] + [k for k in troutspecies.KINDS if k in listed and k not in found]
    return "," + ",".join(t) + "," if t else None


def _size(ha):
    return acres(ha)


def popup(r, approach, profile=None):
    """The lake's popup (cls, html, tip, short). profile(name, x, y): the link to that creek's profile where it opens at
    the point (x, y; the lakes' CRS), or None (06_map.py: only where 12_profiles.py draws it there)."""
    cls, fish, recs, short = _fish(r)
    # the outlet creek's profile, or the profile of the named water an unnamed outlet flows to (05d_lakes.py's
    # outlet_links): the first that 12_profiles.py draws where that outlet leaves the shore or gets to it; else none
    plink = None
    ol_ = getattr(r, "outlet_links", None)
    if profile is not None and isinstance(ol_, str) and ol_:
        for n_, x_, y_ in json.loads(ol_):
            plink = profile(n_, x_, y_)
            if plink:
                break
    nm = r.name if isinstance(r.name, str) else "Unnamed lake"
    alt = r.agency_name if isinstance(r.agency_name, str) and r.agency_name != nm else None
    kind = " / ".join(KIND.get(t, t) for t in r.lake_type.split(" / ")) if isinstance(r.lake_type, str) and r.lake_type else r.ftype
    el = ft(r.elev_m) + (
        f" · water level by lidar, {_flown(r.lidar_dates)}" if r.elev_src == "lidar water level" and isinstance(r.lidar_dates, str) else
        f" · lidar water surface (not flattened), {_flown(r.lidar_dates)}" if str(r.elev_src).startswith("lidar water surface")
        and isinstance(r.lidar_dates, str) else
        f" · {r.elev_src}" if str(r.elev_src).startswith(("normal level", "its shoreline")) else "")
    conn = []
    if isinstance(r.outlet_name, str):
        conn.append(f"outlet {r.outlet_name}")
    elif r.outlets:
        conn.append("outlet (unnamed)")
    if isinstance(r.inlet_names, str):
        conn.append(f"inlets {r.inlet_names}")
    elif r.inlets:
        conn.append(f"{r.inlets} unnamed inlet{'s' if r.inlets > 1 else ''}")
    gm = f"https://www.google.com/maps/@?api=1&map_action=map&center={r.lat:.5f},{r.lon:.5f}&zoom=16&basemap=satellite"
    shut, site = getattr(r, "closed", None), lakeaccess.on_site(r)
    shut = shut if isinstance(shut, dict) else None
    land, warn = lakeaccess.land(r, landnames.lake_land(r.land) if isinstance(getattr(r, "land", None), str) else None)
    acc = (approach(r, r.th_left) if hasattr(r, "th_left") else approach(r)) + (f" · route about {mi(r.route_km)}" if pd.notna(r.route_km) else "")
    rows = [("Type", hesc(f"{kind} · {_size(r.ha)}")), ("Elevation", hesc(el)),
            ("Fish", f"<b>{hesc(fish)}</b>" + ("<br>" + "<br>".join(hesc(x) for x in recs[:5]) if recs else "")
             + (f"<br>{hesc(r.survey)}" if isinstance(getattr(r, "survey", None), str) else "")
             + (f"<br><span class='warn'>Also recorded, not on the agency's list: {hesc(r.also_recorded)}</span>"
                if isinstance(getattr(r, "also_recorded", None), str) else "")
             + (f"<br><span class='warn'>{hesc(lakesurveys.FROGS)}</span>" if getattr(r, "frogs", False) is True else "")),
            ("Depth", hesc(lakedepth.say(r))),
            ("Water", hesc("; ".join(conn) if conn else r.connection)),
            ("Access", f"<span class='warn'>{hesc(shut['t'][0].lower() + shut['t'][1:])}</span>" if shut else hesc(acc)),
            *([("On site", hesc(site))] if site and not shut else []),
            *([("Rules", hesc("; ".join(x for x in (getattr(r, "designation", None), getattr(r, "rules", None)) if isinstance(x, str))))]
              if isinstance(getattr(r, "designation", None), str) or isinstance(getattr(r, "rules", None), str) else []),
            ("Land", hesc(land) + (f" <span class='warn'>· {hesc(warn)}</span>" if warn else ""))]
    note = [x for x in (r.conflict, r.water_note, r.private_shore,
                        f"{r.wilderness} (no bikes)" if isinstance(r.wilderness, str) else None,
                        f"{r.drainage} · {r.fork}" if isinstance(r.drainage, str) and r.fork != r.drainage else r.drainage)
            if isinstance(x, str) and x]
    # the agency's own name for it, where it differs (Wyoming Game & Fish; NCWRC's "Calderwood Reservoir")
    who = r.name_who if isinstance(getattr(r, "name_who", None), str) else {"Wyoming Game & Fish": "Game & Fish"}.get(r.agency, r.agency) if isinstance(r.agency, str) else "agency"
    html = (f"<div class='pp'><b>{hesc(nm)}</b>" + (f"<div class='dw'>Also called {hesc(alt)} ({hesc(who)})</div>" if alt else "")
            + "".join(f"<div class='shut'>{hesc(n_)}{hesc(' is c' + t_[1:] if t_.startswith('Closed') else ': ' + t_)}<span>Source: {hesc(s_)}</span></div>" for n_, t_, s_ in (getattr(r, "site_shut", None) or []))
            + "<table>" + "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in rows) + "</table>"
            + ("".join(f"<div class='warn'>{hesc(x)}</div>" if x in (r.conflict, r.water_note, r.private_shore) else
                       f"<div class='dw'>{hesc(x)}</div>" for x in note))
            + f"<div class='dm'>Outline: {hesc(str(r.src_outline))}"
            + (f" (NHD {acres(r.nhd_ha)})" if pd.notna(r.nhd_ha) and str(r.src_outline).startswith("lidar") else "")
            + (f"; {hesc(r.outline_note)}" if isinstance(r.outline_note, str) else "")
            + {"OpenStreetMap": " · name from OpenStreetMap", "survey": " · name from the depth survey",
               "agency list": " · name from the state's stocking or survey list"}.get(r.name_src, "") + "</div>"
            + f"<a href='{gm}' target='_blank'>Satellite view</a>"
            + (f" · {plink}" if plink else "")
            + (" · <a href='https://wgfd.wyo.gov/current-fishing-regulations' target='_blank'>Fishing regulations ↗</a>"
               if r.agency == "Wyoming Game & Fish" else "")
            + "".join(f" · <a href='{hesc(u)}' target='_blank'>Agency page ↗</a>"
                      for u in (str(getattr(r, "links", "") or "").split("; ")[:2]) if u.startswith("http"))
            + "".join(f" · <a href='{hesc(d['url'])}' target='_blank'>Depth source ↗</a>" for d in [lakedepth.report(r)] if d)
            + (f" · <a href='{hesc(shut['u'])}' target='_blank'>Why it is closed ↗</a>" if shut else "") + "</div>")
    tip = f"{nm} · {_size(r.ha)} · {short}" + (
        f" · {shut['t'].split(':')[0].lower()}" if shut else f" · {r.approach_min:.0f} min in" if pd.notna(r.approach_min) else "")
    return cls, html, tip, short


def add(m, X3D, done, approach, profile=None, places=None, order_of=None, starts=None, notes=None):
    """Add the lake layers to the folium map and X3D; write lakes.csv and lakes.gpx. Returns the lakes or None.
    profile: the outlet profile link (popup)."""
    lk = load(done, places)
    if lk is None or not len(lk):
        return None
    lk["oc"] = order_of(lk.geometry.values) if order_of is not None else None        # the closed areas and rules it lies in (accesssites.py)
    if starts is not None:          # what the way in's start says of itself: at a closed place, in closed land, at a seasonal gate, by an unnamed road (accesssites.starts)
        starts(lk)
    lk["wn"], lk["th_left"] = None, lk["th_closed"] if "th_closed" in lk else None
    if notes is not None:           # what its way in depends on today: a closed road on the drive, a road's season (06_map.py way_notes, waysin.py)
        notes(lk)
    out = [popup(r, approach, profile) for r in lk.itertuples()]
    _n_out = int(lk.outlet_name.notna().sum()) if "outlet_name" in lk else 0
    print(f"lake popups' profile links: {sum('profiles.html' in o[1] for o in out)} of {_n_out} lakes with a named "
          f"outlet or one flowing to named water")
    lk["cls"], lk["html"], lk["tip"], lk["fish"] = ([o[k] for o in out] for k in range(4))
    lk["c"], lk["e"] = lk.cls.map(FILL), lk.cls.map(EDGE)
    lk["dry"] = lk.water_note.fillna("").str.startswith("no level water")
    lk["sp"] = [species_code(r) for r in lk.itertuples()]
    lk["ssp"] = [kinds_code(r) for r in lk.itertuples()]
    lk["aka"] = [r.agency_name if isinstance(r.agency_name, str) and r.agency_name != r.name else None for r in lk.itertuples()]
    g2 = lk[["lid", "c", "e", "dry", "tip", "html", "sp", "ssp", "oc", "wn", "aka", "geometry"]].copy()
    g2["geometry"] = shapely.set_precision(g2.geometry.simplify(2.0).to_crs(4326).values, 1e-6)   # area CRS: metres
    js = json.loads(g2.to_json(drop_id=True))
    for f_ in js["features"]:                                  # "sp" only where a lake has one
        for k_ in ("sp", "ssp", "oc", "wn", "aka"):
            if f_["properties"].get(k_) is None:
                f_["properties"].pop(k_, None)
    # per species letter: the lakes with any of it and those a dated record names it in (the filter's line and note)
    X3D["lake_species"] = {c_: [int(lk.sp.fillna("").str.contains(c_, case=False).sum()),
                                int(lk.sp.fillna("").str.contains(c_, case=True).sum())]
                           for c_ in troutspecies.CODE.values() if lk.sp.fillna("").str.contains(c_, case=False).any()}
    # ... and per kind (its id): the lakes naming it, and those a dated record names it in
    X3D["lake_species"].update({k_: [int(lk.ssp.fillna("").str.contains("," + k_ + ",", case=False, regex=False).sum()),
                                     int(lk.ssp.fillna("").str.contains("," + k_.upper() + ",", regex=False).sum())]
                                for k_ in troutspecies.KINDS
                                if lk.ssp.fillna("").str.contains("," + k_ + ",", case=False, regex=False).any()})
    full = lk.agency.eq("Wyoming Game & Fish").any()           # a full inventory (game fish or "None") only there
    legend = ("<span style='color:#1c7ed6'>■</span> game fish <span style='color:#adb5bd'>■</span> none listed "
              "<span style='color:#a5d8ff'>■</span> no record") if full else \
             ("<span style='color:#1c7ed6'>■</span> trout stocked or recorded " + (
              "<span style='color:#adb5bd'>■</span> none caught in the newest survey " if lk.cls.eq("none").any() else "")
              + "<span style='color:#a5d8ff'>■</span> no trout record")
    name = "<span style='color:#1c7ed6'>■</span> Lakes: " + legend
    X3D["lake_legend"] = "Lakes: " + legend
    lakes_layer = folium.GeoJson(js, name=name, show=True,      # on when the map opens (user, 2026-11-20)
                   style_function=lambda f: {"color": f["properties"]["e"], "weight": 1.2, "fillColor": f["properties"]["c"],
                                             "fillOpacity": 0.55, "dashArray": "4 3" if f["properties"]["dry"] else None},
                   highlight_function=lambda f: {"weight": 2.5, "fillOpacity": 0.7},
                   tooltip=folium.GeoJsonTooltip(["tip"], labels=False),
                   popup=folium.GeoJsonPopup(["html"], labels=False, max_width=360)).add_to(m)
    X3D["lakes"] = js
    # measured depth contours (lake_bathymetry.py), if any
    dp = f"{SHARED_DERIVED}/lake_depth.gpkg"
    if os.path.exists(dp):
        dc = gpd.read_file(dp)
        if len(dc):
            dc = dc.to_crs(4326)
            ft_ = dc.depth_ft if "depth_ft" in dc else dc.depth_m / 0.3048
            dc["tip"] = [f"{f:g} ft deep · {s}" for f, s in zip(ft_.round(0), dc.src)]
            dc["major"] = dc.major.astype(bool) if "major" in dc else (dc.depth_m % 10 == 0)
            dj = json.loads(dc[["lid", "depth_m", "major", "tip", "geometry"]].assign(
                geometry=shapely.set_precision(dc.geometry.values, 1e-6)).to_json(drop_id=True))
            dl = folium.GeoJson(dj, name="<span style='color:#1864ab'>〰</span> Lake depth contours (measured surveys)", show=False,
                                style_function=lambda f: {"color": "#1864ab", "weight": 1.6 if f["properties"]["major"] else 0.8,
                                                          "opacity": 0.85},
                                tooltip=folium.GeoJsonTooltip(["tip"], labels=False)).add_to(m)
            m.add_child(ContourClick(dl.get_name(), lakes_layer.get_name()))
            X3D["lake_depth"] = dj
    # table and GPX
    tab = lk.assign(acres=(lk.ha * 2.47105).round(1), depth=[lakedepth.say(r) for r in lk.itertuples()],
                    shut=[c["t"] if isinstance(c, dict) else None for c in lk.closed], on_site=[lakeaccess.on_site(r) for r in lk.itertuples()])
    keep = ["lid", "name", "agency_name", "lake_type", "ftype", "ha", "acres", "elev_m", "elev_src", "depth", "depth_max_m",
            "depth_mean_m", "depth_src", "depth_note", "survey", "game_fish", "common_fish", "fish", "n_records", "conflict", "outlet_name",
            "inlet_names", "connection", "drainage", "fork", "approach_min", "bike_min", "walk_min", "route_km",
            "bike_check", "th_road", "th_lat", "th_lon", "drive_min", "drive_km", "th_closed", "land", "land_access", "access", "on_site", "shut", "rules",
            "designation", "links", "agency_recs", "wilderness", "private_shore",
            "water_note", "src_outline", "nhd_ha", "lidar_dates", "lat", "lon"]
    tab[[c for c in keep if c in tab]].sort_values(["ha"], ascending=False).to_csv(f"{MAP_OUT}/lakes.csv", index=False)
    with open(f"{MAP_OUT}/lakes.gpx", "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<gpx version="1.1" creator="stream-analysis" xmlns="http://www.topografix.com/GPX/1/1">\n')
        for r in lk.itertuples():
            nm = r.name if isinstance(r.name, str) else f"Lake {r.lid}"
            desc = hesc(r.tip + (f"; {approach(r)}" if pd.notna(r.approach_min) and not isinstance(r.closed, dict) else ""), quote=False)
            f.write(f'<wpt lat="{r.lat:.6f}" lon="{r.lon:.6f}"><name>{hesc(nm, quote=False)}</name><desc>{desc}</desc></wpt>\n')
        f.write("</gpx>\n")
    print(f"lakes: {len(lk)} drawn ({lk.cls.value_counts().to_dict()}), with an approach time {lk.approach_min.notna().sum()}"
          + f", trout species (lakes with any / recorded) {X3D['lake_species']}"
          + (f", depth contours {len(X3D['lake_depth']['features'])}" if "lake_depth" in X3D else ""))
    return lk
