"""The national parks' own fish lists (NPSpecies) held against the trout, char, salmon, grayling and whitefish the maps record inside
each park: a kind the map names in a park whose list does not have it may be a wrong name or a wrong place; a kind on the list with no
record of ours in the park is a survey we lack (2026-12-30; before, one park's list was stored and nothing read it). A list says a fish
lives in the park, never where: it goes on no creek and in no score.

    .venv/bin/python audit/scripts/park_fish.py [area ...]
      MAP_DIR   folder of <area>/context/fish_evidence.gpkg and trout_evidence.gpkg (default: the build's output/)
Writes park_fish.md in AUDIT_TABLES. Reports, never fails."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import NAMES, BROOT, ROOT, TABLES
sys.path.insert(0, f"{ROOT}/scripts")

PARKS = ("https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/NPS_Land_Resources_Division_Boundary_and_Tract_Data_Service"
         "/FeatureServer/2/query")
LIST = "https://irmaservices.nps.gov/v3/rest/npspecies/checklist/{}/Fish?format=json"
LATIN = {"oncorhynchus mykiss": "rainbow", "salmo trutta": "brown", "salvelinus fontinalis": "brook", "salvelinus namaycush": "lake",
         "salvelinus confluentus": "bull", "salvelinus malma": "dolly", "salvelinus alpinus": "arcticchar", "thymallus arcticus": "grayling",
         "oncorhynchus clarkii": "cutthroat", "oncorhynchus nerka": "kokanee", "oncorhynchus tshawytscha": "chinook",
         "oncorhynchus kisutch": "coho", "oncorhynchus keta": "chum", "oncorhynchus gorbuscha": "pink", "salmo salar": "atlantic",
         "oncorhynchus gilae": "gila", "oncorhynchus aguabonita": "golden", "prosopium": "whitefish", "coregonus": "whitefish"}
ONE = {"steelhead": "rainbow", "sockeye": "kokanee", "cisco": "whitefish", "golden": "rainbow", "apache": "gila"}       # (one species, or one the lists hold together)


def on_list(rows):
    """The kinds a park's list has: {kind}, by the scientific names; a hybrid ("X") and a fish it says is not in the park are none."""
    out = set()
    for r in rows:
        n = str(r.get("ScientificName") or "").lower()
        if " x " in n or str(r.get("Occurrence") or "").lower() in ("not in park", "unconfirmed", "false report"):
            continue
        out |= {k for latin, k in LATIN.items() if n.startswith(latin)}
    return {ONE.get(k, k) for k in out}


def compare(listed, seen):
    """(kinds the map records and the list lacks, kinds the list has and the map does not record)."""
    seen = {ONE.get(k, k) for k in seen}
    return sorted(seen - listed), sorted(listed - seen)


def main():
    import geopandas as gpd, pandas as pd, netfetch, troutspecies
    areas = sys.argv[1:] or list(NAMES)
    maps, rows = os.environ.get("MAP_DIR", f"{BROOT}/output"), []
    for a in areas:
        ev = []
        for f in ("fish_evidence", "trout_evidence", "salmon_evidence"):
            p = f"{maps}/{a}/context/{f}.gpkg"
            if os.path.exists(p):
                e = gpd.read_file(p)
                e["words"] = e.species if "species" in e else e.label
                ev.append(e[["words", "label", "year", "geometry"]].to_crs(4326))
        if not ev:
            continue
        ev = pd.concat(ev, ignore_index=True)
        ev = ev[ev.year.isna() | (ev.year >= troutspecies.RECORDS_SINCE)]
        w, s, e_, n = ev.total_bounds
        q = dict(where="1=1", geometry=f"{w},{s},{e_},{n}", geometryType="esriGeometryEnvelope", inSR=4326, outFields="UNIT_CODE,UNIT_NAME",
                 returnGeometry="true", outSR=4326, maxAllowableOffset=0.0005, f="geojson")
        js = netfetch.last_good(f"nps-boundaries-{a}", lambda: netfetch.fetch("GET", PARKS, params=q).json(), "the national parks' boundaries")
        if not js.get("features"):
            print(f"{a}: no national park on the map")
            continue
        parks = gpd.GeoDataFrame.from_features(js["features"], crs=4326)
        parks["geometry"] = parks.make_valid()
        for u in parks.dissolve("UNIT_CODE", as_index=False).itertuples():
            netfetch.wait(3, LIST)
            listed = on_list(netfetch.last_good(f"npspecies-{u.UNIT_CODE}", lambda: netfetch.fetch("GET", LIST.format(u.UNIT_CODE)).json(),
                                                f"NPSpecies' fish of {u.UNIT_NAME}") or [])
            x = ev[ev.within(u.geometry)]
            by = {}
            for t in x.itertuples():
                for k in troutspecies.named(t.words):
                    by.setdefault(ONE.get(k, k), []).append(t.label)
            extra, lack = compare(listed, by) if listed else ([], [])          # (no list of fish kept for the park: nothing to hold against)
            rows.append(dict(map=a, park=u.UNIT_NAME, listed=", ".join(sorted(listed)) or "no trout or salmon on its list", records=len(x),
                             not_on_list="; ".join(f"{k} ({len(by[k])} records, e.g. {str(by[k][0])[:90]})" for k in extra), no_record=", ".join(lack)))
    t = pd.DataFrame(rows)
    print(t.to_string(index=False) if len(t) else "no park on these maps")
    with open(f"{TABLES}/park_fish.md", "w") as f:
        f.write("# The national parks' fish lists against the maps' records\n\n" + "".join(
            f"- {r.map}, {r.park}: list: {r.listed}; {r.records} records of ours inside; recorded and not on the list: {r.not_on_list or 'none'}; "
            f"on the list, no record of ours: {r.no_record or 'none'}\n" for r in t.itertuples()))


if __name__ == "__main__":
    main()
