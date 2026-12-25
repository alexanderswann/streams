#!/bin/zsh
# The fetch desk files a download the build has a reader for into that reader's folder, by the address macOS recorded or, when the
# browser recorded none, by its own name; the personal files in Downloads stay. Scratch folders only.
REPO=${0:a:h:h}; T=$(mktemp -d); PY=${FD_PYTHON:-/Users/mac/Fishing/.venv/bin/python}; [[ -x $PY ]] || PY=python3
mkdir -p $T/repo/{tools,data,audit,scripts} $T/dl $T/inbox
cp -R $REPO/tools/fetchdesk $T/repo/tools/; cp $REPO/data/{agency_inventory,stored_layers}.csv $T/repo/data/; cp -R $REPO/audit/scripts $T/repo/audit/; cp $REPO/scripts/*.(py|csv|json)(N) $T/repo/scripts/
export FD_DOWNLOADS=$T/dl FD_INBOX=$T/inbox USER_FETCHED=$T/inbox/user-fetched FD_SETTLE=0 FD_PYTHON=$PY PYTHONDONTWRITEBYTECODE=1
cat > $T/make.py <<'P'
import os, subprocess, plistlib, zipfile
D, SB = os.environ["FD_DOWNLOADS"], "https://www.sciencebase.gov/catalog/"
def f(name, *urls):
    p = f"{D}/{name}"; open(p, "w").write(name)
    if urls:
        subprocess.run(["xattr", "-wx", "com.apple.metadata:kMDItemWhereFroms", plistlib.dumps(list(urls), fmt=plistlib.FMT_BINARY).hex(), p], check=True)
f("conterminousUS_falls_nhd.geojson", "https://www.sciencebase.gov/"); f("conterminousUS_falls_nhd.xml", "https://www.sciencebase.gov/")
f("dwca-vt_dec_aquatic-v1.0.zip", "file:///"); f("dwca-vt_dec_aquatic-v1.0 (1).zip", "file:///")     # (the same file twice)
open(f"{D}/dwca-vt_dec_aquatic-v1.0 (1).zip", "w").write("dwca-vt_dec_aquatic-v1.0.zip")
f("NFHAP2010_Community_Fish_Data.gdb (1).zip", "https://bucket.s3.amazonaws.com/x", "https://www.sciencebase.gov/")
f("SE_BKT_SampleCounts.csv")                                                   # no address recorded
f("StreamSpeciesDataset_v1_1_3_edited.csv", SB + "item/6644dcf4d34e1955f5a42a13")   # the first of two files
def kmz(name, link, *xy):
    with zipfile.ZipFile(f"{D}/{name}", "w") as z:
        z.writestr("doc.kml", "".join(f'<Placemark><a href="{link}/x"/><coordinates>{x},{y}</coordinates></Placemark>' for x, y in xy))
W = "https://www.worldwaterfalldatabase.com/waterfall"
kmz("waterfalls.kmz", W, (-122.1, 44.5), (-121.8, 45.5), (-121.7, 45.8))               # two in Oregon, one over the river
kmz("waterfalls (1).kmz", W, (-72.8, 44.1)); kmz("waterfalls (2).kmz", "https://my.own.trip", (-72.8, 44.1))
f("FLOwPER_2021_Data.zip", SB + "item/6627e820d34ea70bd5f033f9")                 # one of the row's five years
f("fish budget.csv"); f("my fish list.csv", "https://mail.example.com/a"); f("track.kmz", "https://example.com/track.kmz")
P
$PY - $T/repo <<'P'                                     # (the rows as before any download, whatever the real inventory says by now)
import csv, sys
csv.field_size_limit(10**9); R = sys.argv[1]; p = f"{R}/data/agency_inventory.csv"
ids = {i for r in csv.DictReader(open(f"{R}/tools/fetchdesk/ready.csv")) for i in r["ids"].split()}
rd = csv.DictReader(open(p, encoding="utf-8", newline="")); rows = list(rd)
for r in rows:
    if r["id"] in ids: r["status"] = "needs_user"
with open(p, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, rd.fieldnames, lineterminator="\n"); w.writeheader(); w.writerows(rows)
P
$PY $T/make.py; zsh $T/repo/tools/fetchdesk/process.sh > $T/out 2>&1 || { cat $T/out; echo "FAIL: process.sh"; exit 1 }
$PY - $T <<'P' || { cat $T/out; exit 1 }
import csv, os, sys
T = sys.argv[1]; F = f"{T}/inbox/user-fetched"; csv.field_size_limit(10**9)
got = {os.path.relpath(os.path.join(d, f), F) for d, _, fs in os.walk(F) for f in fs}
want = {"us/usgs_falls_v2/conterminousUS_falls_nhd.geojson", "us/usgs_falls_v2/conterminousUS_falls_nhd.xml", "vt/bbd9ed69/dwca-vt_dec_aquatic.zip", "vt/wwd/waterfalls.kmz", "us/nfhp/NFHAP2010_Community_Fish_Data.gdb.zip", "us/usgs_se_brook_trout/SE_BKT_SampleCounts.csv",
        "wy/uw_stream_species/StreamSpeciesDataset_v1_1_3_edited.csv", "or/wwd/waterfalls.kmz", "us/flowper_2021/FLOwPER_2021_Data.zip"}
left = set(os.listdir(f"{T}/dl"))
st = {r["id"]: r["status"] for r in csv.DictReader(open(f"{T}/repo/data/agency_inventory.csv", encoding="utf-8"))}
page = open(f"{T}/inbox/start-here.html").read()
for ok, what in ((got == want, f"filed: {sorted(got ^ want)}"), (left == {"fish budget.csv", "my fish list.csv", "track.kmz", "waterfalls (2).kmz", "dwca-vt_dec_aquatic-v1.0.zip"}, f"left in Downloads: {sorted(left)}"),
                 (st["US-ad23e691"] == st["US-df0108a5"] == st["US-8be75e76"] == "read", "rows whose files are all here are read"),
                 (st["WY-c09d84b2"] == st["US-d52cba76"] == st["US-3cd67ab0"] == "needs_user", "rows with files still to come stay open"),
                 (page.count("Received") + page.count(": received") == 7, "the start page shows seven received")):
    print("ok  " if ok else "FAIL", what)
    if not ok: sys.exit(1)
P
echo "PASS"; rm -rf $T
