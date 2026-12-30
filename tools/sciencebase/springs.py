"""data/usgs_springs.csv from four USGS data releases the user saved from ScienceBase (www.sciencebase.gov refuses Claude's agents):
the springs on our maps that the national map of streams (NHD) lacks, and the places where a creek sinks underground.
  5ed1489382ce2832f044ff03  the western Smokies' dye traces: springs and what reached them (doi:10.5066/P9VV9E9J)
  67586e64d34ebb495ab0181c  the upper Snake River's groundwater springs, 2021-2023
  599df112e4b04935557f538c  Shenandoah National Park's springs, their temperature 1995-2001
  5a5fdc2ae4b06e28e9bfc643  Tennessee's sinking streams: NHD's lines that lose all their water at their end (doi:10.5066/F74F1PZJ)
Tennessee's town dye traces (679a66f7d34ea8c18376ee32) have no place on our maps. Only what lies on a map is kept.
.venv/bin/python tools/sciencebase/springs.py"""
import csv, glob, json, os, sys, zipfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, f"{R}/scripts")
import geopandas as gpd, pandas as pd
from shapely.geometry import box
import userfiles, xlsxtable

SB = f"{userfiles.ROOT}/sciencebase"
OUT = f"{R}/data/usgs_springs.csv"
file = lambda item, pat: glob.glob(f"{SB}/{item}/{pat}")[0]
F = lambda c: f"{c * 1.8 + 32:.0f} °F"


def grsm():
    z = f"zip://{file('5ed1489382ce2832f044ff03', '*.zip')}!All_data_GRSM_Dyetraces/"
    g = gpd.read_file(z + "Monit_Sites.shp").to_crs(4326)
    way = gpd.read_file(z + "Dye_Paths.shp")
    way = way[way.First_dtct.notna()]
    for r in g[g.Type.eq("SP")].itertuples():
        came = sorted({w.Injc_Loc.replace(" swallet", "").replace(" main stream", "") for w in way.itertuples() if r.Name.lower() in str(w.Recovr_Sit).lower()})
        name = r.Name.replace("on LEW", "on the left bank of").replace("on REW", "on the right bank of")          # (the hydrographer's short forms)
        yield "spring", name, r.geometry, "dye put into " + ", ".join(came) + " came out here" if came else ""


def snake():
    t = pd.read_csv(file("67586e64d34ebb495ab0181c", "Groundwater Spring*.csv"))
    for r in t.itertuples():
        yield "spring", "", gpd.points_from_xy([r.long], [r.lat])[0], "groundwater spring seen by the field crews of 2021-2023"


def shenandoah():
    p = file("599df112e4b04935557f538c", "*.xlsx")
    s, m = xlsxtable.table(p, 0, []), xlsxtable.table(p, 1, [])
    deg = lambda v: int(v // 10000) + int(v // 100 % 100) / 60 + v % 100 / 3600
    num = lambda c: pd.to_numeric(m[c], errors="coerce")
    by = pd.DataFrame(dict(i=m["Spring ID"], t=num("T (°C)"), q=num("Discharge (L/min)"))).groupby("i").agg(t=("t", "median"), q=("q", "median"), n=("t", "count"))
    lat, lon = next(c for c in s if c.startswith("Latitude")), next(c for c in s if c.startswith("Longitude"))
    for i, n, y, x in zip(s["Spring ID"], s["Site name"], pd.to_numeric(s[lat], errors="coerce"), pd.to_numeric(s[lon], errors="coerce")):
        if pd.notna(y) and pd.notna(x):
            b = by.loc[i] if i in by.index else None
            say = [] if b is None or not b.n else [f"water {F(b.t)}" + (f", {b.q / 3.785:.0f} gallons a minute" if pd.notna(b.q) and b.q >= 2 else "") + f" (median of {int(b.n)} visits, 1995-2001)"]
            yield "spring", str(n).strip(), gpd.points_from_xy([-deg(x)], [deg(y)])[0], "; ".join(say)


def sinks():
    g = gpd.read_file(f"zip://{file('5a5fdc2ae4b06e28e9bfc643', 'sinking_streams.zip')}").explode(ignore_index=True)
    first = {(round(q.coords[0][0]), round(q.coords[0][1])) for q in g.geometry}
    end = [q for q in g.geometry if (round(q.coords[-1][0]), round(q.coords[-1][1])) not in first]        # (NHD draws a line downstream)
    from shapely.geometry import Point
    for p in gpd.GeoSeries([Point(q.coords[-1][:2]) for q in end], crs=g.crs).to_crs(4326).drop_duplicates():
        yield "sink", "", p, "the creek loses all its water into the ground here"


SOURCES = [("USGS, western Great Smoky Mountains dye traces 2017-2018", "https://doi.org/10.5066/P9VV9E9J", grsm),
           ("USGS, University of Wyoming and Wyoming Game & Fish, upper Snake River", "https://www.sciencebase.gov/catalog/item/67586e64d34ebb495ab0181c", snake),
           ("USGS, springs of Shenandoah National Park", "https://www.sciencebase.gov/catalog/item/599df112e4b04935557f538c", shenandoah),
           ("USGS, sinking streams of Tennessee and its neighbours", "https://doi.org/10.5066/F74F1PZJ", sinks)]


def boxes():
    out = []
    for p in sorted(glob.glob(f"{R}/data/derived/*/_shared/area.json")):
        a = json.load(open(p))
        out += list(gpd.GeoSeries([box(*v["bbox"]) for v in a["ranges"].values()], crs=a["crs"]).to_crs(4326))
    return gpd.GeoSeries(out).union_all()


if __name__ == "__main__":
    on, rows = boxes(), []
    for src, url, fn in SOURCES:
        k = [(kind, name, round(p.y, 5), round(p.x, 5), note, src, url) for kind, name, p, note in fn() if p.within(on)]
        print(f"{src}: {len(k)} on our maps")
        rows += k
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("kind name lat lon note source url".split())
        w.writerows(rows)
