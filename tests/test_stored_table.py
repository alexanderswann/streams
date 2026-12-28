"""stored.read_table(): the records of a service's table. With latitude and longitude fields they come by the map's box, as
points; without, whole, as a table. By pages until the server's own count is reached; the fields that say who wrote a
record are never asked for (Kenai's unread tables, 2026-12-28)."""
import os, sys, tempfile

os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import config, netfetch, stored, pandas as pd

config.MAP_OUT = tempfile.mkdtemp()
stored._kept = lambda name, fetch, what, also=(): fetch()
D, I, S_ = "esriFieldTypeDouble", "esriFieldTypeInteger", "esriFieldTypeString"
TABLES = {
    "1": dict(name="FULL", maxRecordCount=2, fields=[("OBJECTID", "esriFieldTypeOID"), ("species", S_), ("latitude", D), ("longitude", D),
                                                     ("observer_name", S_), ("Last_Edited_By", S_), ("Contact_Phone", S_), ("CSTMRNM", S_), ("OWNER", S_), ("Comments", S_)],
              rows=[dict(OBJECTID=i, species="DV", latitude=60.0 + i / 10, longitude=-150.0) for i in range(5)]),
    "2": dict(name="Orgs", maxRecordCount=1000, fields=[("OBJECTID", "esriFieldTypeOID"), ("SUROWNER", S_), ("Creator", S_)],
              rows=[dict(OBJECTID=i, SUROWNER=f"o{i}", Creator="a person") for i in range(3)]),
    "3": dict(name="Words", maxRecordCount=1000, fields=[("OBJECTID", "esriFieldTypeOID"), ("LATITUDE", S_), ("LONGITUDE", S_)],
              rows=[dict(OBJECTID=1, LATITUDE="60 10 N", LONGITUDE="150 W")]),
}
asked, SHORT = [], False


class Ans:
    ok, status_code = True, 200

    def __init__(self, js):
        self.js = js

    def json(self):
        return self.js


def fetch(method, url, data=None, params=None, ok=None, **kw):
    t = TABLES[url.split("/FeatureServer/")[1].split("/")[0]]
    if not url.endswith("/query"):
        return Ans(dict(name=t["name"], type="Table", maxRecordCount=t["maxRecordCount"], objectIdField="OBJECTID",
                        fields=[dict(name=n, type=k) for n, k in t["fields"]]))
    asked.append(data)
    ok = lambda r: r["latitude"] is not None and 59 <= r["latitude"] <= 61 and -151 <= r["longitude"] <= -149
    rows = t["rows"] if data["where"] == "1=1" or "latitude" not in data["where"] else \
        [r for r in t["rows"] if (not ok(r) if "IS NULL" in data["where"] else ok(r))]
    if data.get("returnCountOnly"):
        return Ans(dict(count=len(rows)))
    if SHORT and data["resultOffset"]:
        return Ans(dict(features=[]))
    a, n = data["resultOffset"], data["resultRecordCount"]
    return Ans(dict(features=[dict(attributes={k: r.get(k) for k in data["outFields"].split(",")}) for r in rows[a:a + n]]))


netfetch.fetch = fetch
BOX = (-151.0, 59.0, -149.0, 61.0)
row = lambda layer, **kw: dict(dict(url="https://x.gov/rest/services/a/FeatureServer/", layer=layer, where="", fields="", key="k"), **kw)

g, why = stored.read_table(row("1"), BOX)
assert len(g) == 5 and not why and set(g["_layer"]) == {"FULL"} and (g.geom_type == "Point").all(), (g, why)     # three pages
assert g.crs.to_epsg() == 4326 and abs(g.geometry.iloc[1].y - 60.1) < 1e-9
assert any("latitude >= 59.00000 AND latitude <= 61.00000 AND longitude >= -151.00000" in a["where"] for a in asked), asked
for a in asked:                                                       # nobody's name was asked for
    assert not any(x in a.get("outFields", "") for x in ("observer", "Edited", "Phone", "CSTMR", "OWNER", "Comments")), a
g, why = stored.read_table(row("1", where="species='DV'"), BOX)
assert asked[-1]["where"].startswith("(species='DV') AND (latitude IS NULL"), asked[-1]

g, why = stored.read_table(row("2"), BOX)
assert not len(g) and why.startswith("table without coordinates kept whole: 3 rows x 2 columns"), why
t = pd.read_csv(f"{config.MAP_OUT}/context/stored/k_table.csv.gz")
assert list(t) == ["OBJECTID", "SUROWNER"] and len(t) == 3
g, why = stored.read_table(row("2", fields="SUROWNER"), BOX)
assert asked[-1]["outFields"] == "SUROWNER"
assert stored.read_table(row("2", fields="nothing"), BOX)[1].startswith("not read (the table has none")
g, why = stored.read_table(row("3"), BOX)                             # places as words can't be asked by the box: kept whole
assert "kept whole: 1 rows" in why and asked[-1]["where"] == "1=1", (why, asked[-1])

SHORT = True                                                          # the pages stop before the count: not read, not "read"
g, why = stored.read_table(row("1"), BOX)
assert g is None and why.startswith("not read (FetchError") and "2 of 5" in why, why
SHORT, stored.MAX_FEATURES = False, 4
g, why = stored.read_table(row("1"), BOX)
assert why.startswith("kept to its first 4 records of 5"), why
# records with no place, or one that can't be (a shifted column: a longitude of 2018), are not "nothing here"
TABLES["1"]["rows"], stored.MAX_FEATURES = [dict(OBJECTID=1, species="DV", latitude=60.0, longitude=-150.0), dict(OBJECTID=2, species="RT", latitude=60.0, longitude=2018),
                                            dict(OBJECTID=3, species="RT", latitude=None, longitude=None)], 400_000
g, why = stored.read_table(row("1"), BOX)
assert len(g) == 1 and why == "2 of its 2 records without a usable place kept as a table; ", why
assert pd.read_csv(f"{config.MAP_OUT}/context/stored/k_table.csv.gz").OBJECTID.tolist() == [2, 3]
TABLES["1"]["rows"].pop(0)
assert stored.read_table(row("1"), BOX)[1] == "2 of its 2 records without a usable place kept as a table; no record inside the study area"
TABLES["1"]["rows"] = []
assert stored.read_table(row("1"), BOX)[1] == "no record inside the study area"
print("test_stored_table: ok")
