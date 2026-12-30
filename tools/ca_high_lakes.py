"""data/ca_high_lakes.csv from CDFW's two layers of high mountain lakes: which water each fish survey was of, and how it
looked for fish. scripts/lakesurveys.py reads it when a map is drawn.

    .venv/bin/python tools/ca_high_lakes.py [--from DIR]        DIR: ds102.csv and ds103.csv as the services give them

  ds102  Fish - High Mountain Lakes: one row per species and survey, or one row for a survey that found no fish
  ds103  Amphibian Restoration - High Mountain Lakes: the lakes where CDFW "has begun removing fish to benefit a population of
         mountain yellow-legged frogs. The majority of lakes in this dataset are currently fishless" (its own words; no dates)
Both California-wide, CC BY 4.0, CDFW. One row per surveyed water:
  id, name, ha, lat, lon     CDFW's number (CaLakesID), name, area and a point in the water
  surveys                    "2001v0 2014g0": the year, how (v looked from the shore, g gill nets, h hook and line, e electrofishing), what
                             (t trout, char or salmon; x trout hybrids only; u trout whose kind isn't told; o other fish only; 0 nothing)
  frogs                      1 where the lake is on the frog list
A water both looked at and netted in one year keeps the nets alone where they found as much: what a net didn't catch says more."""
import csv, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd
import fishspecies

BASE = "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/{}/FeatureServer/0/query"
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "ca_high_lakes.csv")
HOW = {"visual": "v", "gill net": "g", "hook and line": "h", "electrofish": "e"}


def rows(service):
    got, off = [], 0
    while True:
        q = urllib.parse.urlencode(dict(where="1=1", outFields="*", returnGeometry="false", orderByFields="OBJECTID", resultOffset=off,
                                        resultRecordCount=2000, f="json"))
        with urllib.request.urlopen(urllib.request.Request(f"{BASE.format(service)}?{q}", headers=UA), timeout=120) as r:
            f = json.load(r)["features"]
        got += [x["attributes"] for x in f]
        if len(f) < 2000:
            return pd.DataFrame(got)
        off += 2000
        time.sleep(1)


def found(names):
    """What a survey's species names say: t, x, u, o or 0."""
    n = [str(x) for x in names if isinstance(x, str) and x.strip()]
    if any(fishspecies.is_trout(x) and fishspecies.shown(fishspecies.name(x)) and not re.search(r"(?i)hybrid", x) for x in n):
        return "t"
    if any(re.search(r"(?i)\b(?:trout|golden|rainbow|brook|brown|cutthroat)\b.*hybrid", x) for x in n):
        return "x"
    if any(re.fullmatch(r"(?i)\s*trout\s*", x) for x in n):
        return "u"
    return "o" if any(not re.search(r"(?i)^unknown", x) for x in n) else "0"


def main():
    if "--from" in sys.argv:
        d = sys.argv[sys.argv.index("--from") + 1]
        fish, frog = pd.read_csv(f"{d}/ds102.csv", low_memory=False), pd.read_csv(f"{d}/ds103.csv")
    else:
        fish, frog = rows("biosds102_fmu"), rows("biosds103_fmu")
    fish["y"] = pd.to_datetime(fish.SurveyDate, unit="ms").dt.year
    new = set(fish.FishSurveyMethod.dropna()) - set(HOW)
    if new or fish.FishSurveyMethod.isna().any():
        sys.exit(f"STOP: a survey method this reader doesn't know: {new or 'none given'}")
    sv = {}
    for (i, y), g in fish.groupby(["CaLakesID", "y"]):
        per = {}                                     # each method's own result, the most it found
        for m, h in g.groupby("FishSurveyMethod"):
            per[HOW[m]] = found(h.SpeciesName)
        top = max(per.values(), key="0ouxt".index)
        how = [k for k, v in per.items() if v == top]
        how = [k for k in how if k != "v"] or (["v"] if top != "0" or set(per) == {"v"} else sorted(set(per) - {"v"}))
        sv.setdefault(int(i), []).append(f"{y}{''.join(sorted(how))}{top}")
    cols = ["CaLakesID", "LakeName", "AreaHectares", "LatLong_Y", "LatLong_X"]
    lakes = pd.concat([fish[cols], frog[cols]]).drop_duplicates("CaLakesID").sort_values("CaLakesID")
    frogs = set(frog.CaLakesID.astype(int))
    with open(OUT + ".tmp", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "name", "ha", "lat", "lon", "surveys", "frogs"])
        for r in lakes.itertuples():
            i = int(r.CaLakesID)
            w.writerow([i, r.LakeName if isinstance(r.LakeName, str) else "", f"{r.AreaHectares:.2f}", f"{r.LatLong_Y:.6f}", f"{r.LatLong_X:.6f}",
                        " ".join(sorted(sv.get(i, []))), 1 if i in frogs else ""])
    os.replace(OUT + ".tmp", OUT)
    print(f"{OUT}: {len(lakes):,} waters, {sum(map(len, sv.values())):,} surveys, {len(frogs)} on the frog list")


if __name__ == "__main__":
    main()
