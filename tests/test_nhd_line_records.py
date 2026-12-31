"""A fish sample that gives its NHDPlus line's number and no coordinates counts for the reaches on that line and no further,
where the stream's name agrees (nhdline.py, troutdata._usgs_bkt; 2026-12-29: 1,090 samples of Georgia DNR and the NCWRC
had been dropped for want of a latitude). A brook trout count of zero speaks for brook trout alone."""
import os, sys, tempfile
os.environ.setdefault("AREA", "w_nc")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString
import nhdline, surveyfiles, troutdata as T

for a, b, same in (("Bear Den", "Bear Den Creek", True), ("BoardCamp", "Board Camp Creek", True), ("Salt Rock Branch ", "Saltrock Branch", True),
                   ("Pigeon River (West Fork)", "West Fork Pigeon River", True), ("Chester", "Noontootla Creek", False),
                   ("Boone Fork", "Cold Prong", False), ("Laurel Creek", "South Fork Laurel Creek", False), ("Ammons", None, True), ("", "Cold Prong", True)):
    assert nhdline.names_agree(a, b) is same, (a, b)

x0, y0 = (round(c) for c in T._area_u.representative_point().coords[0])
L = lambda *p: LineString([(x0 + a, y0 + b) for a, b in p])
# Dry Creek in two lines, a side branch, and a big river beside them all
v2 = gpd.GeoDataFrame(dict(comid=[1, 2, 3, 4], gnis_name=["Dry Creek", "Dry Creek", None, "Big River"], ftype="StreamRiver", divergence=0,
                           streamcalc=1, streamorde=1, hydroseq=[4, 3, 5, 1], dnminorhyd=0, dnhydroseq=[3, 1, 3, 0], qe_ma=1.0, totdasqkm=[4.0, 9.0, 1.0, 900.0]),
                      geometry=[L((0, 2000), (0, 1000)), L((0, 1000), (0, 0)), L((900, 1050), (0, 1000)), L((-3000, 0), (3000, 0))], crs=T.CRS)
nhdline.lines = lambda: v2
at = nhdline.place([1, 2, 3, 9, np.nan, 4], ["Dry", "Wet Creek", "Side Branch", "Dry Creek", "Dry Creek", "Big River"])
assert [None if g is None else (g.x - x0, g.y - y0) for g in at] == [(0, 1500), None, (450, 1025), None, None, (0, 0)]

s = gpd.GeoDataFrame(dict(sid=list("abcdef"), name=["Dry Creek", "Dry Creek", "Dry Creek", None, "Big River", "Other Run"]), crs=T.CRS, geometry=[
    L((60, 2000), (40, 1500)), L((40, 1500), (30, 1010)), L((30, 990), (0, 40)), L((880, 1100), (40, 1010)), L((-900, 20), (900, 30)),
    L((100, 1900), (100, 1100))])
on = nhdline.reaches_on(s, [2.5, 3.8, 8.5, 0.9, 880, 3.0], [1, 2, 3, 4, 9], ["Dry", "Dry", "", "Big River", ""])
got = {k: [i for i, v in zip(s.sid, m) if v] for k, m in on.items()}
assert got == {(1, "Dry"): ["a", "b"], (2, "Dry"): ["c"], (3, ""): ["d"], (4, "Big River"): ["e"], (9, ""): []}, got
# a reach longer than the line (its middle on the next one): found from the line's middle; one of the wrong size never
one = s.iloc[[2]].assign(geometry=[L((20, 2000), (20, -2500))])
assert nhdline.reaches_on(one, [5.0], [1], ["Dry"])[(1, "Dry")].tolist() == [True]
assert nhdline.reaches_on(one, [400.0], [1], ["Dry"])[(1, "Dry")].tolist() == [False]

p = gpd.GeoSeries(gpd.points_from_xy([x0 + 5], [y0 + 1700]), crs=T.CRS).to_crs(4326).iloc[0]
row = dict(Source="GA Dept. Natural Resources", State="Georgia", StreamName="Dry", Latitude="NA", Longitude="NA", COMID=1, SampleDate="6/27/2017", pass1_YOY=10,
           pass2_YOY=0, pass3_YOY="NA", pass1_Adult=6, pass2_Adult=1, pass3_Adult="NA")
rows = [row, row | dict(SampleDate="6/27/2012", pass1_YOY=90), row | dict(COMID=2, StreamName="Wet Creek"), row | dict(COMID="NA"),
        row | dict(COMID=3, StreamName="Side Branch", pass1_YOY=0, pass1_Adult=0, pass2_Adult=0), row | dict(COMID=2, SampleDate="6/27/1985"),
        row | dict(Source="TWRA", Latitude=p.y, Longitude=p.x, SampleDate="7/1/2010")]
with tempfile.TemporaryDirectory() as d:
    pd.DataFrame(rows).to_csv(f"{d}/x.csv", index=False)
    surveyfiles.user_file = lambda *a: f"{d}/x.csv"
    T._dna.clear()
    (e,), wa = T._usgs_bkt()
assert sorted(zip(e.label, e.year, e.comid.fillna(0), e.wild_brook, e.trout)) == [
    ("GA Dept. Natural Resources brook trout sample 2017, on this creek: brook trout (17)", 2017, 1, True, True),
    ("TWRA brook trout sample 2010: brook trout (17)", 2010, 0, True, True)], e.label.tolist()
z = T._dna[0]
assert list(zip(z.species, z.year, z.water, z.how, z.comid)) == [("brook trout", 2017, "Side Branch", "survey", 3)]

# on the reaches (11_context.py): the line's own, not the creek within 5 km as a point's
import ast, difflib, finds, functools, re, troutspecies
src = ast.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "11_context.py")).read())
want = {"norm", "cut_lines", "alike", "record_hits", "stock_hits", "STOCKED_KIND", "trout_attrs", "whole_area", "stream_size", "GENERIC", "SEEN", "DOC_NONE", "DNA_NONE", "NOT_EXACT"}
body = [n for n in src.body if getattr(n, "name", None) in want or isinstance(n, ast.Assign) and (getattr(n.targets[0], "id", None) in want or ast.unparse(n.targets[0]) in ("PATCH_RIVER_KM2", "(ARM_NEAR_M, ARM_RATIO, ARM_ALONG)"))]
ns = dict(brookpatches=__import__("brookpatches"), BROOK_RIVER_KM2=__import__("scoring").BROOK_RIVER_KM2, shapely=__import__("shapely"), gpd=gpd, stocked=__import__("stocked"), same_water=T.waternames.same_water, CRS=T.CRS, pd=pd, np=np, re=re, os=os, difflib=difflib, functools=functools, troutspecies=troutspecies, nhdline=nhdline, statestreams=__import__("statestreams"), finds=finds, troutdata=T, side_stream=T.waternames.side_stream, long_name=T.waternames.long_name, short_name=T.waternames.short_name, kept_finds=lambda s: (), state_of=lambda s: {}, dna_ev=pd.DataFrame(), CA=False, MAP_OUT="/nowhere")
exec(compile(ast.Module(body, []), "11_context", "exec"), ns)
s = s.assign(area_km2=[2.5, 3.8, 8.5, 0.9, 880, 3.0])
for ev, want in ((e[e.comid.notna()], ["a", "b"]), (e[e.comid.isna()], ["a", "b", "c"])):
    ns["trout_ev"] = ev
    t = ns["trout_attrs"](s)
    assert t.sid[t.brook_found.notna()].tolist() == want, (t, want)
# a document's survey with no trout: on the card with its year, and not in what the score reads (trout_absent)
x = e[e.comid.isna()].iloc[:1]
ns["trout_ev"] = pd.concat([x.assign(kind="NPS" + T.DOC_NONE, year=2020, trout=False, wild_brook=False, label="NPS electrofishing 2020: no trout found"), x.assign(year=2010)], ignore_index=True)
t = ns["trout_attrs"](s).dropna(subset=["trout_none"])
assert len(t) and t.trout_none.eq(2020).all() and t.trout_absent.isna().all() and t.trout_found.eq(2010).all() and t.trout_ev.str.startswith("NPS electrofishing 2020: no trout found").all(), t
print("test_nhd_line_records: ok")
