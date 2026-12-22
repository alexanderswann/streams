#!/bin/zsh
# End-to-end test of the fetch desk in a scratch folder (does not touch ~/Downloads, ~/fishing-inbox or this repo's data).
HERE=${0:a:h}; REPO=${HERE:h:h}; T=$(mktemp -d); PY=${FD_PYTHON:-$REPO/.venv/bin/python}; [[ -x $PY ]] || PY=python3
git clone -q --local $REPO $T/repo 2>/dev/null || cp -R $REPO $T/repo
export FD_DOWNLOADS=$T/dl FD_INBOX=$T/inbox USER_FETCHED=$T/inbox/user-fetched FD_SETTLE=0 FD_PYTHON=$PY PYTHONDONTWRITEBYTECODE=1
mkdir -p $FD_DOWNLOADS $USER_FETCHED; cd $T/repo/tools/fetchdesk || exit 1
$PY - <<'P'
import os, zipfile, subprocess, plistlib, base64, json, common as C
D = os.environ["FD_DOWNLOADS"]; cs = C.cards()
def wf(p, urls): subprocess.run(["xattr", "-wx", "com.apple.metadata:kMDItemWhereFroms", plistlib.dumps(urls, fmt=plistlib.FMT_BINARY).hex(), p], check=True)
click = [c for c in cs if c["kind"] == "click"]
with zipfile.ZipFile(D + "/data.zip", "w") as f: f.writestr("a.shp", b"x")
wf(D + "/data.zip", [click[0]["url"], "https://example.org/"])
open(D + "/report.pdf", "wb").write(b"%PDF-1.4 fake"); wf(D + "/report.pdf", [click[1]["url"]])
s = next(c for c in cs if c["kind"] == "savepage")
open(D + "/fetchdesk-page__" + base64.urlsafe_b64encode(s["url"].encode()).decode().rstrip("=") + ".html", "w").write("<html>saved</html>")
t = [c for c in cs if c["kind"] == "terms"][:2]
json.dump({"decisions": [{"id": t[0]["ids"][0], "decision": "yes"}, {"id": t[1]["ids"][0], "decision": "no"}]}, open(D + "/fetchdesk-decisions-test.json", "w"))
open(D + "/photo.jpg", "wb").write(b"jpg"); wf(D + "/photo.jpg", ["https://example.com/photo.jpg"])
print("fake downloads:", sorted(os.listdir(D)))
P
zsh process.sh; echo "--- left in Downloads (expect photo.jpg only):"; ls $FD_DOWNLOADS
echo "--- filed:"; (cd $USER_FETCHED && find . -type f)
echo "--- arrivals.csv:"; cut -d, -f2-4 $FD_INBOX/arrivals.csv
echo "scratch: $T"
