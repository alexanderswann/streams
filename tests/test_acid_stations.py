"""chemistry.py: which pH readings may mark a creek acid (2026-12-29). A paper strip or colour kit alone never does; a probe's
does; no reading does where another station on that water reads more than 1 higher. The places are real, the lines made up:
Ramseys Draft and Kennedy Creek (Virginia, strips against the university's laboratory), Beech Creek and Shoup Run
(Pennsylvania's coal fields), Contrary Creek (Virginia's pyrite mines).
And the readings the cards show (shown, reading, direction, card).
Run: .venv/bin/python tests/test_acid_stations.py"""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
import chemistry as C, scoring, tempsites, netfetch
from config import CRS

STRIP, LAB, PROBE = ("9041A", "9041 A ~ pH using Paper"), ("UVA_ANC_PH_M809", "ANC and pH with the Metrohm 809 Titration System"), ("PROBE", "pH, field, electrometric")
X0, Y0 = 0, 0
ROWS, SITES, LINES = [], [], []


def creek(comid, name, y, x0, x1, km2, down=0):
    """A flowline of comid (its hydroseq too) along y, from x0 to x1 m, into the line down."""
    LINES.append(dict(comid=comid, gnis_name=name, ftype="StreamRiver", hydroseq=comid, dnhydroseq=down, totdasqkm=km2,
                      geometry=LineString([(X0 + x0, Y0 + y), (X0 + x1, Y0 + y)])))


def site(id, org, x, y, vals, method=(None, None), name="", words="", first=0, ago=5):
    p = gpd.GeoSeries(gpd.points_from_xy([X0 + x], [Y0 + y]), crs=CRS).to_crs(4326).iloc[0]
    SITES.append(dict(MonitoringLocationIdentifier=id, MonitoringLocationName=name or id, MonitoringLocationDescriptionText=words,
                      LatitudeMeasure=p.y, LongitudeMeasure=p.x))
    for k, v in enumerate(vals):
        ROWS.append({"MonitoringLocationIdentifier": id, "OrganizationIdentifier": org.split(" ")[0], "OrganizationFormalName": org,
                     "ActivityStartDate": f"{C.dt.date.today().year - ago}-{1 + (first + k) % 12:02d}-{1 + (first + k) // 12:02d}", "ResultMeasureValue": v,
                     "ResultMeasure/MeasureUnitCode": "std units", "ResultAnalyticalMethod/MethodIdentifier": method[0],
                     "ResultAnalyticalMethod/MethodName": method[1]})


def build():
    global X0, Y0
    from config import REGIONS
    b = next(iter(REGIONS.values()))["bbox"]
    X0, Y0 = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    VOL, WV = "CMC Monitoring Cooperative (Volunteer)", "WVDEP Department of Environmental Protection (State)"
    LABS, PA, USGS = "UVA University Environmental Sciences", "21PA PA DEPARTMENT OF ENVIRONMENTAL PROTECTION", "USGS-PA Water Science Center"
    creek(1, None, 0, 0, 5000, 55)                                  # Ramseys Draft: strips 4.5, the laboratory 6.6 at 340 ft
    site("RAM-kit", VOL, 1000, 0, [4.5, 4.5, 4.25, 5, 4.5], STRIP)
    site("RAM-lab", LABS, 900, 0, [6.63, 6.58, 6.71, 6.62], LAB)
    creek(2, "Kennedy Creek", 3000, 0, 5000, 9)                     # Kennedy Creek: strips 4.5 under two owners' names, the laboratory 5.1
    strips = [4.5, 4.5, 4.25, 4.75, 4.5, 4.5]
    site("KEN-kit", VOL, 1000, 3000, strips, STRIP)
    site("KEN-copy", WV, 1005, 3000, strips[:5] + [4.6])
    site("KEN-lab", LABS, 2000, 3000, [5.11, 5.02, 5.2], LAB)
    creek(3, "Beech Creek", 6000, 0, 5000, 397, 33)                 # Beech Creek: probe and strips agree; Monument Run comes in clean
    creek(33, "Beech Creek", 6000, 5000, 9000, 420)
    creek(34, "Monument Run", 6050, 1900, 2030, 8, 33)
    site("BEE-usgs", USGS, 2000, 6000, [4.95, 4.9, 5.0, 4.95], PROBE, name="Beech Creek at Monument, PA")
    site("BEE-kit", VOL, 2300, 6000, [4.75, 4.75, 4.75], STRIP)
    site("BEE-mon", PA, 2030, 6050, [6.6, 6.7, 6.61], ("150.1", "pH"), name="Monument Run at its mouth")
    creek(4, "Contrary Creek", 9000, 0, 2600, 18, 44)               # Contrary Creek: 3.9 at the mines, 7.0 down in the lake's arm
    creek(44, "Contrary Creek", 9000, 2600, 6000, 26)
    site("CON-up", PA, 1000, 9000, [3.87, 3.8, 3.9], ("150.1", "pH"))
    site("CON-lake", VOL, 3600, 9000, [7.01, 7.0, 7.1], ("150.1", "pH"))
    creek(5, "Sugarcamp Run", 12000, 0, 3000, 6)                    # strips alone, not on the state's list
    site("SUG-kit", VOL, 1000, 12000, [4, 4, 4], STRIP)
    creek(6, "Coal Run", 15000, 0, 3000, 6)                         # strips alone, on the state's list for its pH
    site("COA-kit", VOL, 1000, 15000, [4, 4, 4], STRIP)
    creek(7, "Shoup Run", 18000, 0, 3000, 15)                       # a side stream's station beside the named creek
    site("SRUNT2", PA, 1000, 18000, [4.0, 4.01, 3.9], ("00403", "Ph"), words="Shoup Run Unnamed Trib 2, 250 yards upstream bridge")
    creek(8, "Walker Camp Prong", 21000, 0, 5000, 11)               # one water, two answers: not near-certain
    site("WAL-a", PA, 1000, 21000, [4.97, 4.9, 5.0, 4.8], ("150.1", "pH"))
    site("WAL-b", PA, 2000, 21000, [6.6, 6.5, 6.7], ("150.1", "pH"))
    site("ONE-a", PA, 1000, 24000, [4.1, 4.2], ("150.1", "pH"))     # two readings are no median
    creek(9, "Two Reads", 24000, 0, 3000, 5)
    # (for the cards) an old record; a plant's outfall between two stations; a strip alone; a side stream's mouth
    creek(10, "Stack Rock Creek", 27000, 0, 3000, 5, 101)
    creek(101, "Stack Rock Creek", 27000, 3000, 6000, 6, 102)
    creek(102, "Big River", 27000, 6000, 9000, 60)
    site("STA", PA, 1000, 27000, [4.35, 4.3, 4.4], PROBE, ago=17)
    site("STA-older", PA, 1010, 27000, [5.9], PROBE, ago=25)
    creek(11, "Treated Creek", 30000, 0, 5000, 5)
    site("TRE-a", PA, 1000, 30000, [4.6, 4.6, 4.6, 4.7], PROBE)
    site("TRE-b", PA, 1500, 30000, [7.4, 7.5, 7.5], PROBE)
    creek(12, "Quiet Run", 33000, 0, 5000, 5)
    site("OFF", PA, 1000, 33500, [5.2, 5.2], PROBE)                      # (on a creek NHDPlus doesn't map)
    site("QUI", VOL, 1000, 33000, [6.5], STRIP)
    return gpd.GeoDataFrame(LINES, crs=CRS)


def run(listed):
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/flow")
        V2.to_file(f"{t}/flow/nhdplus_v2.gpkg")
        C.SHARED = t
        return C.shown() if listed == "shown" else C.acid_comids(C.stations(), listed)


V2 = build()
C._wqp = lambda kind, bounds: pd.DataFrame(ROWS if kind == "Result" else SITES)
tempsites.srbc_ph = lambda b: pd.DataFrame()


def test_kits():
    """The method's name, the quarter steps, a volunteer owner with no method; a volunteer's probe is a probe."""
    r = pd.DataFrame(ROWS).assign(v=lambda d: d.ResultMeasureValue.astype(float))
    kit = C.by_kit(r).groupby(r.MonitoringLocationIdentifier).mean()
    assert set(kit.index[kit > .5]) == {"RAM-kit", "KEN-kit", "KEN-copy", "BEE-kit", "SUG-kit", "COA-kit", "QUI"}, kit.to_dict()
    one = pd.DataFrame({"v": [6.6, 6.7], "OrganizationIdentifier": "x", "OrganizationFormalName": ["Creek Friends (Volunteer)", "State DEQ"]})
    assert list(C.by_kit(one)) == [True, False]


def test_two_names():
    """Two owners' names for one station are one station, each reading once; a probe's station beside it stays its own."""
    st = C.stations().set_index("id")
    assert "KEN-copy" not in st.index and st.n["KEN-kit"] == 7 and st.kit["KEN-kit"] and not st.kit["KEN-lab"]
    assert {"BEE-usgs", "BEE-mon", "RAM-lab"} <= set(st.index) and st.side["SRUNT2"] and not st.side.drop("SRUNT2").any()
    assert not C.on_side("Shoup Run upstream the mouth of UNT 2") and C.on_side("NNT Craig Creek")


def test_marks():
    au = gpd.GeoDataFrame({"codes": ["ph,temp", "high,temp"]}, geometry=[V2.geometry[V2.comid.eq(6)].iloc[0], V2.geometry[V2.comid.eq(5)].iloc[0]],
                          crs=CRS).to_crs(4326)                     # (a listing for a pH too high backs no low reading)
    a = run(lambda: au)
    assert 1 not in a, "Ramseys Draft: a strip against a laboratory"
    assert 2 not in a, "Kennedy Creek: a strip, its copy under a second name, and a laboratory at 5.1"
    assert a[3][0] == 4.95 and a[3][2] == "probe" and a[33][0] == 4.95, "Beech Creek: probe and strip agree"
    assert a[4][0] == 3.87 and a[4][2] == "probe", "Contrary Creek: clean water further down is no contradiction"
    assert 5 not in a and 8 not in a and 9 not in a and 7 not in a, a
    assert a[6] == (4.0, "COA-kit", "list", 6.0) and a[33][3] == 420 and set(a) == {3, 33, 4, 6}, a
    assert set(run(None)) == {3, 33, 4}                             # no listings to be had: the kit alone marks nothing


def test_shown():
    """The cards' readings: any value, the last 15 years' or the older ones with their year, a strip only where no probe
    says otherwise, two answers where a plant stands between two stations; up and down the same water, no further."""
    a, st, off = run("shown")
    Y = C.dt.date.today().year
    say = lambda c: C.reading(*(a[c][k] for k in ("ph_med", "ph_n", "ph_y0", "ph_y1", "ph_kit", "ph_lo", "ph_hi")))
    assert say(1) == f"pH 6.6 measured ({Y - 5}, 4 readings)"                # Ramseys Draft: the laboratory's, not the strips'
    assert a[2]["ph_med"] == 5.11 and not a[2]["ph_kit"] and abs(a[8]["ph_lo"] - 4.935) < .01 and a[8]["ph_hi"] == 6.6
    assert say(9) == f"pH 4.2 measured ({Y - 5}, 2 readings)"               # (4.15)
    assert say(10) == f"pH last measured {Y - 17}: 4.4 (4 readings)" == say(101) and 102 not in a, a.get(10)     # not the river it joins
    assert say(11) == f"pH 4.6 to 7.5 measured ({Y - 5}, 7 readings)"
    assert say(12) == f"pH 6.5 measured (volunteers' kit, {Y - 5}, 1 reading)"
    assert say(5) == f"pH 4.0 measured (volunteers' kit, {Y - 5}, 3 readings)" and 7 not in a      # (a side stream's station says nothing of Shoup Run)
    assert a[34]["ph_med"] == 6.61 and a[3]["ph_med"] == 4.95 and 44 in a and a[44]["ph_med"] == 7.01
    assert list(off.id) == ["OFF"] and "OFF" not in set(st.id)
    assert not st.discharge.any() and st.set_index("id").low["BEE-usgs"] == 4


def test_direction():
    """A listing "for pH" is called acid or too high by the probes' readings on that water, and neither where they don't tell."""
    st = run("shown")[1]
    g = lambda *c: gpd.GeoDataFrame(dict(state="VA", unit=[f"u{i}" for i in c], codes="ph,temp"), geometry=[V2.geometry[V2.comid.eq(i)].iloc[0] for i in c], crs=CRS).to_crs(4326)
    assert list(C.direction(g(3, 5, 11), st).codes) == ["acid,temp", "ph,temp", "acid,temp"]       # (strips tell nothing)
    assert list(C.direction(g(3), st.assign(low=0, high=2)).codes) == ["high,temp"] and list(C.direction(g(3), st.assign(low=1, high=1)).codes) == ["ph,temp"]


def test_card():
    r = dict(acid_factor=1.0, acid_ph=np.nan, ph_med=6.8, ph_lo=np.nan, ph_hi=np.nan, ph_n=1204, ph_y0=2012, ph_y1=2024, ph_kit=0, listings="high,temp")
    assert C.card(r) == "pH 6.8 measured (2012–2024, 1,204 readings) · State's impaired list: too warm, pH too high"
    assert C.card(dict(r, ph_med=np.nan, listings="")) == "" and "pH" not in C.card(dict(r, ph_med=np.nan, listings="temp"))      # nothing said, never "fine"
    assert C.card(dict(r, acid_factor=.2, acid_ph=3.9, ph_med=3.87, listings="")) == "pH 3.9 measured (2012–2024, 1,204 readings): too acid for trout (fish score × 0.2)"
    assert C.card(dict(r, acid_factor=.2, acid_ph=3.87, ph_med=np.nan, listings="")).startswith("pH 3.9 measured upstream: too acid")
    assert C.card(dict(r, acid_factor=.2, acid_ph=3.87, ph_med=5.6, listings="")) == "pH 5.6 measured (2012–2024, 1,204 readings) · pH 3.9 measured upstream: too acid for trout (fish score × 0.2)"
    # one field, the same words in the 2D card, the 3D card, the portable map and the export
    read = lambda f: open(f"{ROOT}/scripts/{f}").read()
    row = """(p.wq ? `<tr><td>Water quality</td><td>${esc(p.wq).split(" · ").join("<br>")}</td></tr>` : "")"""
    assert all(row in read(f) for f in ("map_drainages.js", "map3d.html", "14_portable.py")) and '["wq", "Water quality"]' in read("web/lib/streams/export.js")
    # on a phone the shell sorts the rows: what is wrong stays on top, the whole row in the Water section, not under "More details"
    shell = read("map_shell.js")
    assert 'rowOf(tbl, "Water quality")' in shell and "/too acid for trout|impaired list|as one group/" in shell
    import exportdata
    assert "wq" in exportdata.REACH and '"wq": [chemistry.card(r)' in read("06_map.py")


def test_brook():
    """A brook NHDPlus doesn't map is matched to the river it joins: it gets no reading of the river's, and no mark."""
    k = C.compute(pd.DataFrame(dict(sid=list("abcde"), comid=[3, 3, 3, 33, np.nan], area_full_km2=[390.0, 2.0, 200.0, 180.0, 390.0])), {3: (4.95, "BEE-usgs", "probe", 397.0), 33: (4.95, "BEE-usgs", "probe", 420.0)})
    assert list(k.acid_ph.fillna(0)) == [4.95, 0, 4.95, 0, 0] and list(k.acid_by) == ["probe", "", "probe", "", ""] and k.acid_km2[0] == 397, k
    assert C.compute(pd.DataFrame(dict(sid=["a"], comid=[3])), {3: (4.95, "BEE-usgs", "probe", 397.0)}).acid_ph[0] == 4.95      # (no drainage known: as it was)
    mine = pd.DataFrame(dict(sid=["a", "b"], comid=[1, 1], area_full_km2=[50.0, 2.0]))
    t = C.compute(mine, {}, {1: dict(ph_med=6.6, ph_lo=np.nan, ph_hi=np.nan, ph_n=3, ph_y0=2020, ph_y1=2021, ph_kit=0, km2=55.0)})
    # ... but a station's own where one stands on it; not at a confluence, unless the station names the creek
    line = lambda y: LineString([(X0, Y0 + y), (X0 + 2000, Y0 + y)])
    pt = gpd.GeoSeries(gpd.points_from_xy([X0 + 1000], [Y0 + 36010]), crs=CRS).to_crs(4326).iloc[0]
    mine = gpd.GeoDataFrame(dict(sid=list("abc"), comid=np.nan, name=["", "Red Run", "Big River"], area_full_km2=[2.0, 3.0, 90.0]),
                            geometry=[line(33500), line(36000), line(36020)], crs=CRS)
    off = run("shown")[2]
    two = pd.concat([off, off.assign(id="B", name="At Bridge", lat=pt.y, lon=pt.x)])
    assert list(C.compute(mine, {}, {}, two).ph_med.fillna(0)) == [5.2, 0, 0]
    assert list(C.compute(mine, {}, {}, two.assign(name="Red Run at Bridge")).ph_med.fillna(0)) == [5.2, 5.2, 0]
    assert t.ph_med[0] == 6.6 and pd.isna(t.ph_med[1]) and list(t)[1 + len(C.MARKS):] == C.READING


def test_score():
    """A trout water designation gives way to a probe's pH under 4.5, never to a kit's."""
    s = pd.DataFrame(dict(acid_ph=[4.0, 4.0, 4.0, 4.7, 4.0], acid_by=["probe", "list", "list", "probe", "probe"], spp_found=None, brook_found=np.nan,
                          trout_found=[np.nan] * 4 + [2020], trout_absent=np.nan, trout_water=["Designated", "Designated", None, "Designated", None]))
    assert list(scoring.acid_factor(s)) == [.2, 1, .2, 1, 1]
    assert list(scoring.acid_factor(s.drop(columns="acid_by"))) == [1, 1, .2, 1, 1]     # a table of before: not known who read it
    # trout found longer ago than trout_signs' ten years: spared at pH 4.75 (East Fork Glady Fork, found 2012), not under 4.5, nor
    # where a later survey found none
    o = pd.DataFrame(dict(acid_ph=[4.75, 4.2, 4.75], acid_by="probe", spp_found=None, brook_found=np.nan, trout_found=2012.0,
                          trout_absent=[np.nan, np.nan, 2015], trout_water=None))
    assert list(scoring.acid_factor(o)) == [1, .2, .2]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
