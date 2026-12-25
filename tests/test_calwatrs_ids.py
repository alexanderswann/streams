"""CalWATRS points of diversion keep their right's application number, and the rights' annual reports are asked for by it.
The reader's list of columns left the number out, so four California maps' report tables were written with no rows
(found 2026-12-24). Rights without a number: a NOTE, no question asked, and earlier tables stay."""
import contextlib, io, os, sys, tempfile, zipfile
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, pandas as pd
import add12, diversions, flowlib, netfetch

tmp = tempfile.mkdtemp()
flowlib.FLOW = add12.FLOW = tmp
base = {"GR_FEATURE_TYPE": "Point of Diversion", "GR_STATUS": "Active", "WR_APP_CLAIM_STATUS": "Active",
        "POLY_MAXFLOWRATE": 1.5, "POLY_MAXFLOWRATEUNIT": "Cubic Feet per Second", "POLY_SOURCE": "UNSP",
        "WR_APP_CLAIM_BENEFICIALPURPOSESOFUSE": "Irrigation", "GR_WATERCOURSE_NAME": "TEST CREEK", "POLY_LATITUDE": 34.3,
        "WR_OWNER_NAME": "not to be read"}
rows = [dict(base, GR_OBJECT_ID=1, GR_APPLICATION_NUMBER="A015281", POLY_LONGITUDE=-118.10),
        dict(base, GR_OBJECT_ID=2, GR_APPLICATION_NUMBER="S022459", POLY_LONGITUDE=-118.11),
        dict(base, GR_OBJECT_ID=3, GR_APPLICATION_NUMBER=np.nan, POLY_LONGITUDE=-118.12)]
with zipfile.ZipFile(f"{tmp}/calwatrs-geospatial.zip", "w") as z:
    z.writestr("GEOSPATIAL_RELATIONSHIPS.csv", pd.DataFrame(rows).to_csv(index=False))
netfetch.keep_old = lambda path, get, what: None                # (the copy above is the file)

got = diversions._calwatrs_rows((-119, 34, -118, 35))
assert "WR_OWNER_NAME" not in pd.DataFrame(got), "owners' names are not to be read"
t = diversions._california((-119, 34, -118, 35))
assert len(t) == 3 and set(t.right) == {"A015281", "S022459", ""}, t.right.tolist()

asked, dam = [], []
def query(url, field, ids, fields, extra=""):
    asked.append((url, sorted(ids)))
    if url != add12.CA_AR:
        return [{"water_right_id": i} for i in ids]
    zero = {f: None for f in fields}
    return [dict(zero, wr_waterrightid__c="A015281", wr_year__c=2023, wr_monthlydiversionunit__c="Acre-feet",
                 **{f"wr_{m}diversionvolume__c": 10.0 for m, _ in add12.CA_MONTHS})]
add12._ca_query, add12._dam_tables = query, lambda ids: dam.append(sorted(ids))
out = add12.after(t)
assert [i for _, i in asked] == [["A015281", "S022459"]] * 2 and dam == [["A015281", "S022459"]], (asked, dam)
cfs = 40 / (123 * add12.AF_CFS_DAY)
assert np.isclose(out.set_index("right").summer_cfs["A015281"], cfs) and out.summer_cfs.notna().sum() == 1
assert len(pd.read_csv(f"{tmp}/calwatrs_reports.csv.gz")) == 1 and len(pd.read_csv(f"{tmp}/calwatrs_rights.csv.gz")) == 2
assert out.drop(columns="summer_cfs").equals(t), "the points themselves must not change"

asked.clear(); say = io.StringIO()
with contextlib.redirect_stdout(say):
    none = add12.after(t.assign(right=""))
assert not asked and none.summer_cfs.isna().all() and "NOTE" in say.getvalue(), say.getvalue()
assert len(pd.read_csv(f"{tmp}/calwatrs_reports.csv.gz")) == 1, "the earlier table must stay"
print("test_calwatrs_ids: ok")
