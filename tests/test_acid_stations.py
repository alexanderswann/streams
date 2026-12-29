"""chemistry.py: which pH readings may mark a creek acid (2026-12-29). A paper strip or colour kit alone never does; a probe's
does; no reading does where another station on that water reads more than 1 higher. The places are real, the lines made up:
Ramseys Draft and Kennedy Creek (Virginia, strips against the university's laboratory), Beech Creek and Shoup Run
(Pennsylvania's coal fields), Contrary Creek (Virginia's pyrite mines).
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


def site(id, org, x, y, vals, method=(None, None), name="", words="", first=0):
    p = gpd.GeoSeries(gpd.points_from_xy([X0 + x], [Y0 + y]), crs=CRS).to_crs(4326).iloc[0]
    SITES.append(dict(MonitoringLocationIdentifier=id, MonitoringLocationName=name or id, MonitoringLocationDescriptionText=words,
                      LatitudeMeasure=p.y, LongitudeMeasure=p.x))
    for k, v in enumerate(vals):
        ROWS.append({"MonitoringLocationIdentifier": id, "OrganizationIdentifier": org.split(" ")[0], "OrganizationFormalName": org,
                     "ActivityStartDate": f"{C.dt.date.today().year - 5}-{1 + (first + k) % 12:02d}-{1 + (first + k) // 12:02d}", "ResultMeasureValue": v,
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
    return gpd.GeoDataFrame(LINES, crs=CRS)


def run(listed):
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/flow")
        V2.to_file(f"{t}/flow/nhdplus_v2.gpkg")
        C.SHARED = t
        return C.acid_comids(C.stations(), listed)


V2 = build()
C._wqp = lambda kind, bounds: pd.DataFrame(ROWS if kind == "Result" else SITES)
tempsites.srbc_ph = lambda b: pd.DataFrame()


def test_kits():
    """The method's name, the quarter steps, a volunteer owner with no method; a volunteer's probe is a probe."""
    r = pd.DataFrame(ROWS).assign(v=lambda d: d.ResultMeasureValue.astype(float))
    kit = C.by_kit(r).groupby(r.MonitoringLocationIdentifier).mean()
    assert set(kit.index[kit > .5]) == {"RAM-kit", "KEN-kit", "KEN-copy", "BEE-kit", "SUG-kit", "COA-kit"}, kit.to_dict()
    one = pd.DataFrame({"v": [6.6, 6.7], "OrganizationIdentifier": "x", "OrganizationFormalName": ["Creek Friends (Volunteer)", "State DEQ"]})
    assert list(C.by_kit(one)) == [True, False]


def test_two_names():
    """Two owners' names for one station are one station, each reading once; a probe's station beside it stays its own."""
    st = C.stations().set_index("id")
    assert "KEN-copy" not in st.index and st.n["KEN-kit"] == 7 and st.kit["KEN-kit"] and not st.kit["KEN-lab"]
    assert {"BEE-usgs", "BEE-mon", "RAM-lab"} <= set(st.index) and st.side["SRUNT2"] and not st.side.drop("SRUNT2").any()
    assert not C.on_side("Shoup Run upstream the mouth of UNT 2") and C.on_side("NNT Craig Creek")


def test_marks():
    au = gpd.GeoDataFrame({C.PH_CAUSE: ["Cause", "Meeting Criteria"]}, geometry=[V2.geometry[V2.comid.eq(6)].iloc[0], V2.geometry[V2.comid.eq(5)].iloc[0]],
                          crs=CRS).to_crs(4326)
    a = run(lambda: au)
    assert 1 not in a, "Ramseys Draft: a strip against a laboratory"
    assert 2 not in a, "Kennedy Creek: a strip, its copy under a second name, and a laboratory at 5.1"
    assert a[3][0] == 4.95 and a[3][2] == "probe" and a[33][0] == 4.95, "Beech Creek: probe and strip agree"
    assert a[4][0] == 3.87 and a[4][2] == "probe", "Contrary Creek: clean water further down is no contradiction"
    assert 5 not in a and 8 not in a and 9 not in a and 7 not in a, a
    assert a[6] == (4.0, "COA-kit", "list") and set(a) == {3, 33, 4, 6}, a
    assert set(run(None)) == {3, 33, 4}                             # no listings to be had: the kit alone marks nothing


def test_score():
    """A trout water designation gives way to a probe's pH under 4.5, never to a kit's."""
    s = pd.DataFrame(dict(acid_ph=[4.0, 4.0, 4.0, 4.7, 4.0], acid_by=["probe", "list", "list", "probe", "probe"], spp_found=None, brook_found=np.nan,
                          trout_found=[np.nan] * 4 + [2020], trout_absent=np.nan, trout_water=["Designated", "Designated", None, "Designated", None]))
    assert list(scoring.acid_factor(s)) == [.2, 1, .2, 1, 1]
    assert list(scoring.acid_factor(s.drop(columns="acid_by"))) == [1, 1, .2, 1, 1]     # a table of before: not known who read it


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
