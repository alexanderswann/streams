"""The stream lines two agencies put a flow on, as map files for the checks that hold them against ours:
    AREA=lexington_va python tools/flow_lines.py wv <out.gpkg>          West Virginia's 7Q10 (audit/scripts/wv_low_flow.py)
    AREA=central_pa python tools/flow_lines.py drying <out.gpkg>        USGS's chance of a dry day (audit/scripts/drying_lines.py)
Pages of the open services, one request at a time; the pages lie beside <out.gpkg> until all are in, so a stopped run goes on.
"""
import csv, io, json, os, sys, time, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
AGENT = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
WV = "https://tagis.dep.wv.gov/arcgis/rest/services/app_services/hydro_data_wm_visual_7Q10/MapServer/0/query"
WV_FIELDS = "OBJECTID_1,GNIS_Name,FCode,DA_sq_mi,annual_7q10,fall_D50,summer_D50,annual_d50,gage_stream,regulated,karst_warning,drainage_threshold_warning,annual_7q10_gage"
EDH = "https://3dhp.nationalmap.gov/arcgis/rest/services/usgs_3dhp_all/FeatureServer/50/query"
CHANCES = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/3DHP/temp_tables/Prob_flow_July2026.zip"
UNITS = {"central_pa": "300269"}           # the work units with chances that lie on a map


def pages(url, q, key, size, kept):
    """Every feature of a layer inside the question q, by its number `key`, a page a file in the folder kept."""
    import requests
    os.makedirs(kept, exist_ok=True)
    last, out = -1, []
    while True:
        p = f"{kept}/{last + 1}.json"
        if not os.path.exists(p):
            d = requests.post(url, data=dict(q, where=f"({q.get('where', '1=1')}) AND {key} > {last}", orderByFields=key, resultRecordCount=size,
                                             outSR=4326, geometryPrecision=5, f="json"), headers=AGENT, timeout=120).json()
            if "features" not in d:
                raise RuntimeError(f"{url}: {str(d)[:200]}")
            with open(p, "w") as f:
                json.dump(d["features"], f)
            time.sleep(1)
        with open(p) as f:
            x = json.load(f)
        if not x:
            return out
        out += x
        last = max(f["attributes"][key] for f in x)


def shape(f):
    import shapely
    return shapely.MultiLineString([[c[:2] for c in p] for p in (f.get("geometry") or {}).get("paths", []) if len(p) > 1])


def main(what, out):
    import geopandas as gpd, requests
    from config import AREA, CRS, REGIONS
    from shapely.geometry import box
    ll = gpd.GeoSeries([box(*r["bbox"]) for r in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds
    kept = out + ".pages"
    if what == "wv":
        F = pages(WV, dict(geometry=",".join(f"{x:.4f}" for x in ll), geometryType="esriGeometryEnvelope", inSR=4326,
                           spatialRel="esriSpatialRelIntersects", outFields=WV_FIELDS, maxAllowableOffset=.0001), "OBJECTID_1", 1000, kept)
        g = gpd.GeoDataFrame([f["attributes"] for f in F], geometry=[shape(f) for f in F], crs=4326)
    else:
        z = zipfile.ZipFile(io.BytesIO(requests.get(CHANCES, headers=AGENT, timeout=300).content))
        n = next(n for n in z.namelist() if n.endswith(f"_{UNITS[AREA]}.csv"))
        c = {r["flowlineid3dhp"]: float(r["prob_one_dry_day"].replace("NA", "nan") or "nan") for r in csv.DictReader(io.TextIOWrapper(z.open(n)))}
        F = pages(EDH, dict(where=f"workunitid='{UNITS[AREA]}'", outFields="OBJECTID,id3dhp,gnisidlabel,featuretypelabel,arbolatesum"), "OBJECTID", 2500, kept)
        a = [f["attributes"] for f in F]
        g = gpd.GeoDataFrame(dict(id=[x["id3dhp"] for x in a], name=[x["gnisidlabel"] for x in a], kind=[x["featuretypelabel"] for x in a],
                                  up_km=[x["arbolatesum"] for x in a], chance=[c.get(x["id3dhp"]) for x in a]), geometry=[shape(f) for f in F], crs=4326)
    g.to_file(out)
    print(f"{AREA}: {len(g):,} lines -> {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("wv", "drying"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
