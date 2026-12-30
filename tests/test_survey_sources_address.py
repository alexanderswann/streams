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
