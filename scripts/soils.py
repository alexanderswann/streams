"""The soil under each reach, from NRCS's SSURGO soil survey read through Soil Data Access (SDA), for every map in
the 48 states with no list to keep: SSURGO covers each county the NRCS has surveyed (nearly all of them; where a county
has no survey yet, gNATSGO's STATSGO2 fill is not served by SDA and the reach has no soil). 11g_soils.py writes
  output/<area>/<range>/soils_streams.csv  per reach: soil_mukey (the map unit under most of its line), soil_drain
                                           (the unit's drainage class, dominant condition), soil_hsg (hydrologic soil
                                           group A-D, dominant condition), soil_ksat (um/s: the dominant component's
                                           slowest horizon in its top 100 cm), soil_wt_cm (the unit's shallowest annual
                                           water table, cm), soil_rock_cm (its shallowest bedrock, cm; none within the
                                           survey's depth: empty), soil_outcrop (% of the unit that is bare rock),
                                           soil_kf (the dominant component's surface K factor: how easily it washes
                                           away) and soil_text (the popup's "Soil" line)
06_map.py reads it with attach() for the cards' "Soil" line (card(): plainer words); the columns stay with the reaches for any later
use (a creek on well-drained, fast-draining soil holds its summer flow from groundwater; one on poorly drained clay runs
off and drops). The state soil surveys in the inventory (each state's SSURGO download, Web Soil Survey, the state
soil maps) are this one survey: SDA serves the national copy, refreshed each October.

Fetches: the map units' outlines in 0.05-degree tiles over the reaches only (SDA answers a tile in 1-3 s; a tile is
kept in _national/ssurgo/tiles/ and fetched again after REFRESH_DAYS), then the units' attributes (muaggatt, component,
chorizon) in batches, kept in _national/ssurgo/mukeys.csv. A tile or batch that can't be fetched keeps its last copy
(netfetch.keep_old); with none, the step fails and the map goes without the line (run_late.sh's NOTE).
"""
import datetime as dt, json, os, re, time
import numpy as np, pandas as pd, geopandas as gpd, shapely
from config import NATIONAL
import netfetch

SDA = "https://sdmdataaccess.sc.egov.usda.gov/tabular/post.rest"
DIR = f"{NATIONAL}/ssurgo"
TILE = 0.05                 # degrees: about 4 x 5.5 km, 200-1,000 kB of outlines
REDUCE = 0.00002            # degrees (about 2 m): SDA's own simplification of the outlines it sends
REFRESH_DAYS = 365          # SSURGO is refreshed once a year (October)
BATCH = 400                 # map units per attribute query
TOP_CM = 100                # the dominant component's horizons read for its Ksat: those starting above this depth
WT_SHOW_CM = 200            # the popup names the water table when the unit's shallowest is at most this deep
FILE = "soils_streams.csv"
NUMBERS = {"soil_ksat": "ksat", "soil_wt_cm": "wt_cm", "soil_rock_cm": "rock_cm", "soil_outcrop": "outcrop", "soil_kf": "kf"}
COLS = ["soil_mukey", "soil_drain", "soil_hsg", *NUMBERS, "soil_text"]


def _query(sql):
    r = netfetch.fetch("POST", SDA, json={"format": "JSON+COLUMNNAME", "query": sql}, timeout=(20, 120),
                       ok=lambda r: r.ok and ("Table" in r.json() or r.json() == {}))     # {}: no rows
    t = r.json().get("Table", [])
    return pd.DataFrame(t[1:], columns=t[0]) if t else pd.DataFrame()


def _tile_path(i, j):
    return f"{DIR}/tiles/{i * TILE:+08.3f}_{j * TILE:+07.3f}.json.gz"


def _fresh(p):
    return os.path.exists(p) and time.time() - os.path.getmtime(p) < REFRESH_DAYS * 86400


def _fetch_tile(i, j, path):
    x0, y0 = i * TILE, j * TILE
    poly = f"POLYGON(({x0} {y0},{x0 + TILE} {y0},{x0 + TILE} {y0 + TILE},{x0} {y0 + TILE},{x0} {y0}))"
    t = _query("SELECT mukey, mupolygongeo.Reduce(%g).STAsText() AS wkt FROM mupolygon WHERE "
               "mupolygongeo.STIntersects(geometry::STGeomFromText('%s',4326))=1" % (REDUCE, poly))
    import gzip
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path + ".tmp", "wt", compresslevel=3) as f:
        json.dump({"fetched": dt.datetime.now().isoformat(timespec="seconds"),
                   "rows": t[["mukey", "wkt"]].values.tolist() if len(t) else []}, f)
    os.replace(path + ".tmp", path)


def outlines(lines_ll):
    """The SSURGO map units (mukey, geometry in EPSG:4326) of every 0.05-degree tile a line of lines_ll (EPSG:4326)
    passes through, clipped to their tiles (so a unit across two tiles comes as two pieces)."""
    import gzip
    b = lines_ll.bounds
    cells = set()
    for g in lines_ll.geometry.values:
        if g is None or g.is_empty:
            continue
        x0, y0, x1, y1 = g.bounds
        for i in range(int(np.floor(x0 / TILE)), int(np.floor(x1 / TILE)) + 1):
            for j in range(int(np.floor(y0 / TILE)), int(np.floor(y1 / TILE)) + 1):
                cells.add((i, j))
    # a line's bounding box can span cells it never enters (a long diagonal reach): keep the cells a line meets
    boxes = {c: shapely.box(c[0] * TILE, c[1] * TILE, (c[0] + 1) * TILE, (c[1] + 1) * TILE) for c in cells}
    tree = shapely.STRtree(lines_ll.geometry.values)
    cells = [c for c, bx in boxes.items() if len(tree.query(bx, predicate="intersects"))]
    print(f"soils: {len(cells):,} tiles of {TILE} degrees under the reaches "
          f"({sum(not _fresh(_tile_path(*c)) for c in cells):,} to fetch)")
    frames = []
    for n, (i, j) in enumerate(sorted(cells)):
        p = _tile_path(i, j)
        if not _fresh(p):
            netfetch.keep_old(p, lambda: _fetch_tile(i, j, p), f"SSURGO soil map units, tile {os.path.basename(p)}")
        with gzip.open(p, "rt") as f:
            rows = json.load(f)["rows"]
        if rows:
            g = shapely.from_wkt([r[1] for r in rows])
            g = shapely.intersection(shapely.make_valid(g), boxes[(i, j)])
            frames.append(gpd.GeoDataFrame({"mukey": [str(r[0]) for r in rows]}, geometry=g, crs=4326))
        if (n + 1) % 100 == 0:
            print(f"  {n + 1:,} tiles read")
    if not frames:
        return gpd.GeoDataFrame({"mukey": []}, geometry=[], crs=4326)
    out = pd.concat(frames, ignore_index=True)
    out = out[~out.geometry.is_empty & out.geometry.geom_type.isin(["Polygon", "MultiPolygon", "GeometryCollection"])]
    return gpd.GeoDataFrame(out, geometry="geometry", crs=4326)


def _attr_batch(keys):
    ks = ",".join(str(int(k)) for k in keys)
    agg = _query("SELECT mukey, muname, drclassdcd, hydgrpdcd, wtdepannmin, brockdepmin FROM muaggatt WHERE mukey IN (%s)" % ks)
    bare = _query("SELECT mukey, SUM(comppct_r) AS pct FROM component WHERE compkind='Miscellaneous area' AND compname LIKE "
                  "'%%rock outcrop%%' AND mukey IN (%s) GROUP BY mukey" % ks)
    bare = dict(zip(bare.mukey.astype(str), pd.to_numeric(bare.pct, errors="coerce"))) if len(bare) else {}
    hz = _query("SELECT c.mukey, c.cokey, c.compname, c.comppct_r, h.hzdept_r, h.ksat_r, h.kwfact, tg.texdesc FROM component c "
                "JOIN chorizon h ON h.cokey=c.cokey LEFT JOIN chtexturegrp tg ON tg.chkey=h.chkey AND "
                "tg.rvindicator='Yes' WHERE c.mukey IN (%s) AND c.majcompflag='Yes'" % ks)
    rows = {str(k): {"mukey": str(k)} for k in keys}
    for r in agg.itertuples():
        rows[str(r.mukey)].update(muname=r.muname, drain=r.drclassdcd, hsg=r.hydgrpdcd,
                                  wt_cm=pd.to_numeric(r.wtdepannmin, errors="coerce"),
                                  rock_cm=pd.to_numeric(r.brockdepmin, errors="coerce"), outcrop=bare.get(str(r.mukey), 0))
    if len(hz):
        hz = hz.assign(comppct_r=pd.to_numeric(hz.comppct_r, errors="coerce").fillna(0),
                       hzdept_r=pd.to_numeric(hz.hzdept_r, errors="coerce"),
                       ksat_r=pd.to_numeric(hz.ksat_r, errors="coerce"), kwfact=pd.to_numeric(hz.kwfact, errors="coerce"))
        for mk, h in hz.groupby("mukey"):
            dom = h[h.cokey == h.sort_values(["comppct_r", "cokey"], ascending=[False, True]).cokey.iloc[0]]
            dom = dom.sort_values("hzdept_r")
            top = dom[dom.hzdept_r < TOP_CM]
            rows[str(mk)].update(comp=dom.compname.iloc[0],
                                 texture=next((t for t in dom.texdesc if isinstance(t, str) and t and not _organic(t)), None),
                                 ksat=top.ksat_r.min() if top.ksat_r.notna().any() else np.nan,
                                 kf=next(iter(dom.kwfact.dropna()), np.nan))
    return pd.DataFrame(list(rows.values()))


def _organic(t):
    """An O horizon's texture ('Slightly decomposed plant material', peat, muck): the line names the mineral soil."""
    return any(w in t.lower() for w in ("plant material", "peat", "muck"))


def attributes(mukeys):
    """Per map unit: muname, drain, hsg, wt_cm, comp (its dominant component), texture (that component's surface
    texture) and ksat (um/s), from the kept table, fetching the units it lacks or holds older than REFRESH_DAYS."""
    path = f"{DIR}/mukeys.csv"
    have = pd.read_csv(path, dtype={"mukey": str}) if os.path.exists(path) else pd.DataFrame({"mukey": []}, dtype=str)
    if "fetched" in have:
        old = pd.to_datetime(have.fetched, errors="coerce") < pd.Timestamp.now() - pd.Timedelta(days=REFRESH_DAYS)
        have = have[~old.fillna(True)]
    # (a unit read before 2026-12-29 has no bedrock, bare rock or K factor yet: asked again, its old row kept if that fails)
    need = sorted(set(map(str, mukeys)) - set(have.mukey[have.outcrop.notna()] if "outcrop" in have else ()))
    print(f"soils: {len(set(mukeys)):,} map units ({len(need):,} to fetch)")
    got = []
    for k in range(0, len(need), BATCH):
        try:
            got.append(_attr_batch(need[k:k + BATCH]).assign(fetched=dt.date.today().isoformat()))
        except Exception as e:              # noqa: BLE001 (any network or server failure: those units go without)
            netfetch.note(f"SSURGO attributes for {len(need[k:k + BATCH])} map units not fetched ({str(e)[:120]})")
    if got:
        have = pd.concat([have] + got, ignore_index=True).drop_duplicates("mukey", keep="last")
        os.makedirs(DIR, exist_ok=True)
        have.to_csv(path + ".tmp", index=False)
        os.replace(path + ".tmp", path)
    return have[have.mukey.isin(set(map(str, mukeys)))]


def _ft(cm):
    return f"{cm / 30.48:.1f}".rstrip("0").rstrip(".")


def text(r):
    """The popup's "Soil" line: 'Poorly drained silt loam (Cabot) · water table from 0.6 ft'."""
    drain = r.get("drain") if isinstance(r.get("drain"), str) else None
    tex = r.get("texture") if isinstance(r.get("texture"), str) else None
    comp = r.get("comp") if isinstance(r.get("comp"), str) else None
    if not (drain or tex):
        return None                 # water, pits, urban land and other units with no soil described
    s = " ".join(x for x in (drain, tex.lower() if tex and drain else tex) if x)
    s = s[:1].upper() + s[1:]
    if comp:
        s += f" ({comp})"
    wt = pd.to_numeric(r.get("wt_cm"), errors="coerce")
    if pd.notna(wt) and wt <= WT_SHOW_CM:
        s += " · water table at the surface" if wt <= 0 else f" · water table from {_ft(wt)} ft"
    rock, bare = (pd.to_numeric(r.get(k), errors="coerce") for k in ("rock_cm", "outcrop"))
    if pd.notna(rock) and rock <= WT_SHOW_CM:
        s += " · bedrock at the surface" if rock <= 0 else f" · bedrock from {_ft(rock)} ft"
    if pd.notna(bare) and bare > 0:
        s += f" · {bare:.0f} % bare rock"
    return s


DRAINS = {"Excessively drained": "drains very fast", "Somewhat excessively drained": "drains fast", "Well drained": "drains well",
          "Moderately well drained": "drains fairly well", "Somewhat poorly drained": "drains slowly", "Poorly drained": "drains poorly",
          "Very poorly drained": "drains very poorly", "Subaqueous": "under water"}


def card(line, drain, wt_cm, rock_cm, bare):
    """The card's "Soil" line in plain words, from a reach's soil_text, soil_drain, soil_wt_cm, soil_rock_cm and soil_outcrop: "Silt loam, drains
    poorly · groundwater 0.6 ft down at its highest". The survey's name for the soil ("Cabot") stays in the table alone."""
    if not isinstance(line, str):
        return None
    drain = drain if isinstance(drain, str) else ""
    tex = line.split(" · ")[0]
    tex = re.sub(r"\s*\([^()]*(?:\([^()]*\)[^()]*)*\)$", "", tex[len(drain):] if tex.startswith(drain) else tex).strip().lower()
    for w, plain in ((r"\bpara(?=\w)", ""), (r"\b(?:channery|flaggy)\b", "stony"), (r"\bmedial\b", "ashy"), (r"^stratified\b", "layers of"),
                     (r"\b(?:un)?weathered ", ""), (r"\bfragmental material\b", "loose stones"), (r"\bg\b", "gravel")):         # the survey's own words for a stone's shape, volcanic ash ...
        tex = re.sub(w, plain, tex)
    s = ", ".join(x for x in (tex if tex not in ("variable", "material") else "", DRAINS.get(drain, "")) if x)
    if not s:
        return None
    wt, rock, bare = (pd.to_numeric(x, errors="coerce") for x in (wt_cm, rock_cm, bare))
    if pd.notna(wt) and wt <= WT_SHOW_CM:
        s += " · groundwater up to the surface at times" if wt <= 0 else f" · groundwater {_ft(wt)} ft down at its highest"
    if pd.notna(rock) and rock <= WT_SHOW_CM and tex != "bedrock":
        s += " · bedrock at the surface in places" if rock <= 0 else f" · bedrock {_ft(rock)} ft down in places"
    if pd.notna(bare) and bare > 0:
        s += f" · {bare:.0f} % bare rock"
    return s[:1].upper() + s[1:]


def per_reach(lines, units, attrs):
    """lines: the reaches (sid, geometry) in a metre CRS; units: outlines() in the same CRS. Per sid: the unit under
    most of its line and that unit's values (COLS)."""
    pieces = gpd.overlay(lines[["sid", "geometry"]], units[["mukey", "geometry"]], how="intersection",
                         keep_geom_type=True)
    pieces["len"] = pieces.length
    top = pieces.groupby(["sid", "mukey"]).len.sum().reset_index().sort_values(["sid", "len"], ascending=[True, False])
    top = top.drop_duplicates("sid")
    a = attrs.set_index("mukey")
    out = pd.DataFrame({"sid": lines.sid.values})
    m = dict(zip(top.sid, top.mukey))
    out["soil_mukey"] = out.sid.map(m)
    rec = [a.loc[k].to_dict() if isinstance(k, str) and k in a.index else {} for k in out.soil_mukey]
    out["soil_drain"] = [r.get("drain") if isinstance(r.get("drain"), str) else None for r in rec]
    out["soil_hsg"] = [r.get("hsg") if isinstance(r.get("hsg"), str) else None for r in rec]
    for c, k in NUMBERS.items():
        out[c] = [pd.to_numeric(r.get(k), errors="coerce") for r in rec]
    out["soil_text"] = [text(r) if r else None for r in rec]
    return out


def attach(s, dirs):
    """s (06_map.py's reaches) with each range's soils_streams.csv (11g_soils.py). A range whose file is missing or lists
    other reaches (05_score.py ran again after it) gets none, with a note: the step is one the maps go without."""
    frames = []
    for d in dirs:
        p = f"{d}/{FILE}"
        if not os.path.exists(p):
            continue
        t = pd.read_csv(p, dtype={"soil_mukey": str})
        mine = s.sid[s.sid.str.startswith(os.path.basename(d) + ":")]
        if set(t.sid) != set(mine):
            print(f"NOTE: {p} lists other reaches than the map's ({len(t)} against {len(mine)}): no soils for "
                  f"{os.path.basename(d)} (run 11g_soils.py again)")
            continue
        frames.append(t)
    s = s.drop(columns=[c for c in COLS if c in s])
    if not frames:
        for c in COLS:
            s[c] = np.nan if c in NUMBERS else None
        return s
    # (a file of before 2026-12-29 has no rock and no K factor)
    return s.merge(pd.concat(frames, ignore_index=True).reindex(columns=["sid"] + COLS), on="sid", how="left")
