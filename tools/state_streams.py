"""The names on the states' own stream lines, made small for git: data/state_streams_<set>.json.gz (scripts/statestreams.py reads it).

  python tools/state_streams.py <set> <map> [<map> ...] [--lines <folder>] [--project <folder>]
  python tools/state_streams.py <set> <map> [<map> ...] --check     how often the lists are right, and what they add

For the maps that cross the set's states. The lines were read once, box by box, and lie on the external drive (LISTS: the file, its layer,
the field with the name, a field that numbers the lines where the files overlap; the most trusted list first, in the order of
statestreams.SETS). The project holds the maps' reaches (output/<map>/<box>/streams_scored.gpkg, drawn or not) and NHD's named lines
(data/raw/<map>/<box>/nhd_flowlines.gpkg). Kept: the lines within NEAR_M of one of these whose label names a creek or a valley
(statestreams.clean). Lines of one name are joined, simplified to 13 ft and rounded to 0.00001 degree (3.6 ft).

--check hides the names of a fifth of the map's creeks at a time and reads them back from the lists, by the rules the build reads the
unnamed creeks by. Right: the same name, another spelling, or another name the federal register holds for the same creek."""
import argparse, glob, gzip, json, os, re, sys, zlib
from collections import Counter
import geopandas as gpd, numpy as np, pandas as pd, pyogrio, shapely

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
LISTS = {
    "nc": [("NC-6485bead_atlas/tile_*.gpkg", "", "AUNAME", "OBJECTID")],       # North Carolina ATLAS Hydrography 2.1, read 2026-12-18 and 19
    "pa": [("PA-5975b71c.gpkg", "L37_", "WtrName", None),                      # Fisheries_All_Sections_202608 (PASDA)
           ("PA-f7a57e15.gpkg", "Historic_Streams", "NAME", None)],            # DEP's stream network
    "va": [("WV-80a93da7.gpkg", "Predicted_", "StreamName", None),             # EPA's Freshwater Explorer, on NHDPlus V2's lines
           ("VA-dd0bef08.gpkg", "Wild_Trout_Streams", "NAME", None),           # Virginia DWR's trout app
           ("VA-b7421273.gpkg", "L2_", "Name", None)],                         # Albemarle County's own stream lines
    "or": [("OR-5575a95f.gpkg", "Streams_Detailed", "wc_gnis_nm", None),       # served by Oregon Water Resources
           ("WA-99cb0722.gpkg", "Named_Stream_LLIDs", "LLID_STREAMNAME", None),  # Washington DFW
           ("OR-9efa4b7f.gpkg", "L0_", "StreamName", None)],                   # Hydrography_Statewide_Flow_Line
    "wy": [("WY-ce8a2e29.gpkg", "TCDWater", "Name", None),                     # its surface water inventory of 2019
           ("ID-bc085a88.gpkg", "Hydrort_", "name", None),
           ("ID-eb8adac9.gpkg", "L14_", "STREAM", None)],                      # 2020 305(b) streams
    "ct": [("CT-768718bc.gpkg", "Hydrography_Line", "STREAM", None)],
    "ca": [("CA-62d14462.gpkg", "Hydro_ln", "NAME", None)],
    "cari": [("CA-d9c1421f.gpkg", "L3_", "name", None)],                       # (under the GNU GPL: the file made of it is too)
    "sc": [("SC-9e4a83e7.gpkg", "schydro_3dhp", "HYDNAME", None)],
}
NEAR_M, SIMPLE_M, METRES = 60.0, 4.0, 5070


def read(files, layer, label, number, ground):
    """The lines of a list on the ground (lon/lat), once each, with their labels."""
    seen = set()
    for p in sorted(glob.glob(files)):
        name = next(n for n, _ in pyogrio.list_layers(p) if n.startswith(layer))
        info = pyogrio.read_info(p, layer=name)
        at = tuple(gpd.GeoSeries([ground.envelope.segmentize(0.1)], crs=4326).to_crs(info["crs"]).total_bounds)
        if info["total_bounds"] is not None and not shapely.box(*info["total_bounds"]).intersects(shapely.box(*at)):
            continue
        d = pyogrio.read_dataframe(p, layer=name, columns=[label] + ([number] if number else []), bbox=at)
        d = d[d.geometry.notna() & d.geom_type.str.contains("Line")]
        if number:
            d = d[~d[number].isin(seen)]            # (a line over a tile's edge is in both)
            seen.update(d[number])
        yield os.path.basename(p), d[[label, "geometry"]].rename(columns={label: "label"})


def check(key, m, project):
    import gnisnames, statestreams as T
    from waternames import same_water, water_words
    parts = []
    for box in sorted(os.listdir(f"{project}/output/{m}")):
        p = f"{project}/output/{m}/{box}/streams_scored.gpkg"
        if os.path.exists(p):
            g = gpd.read_file(p, columns=["sid", "name", "in_lake", "len_drawn_m", "area_km2"])
            full = pd.read_csv(f"{project}/output/{m}/{box}/area_streams.csv").drop_duplicates("sid").set_index("sid").area_full_km2
            parts.append(g.assign(full=g.sid.map(full).fillna(g.area_km2)))
    with open(f"{project}/data/derived/{m}/_shared/area.json") as f:
        area = json.load(f)
    s = pd.concat(parts, ignore_index=True).to_crs(area["crs"])
    mi, drawn = s.length.to_numpy() / 1609.344, (s.len_drawn_m.fillna(0).gt(0) & ~s.in_lake.fillna(False).astype(bool)).to_numpy()
    names = np.array([re.sub(r" \(side channel\)$", "", n) if isinstance(n, str) else None for n in s.name], object)
    down, full = T.below(s.geometry.values), s.full.to_numpy(float)
    reg = gnisnames.register(area["gnis_states"])
    reg = reg[reg.cls.eq("Stream")]
    word, also = lambda x: " ".join(water_words(x)), {}
    today = dict(zip(reg.id, reg.name))
    for i, others in gnisnames.other_names(reg.id).items():
        for v in others:
            also.setdefault(word(today[i]), set()).add(word(v))
            also.setdefault(word(v), set()).add(word(today[i]))
    right = lambda a, b: a == b or same_water(a, b) or word(b) in also.get(word(a), ())
    fold = np.array([zlib.crc32(n.encode()) % 5 if n else -1 for n in names])
    of, lists = T.SETS[key]
    unnamed = drawn & (fold < 0)
    print(f"{m}: {unnamed.sum():,} drawn reaches without a name, {mi[unnamed].sum():,.0f} mi")
    for show in ([lists] if len(lists) == 1 else [*[[q] for q in lists], lists]):
        T.SETS = {key: (of, [(w, near if (w, near) in show else 1e-6) for w, near in lists])}
        said, valley = T.read(s.geometry.values, area["crs"], of)
        ok, got, wrong = [], [], Counter()
        for k in range(5):
            back = T.settle(said, np.where(fold == k, None, names), down, full, s.length)
            for i in np.flatnonzero(drawn & (fold == k) & pd.notna(said)):
                got.append(i if back[i] else -1)
                ok.append(back[i] is not None and right(names[i], back[i]))
                if back[i] and not ok[-1]:
                    wrong[f"{names[i]} <- {back[i]}"] += mi[i]
        ok, got = np.array(ok, bool), np.array(got, int)
        new = np.array([isinstance(n, str) for n in T.settle(said, names, down, full, s.length)]) & drawn
        lies = unnamed & ~new & pd.notna(valley)
        both = drawn & (fold >= 0) & pd.notna(valley) & np.array([bool(n) and n.split()[-1].lower() in T.VALLEY for n in names])
        same = np.array([right(a, b) for a, b in zip(names[both], valley[both])], bool)
        print(f"  {' + '.join(w for w, _ in show)}: hidden names read back on {(got >= 0).sum():,} reaches, right on {ok.sum() / max((got >= 0).sum(), 1):.1%} "
              f"({mi[got[ok]].sum() / max(mi[got[got >= 0]].sum(), 1e-9):.1%} of their length); new names on {new.sum():,} reaches, {mi[new].sum():,.0f} mi "
              f"(before settling {(unnamed & pd.notna(said)).sum():,}, {mi[unnamed & pd.notna(said)].sum():,.0f} mi); in a hollow or canyon {lies.sum():,}, {mi[lies].sum():,.0f} mi "
              f"(of creeks our map calls by a hollow's or canyon's name, the list names the same one on {same.sum():,} of {len(same):,} reaches)")
        print("     wrong: " + "; ".join(f"{k} {v:.0f} mi" for k, v in wrong.most_common(12)))
    T.SETS = {key: (of, lists)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("key"); ap.add_argument("maps", nargs="+")
    ap.add_argument("--lines", default="/Volumes/Extreme/Claude/Fishing/inventory-stored")
    ap.add_argument("--project", default=os.path.join(HERE, ".."))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    os.environ.setdefault("AREA", a.maps[0])
    import statestreams
    if a.check:
        for m in a.maps:
            check(a.key, m, a.project)
        sys.exit()
    near, boxes = [], []
    for m in a.maps:
        with open(f"{a.project}/data/derived/{m}/_shared/area.json") as f:
            area = json.load(f)
        for box, v in area["ranges"].items():
            boxes.append(gpd.GeoSeries([shapely.box(*v["bbox"]).segmentize(1000)], crs=area["crs"]).to_crs(4326).total_bounds.round(5).tolist())
            r = gpd.read_file(f"{a.project}/output/{m}/{box}/streams_scored.gpkg", columns=["sid"]).to_crs(METRES).geometry
            h = gpd.read_file(f"{a.project}/data/raw/{m}/{box}/nhd_flowlines.gpkg", columns=["gnis_name"])
            near += [r.values, h[h.gnis_name.notna()].to_crs(METRES).geometry.values]
    tree, ground = shapely.STRtree(np.concatenate(near)), shapely.union_all([shapely.box(*b) for b in boxes])
    kept, n = [], 0
    for w, (files, layer, label, number) in enumerate(LISTS[a.key]):
        for name, d in read(f"{a.lines}/{files}", layer, label, number, ground):
            n += len(d)
            said = {x: statestreams.clean(x) for x in d.label.dropna().unique()}
            d["said"] = d.label.map(said)
            d = d[d.said.notna()].to_crs(METRES).explode(index_parts=False)
            i, _ = tree.query(shapely.line_interpolate_point(d.geometry.values, 0.5, normalized=True), predicate="dwithin", distance=NEAR_M) if len(d) else ([], 0)
            i = np.unique(np.asarray(i, int))
            kept.append(d.iloc[i][["said", "geometry"]].assign(list=w))
            print(f"{name}: {len(d):,} lines with a name, {len(i):,} near a creek", flush=True)
    d, out = pd.concat(kept, ignore_index=True), []
    for (w, (kind, name)), g in d.groupby(["list", "said"]):
        m = shapely.line_merge(shapely.multilinestrings(shapely.get_parts(shapely.force_2d(shapely.set_precision(g.geometry.values, 0.5)))))
        m = gpd.GeoSeries(shapely.get_parts(shapely.simplify(m, SIMPLE_M)), crs=METRES).to_crs(4326)
        parts = [np.round(shapely.get_coordinates(x) * 1e5).astype(int) for x in m if not x.is_empty]
        out.append([name, kind, w, sorted(np.concatenate([q[:1], np.diff(q, axis=0)]).ravel().tolist() for q in parts)])
    text = json.dumps({"boxes": boxes, "lines": out}, separators=(",", ":"), ensure_ascii=False)
    to = statestreams.path(a.key)
    with open(to, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0, compresslevel=9) as z:
        z.write(text.encode())
    print(f"{os.path.basename(to)}: {n:,} lines read, {len(d):,} kept as {sum(len(x[3]) for x in out):,} pieces under {len(out):,} names; {os.path.getsize(to) / 1e6:.1f} MB")
