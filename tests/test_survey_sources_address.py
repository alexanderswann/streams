"""Every source of data/survey_sources.json can be read from somewhere: it has an address to read, a file in the project, or
says that only the user can fetch it (2026-12-29: a USGS file on a host closed to Claude had neither, and each build printed
"not fetched (TypeError: 'NoneType' object is not subscriptable)")."""
import json, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
READ = {"csv", "zip_csv", "xlsx", "shapefile", "zip_gdb", "socrata"}       # surveyfiles._table's types read from file_url
d = json.load(open(f"{ROOT}/data/survey_sources.json"))
bad = []
for s in d:
    if not s.get("key") or s.get("needs_user"):
        continue
    if s["type"] in READ and not s.get("file_url") and not s.get("place_layers"):
        bad.append(s["key"])
    if s["type"] == "arcgis" and not (s.get("layer_url") or s.get("url")):
        bad.append(s["key"])
assert not bad, f"no address and no needs_user: {bad}"
assert sum(bool(s.get("needs_user")) for s in d) >= 33
print(f"ok: {len(d)} survey sources, each with an address or a word on who fetches it")

# a server that leaves out the certificate its own is signed by: checked with that one beside the usual roots, never unchecked
import ssl, sys, tempfile
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "central_vt")
import certifi, surveyfiles as SF
SF.NATIONAL = tempfile.mkdtemp()
assert SF._trust({}) == {}
for s in SF.specs():
    if s.get("issuer"):
        v = SF._trust(s)["verify"]
        n = [len(ssl.create_default_context(cafile=f).get_ca_certs()) for f in (certifi.where(), v)]
        assert n[1] == n[0] + 1, (s["key"], n)
print("ok: a missing certificate is added, none is waived")

# an address that was open and closed later: our last good copy stays in use, a file of the user's goes before it, and the
# columns of files nobody has seen yet read as their description says
import surveyfiles, userfiles
SF.INBOX = tempfile.mkdtemp(); os.makedirs(f"{SF.NATIONAL}/survey_files", exist_ok=True)
by = {s["key"]: s for s in SF.specs()}
box_ = (-122, 39, -121, 40)
s = by["long_bar_stranding_yuba"]
assert s.get("kept") and SF._rows(s, box_) is None                # no copy, no file: nothing, and no request
row = "date,year,pool_id,total_chn,total_omy,xcoord,ycoord\n2025-05-01,2025,P1,{},0,-121.39,39.22\n"
open(f"{SF.NATIONAL}/survey_files/{s['key']}.csv", "w").write(row.format(3))
assert SF._rows(s, box_).total_chn.astype(int).tolist() == [3]
os.makedirs(f"{SF.INBOX}/ca/{s['key']}"); open(f"{SF.INBOX}/ca/{s['key']}/a.csv", "w").write(row.format(8))
assert SF._rows(s, box_).total_chn.astype(int).tolist() == [8]
assert not any(x.get("kept") and not x.get("needs_user") for x in by.values())
h = by["hallwood_snorkel_yuba"]
os.makedirs(f"{SF.INBOX}/ca/{h['key']}")
open(f"{SF.INBOX}/ca/{h['key']}/s.csv", "w").write("year,date,transect_id,coord_trans_start_x,coord_trans_start_y,common_name,count\n2019,2019-04-02,T1,-121.47,39.2,rainbow trout,4\n")
t = SF._rows(h, box_)
assert len(t) == 1 and abs(t._lat.iloc[0] - 39.2) < 1e-6 and int(t._year.iloc[0]) == 2019
print("ok: a closed address keeps its last good copy; a user's file goes first")
