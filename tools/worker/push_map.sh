#!/bin/zsh
# Send a map built here (tools/worker/build_map.sh) to the Mac's inbox, for tools/worker/receive_map.sh there
# (2026-12-01). The laptop's key on the Mac is locked to one thing: an rsync server receiving into
# /Users/mac/fishing-inbox (a forced command; no shell, no other folders, no reading back). So this script only sends
# files. Every check that needs the Mac (its main, the clone root, the checksums) is receive_map.sh's.
#   zsh ~/Fishing/tools/worker/push_map.sh <the Mac's ssh host> <area>
# It stops, sending nothing, unless: this machine's build of <area> ended with exit 0 (data/worker_<area>.json;
# ALLOW_FAILED=1 takes one whose steps ran and whose check failed); nothing of <area> still runs here; the code here is
# the commit the build ran on, with no local changes, and equal to GitHub's (origin/main, or WORKER_BRANCH's); the
# inputs no step downloads are as they were when the build started (data/worker_inputs_<area>.json).
# What goes, as maps/<area>/ in the inbox, laid out like the project (paths from its root):
#   data/raw/<area>/, data/derived/<area>/, output/<area>/ (without context/stored, the stored layers' own files)
#   data/outlines/<area>.* and <area>_*
#   data/raw/_national/: the NHD and WBD files of the area's HU4 units, and every national file this build downloaded
#     (the Mac downloads any other one it lacks, as every build does)
#   data/{base,mid,late,checks}_<area>.log, data/worker_<area>.json, audit/tables/build_<area>/
#   MANIFEST.json, sent last: the commit, the branch, the build record, every file's size and sha256, and the sha256
#     of the inputs no step downloads (tools/worker/inputs.txt) as the build found them, for receive_map.sh's check
# The files are staged as hard links in ~/fishing-outbox/maps/<area>/ (no space used) and sent in one rsync, which
# deletes what an earlier push left there (the old MANIFEST.json included, so a half-arrived push never verifies).
# The Mac's rsync is openrsync: protocol 29, and only options it has (-r -l -t --delete -R).
#   env PUSH_SSH (default ssh), RSYNC (default rsync), ALLOW_FAILED=1, PUSH_STORED=1
#   env PUSH_LEAN=1: only what the Mac's checks and the publish read, for a map the Mac has and only republishes: leaves
#     out data/raw/<area>'s download cache (netcache) and the HU4 files (receive_map.sh stops if the Mac lacks one).
#     The publish gate must take the map here before anything is sent. The manifest says lean; its data/ is not whole, so it is never promoted into the project (2026-12-24)
set -u
WORKER_ENV=${WORKER_ENV:-$HOME/.config/fishing/worker.env}     # another checkout beside a running build: its own settings file
[[ -f $WORKER_ENV ]] && source $WORKER_ENV
R=${0:a:h:h:h}
PY=$R/.venv/bin/python
SSH=${PUSH_SSH:-ssh}
RS=${RSYNC:-rsync}
OUTBOX=~/fishing-outbox
B=${WORKER_BRANCH:-main}
host=${1:-}; area=${2:-}
[[ -n $host && -n $area && $# == 2 ]] || { sed -n '2,9p' ${0:a}; exit 2; }
[[ $area =~ '^[a-z0-9_]+$' ]] || { echo "STOP: an area is a name like feather_yuba"; exit 2; }
[[ $area == adk_* ]] && { echo "STOP: the Adirondack maps are archived"; exit 2; }
cd $R || exit 1

# ---- this side's checks
fail=()
head=$(git rev-parse HEAD)
[[ -z $(git status --porcelain --untracked-files=no -- scripts tools audit tests requirements.txt) ]] || fail+=("local changes here")
git fetch -q origin "${B}:refs/remotes/origin/${B}" 2>/dev/null || echo "NOTE: could not reach GitHub; comparing with the last origin/$B seen"
[[ $head == $(git rev-parse origin/$B 2>/dev/null) ]] || fail+=("the code here (${head[1,9]}) is not origin/$B's")
(( $(pgrep -f "(run_area|run_base|run_mid|run_late)\.sh.* $area( |\$)" | wc -l) == 0 )) || fail+=("$area is still building here")
j=data/worker_$area.json
if [[ ! -f $j ]]; then
  fail+=("no $j: $area was not built with build_map.sh")
else
  st=$($PY -c "import json, sys; d = json.load(open(sys.argv[1])); print(d['state'], d.get('exit', ''), d['commit']); [print(l) for l in d.get('summary', [])]" $j)
  echo "build: ${${(f)st}[1]}"; print -l -- ${${(f)st}[2,-1]} | sed 's/^/  /'
  read -r bstate bexit bcommit <<< "${${(f)st}[1]}"
  # the build's commit, or one before the code here (a later frozen branch that only adds fixes, 2026-12-17: every switch
  # mid-run had made each finished map unsendable); the manifest names the build's own commit, which receive_map.sh
  # checks out as the code that made the data (EXPECT)
  if [[ $bcommit != $head ]]; then
    if git merge-base --is-ancestor $bcommit $head 2>/dev/null; then
      echo "  (the build ran on ${bcommit[1,9]}, an earlier commit of the code here ${head[1,9]}; the manifest names ${bcommit[1,9]})"
    else
      fail+=("the build ran on ${bcommit[1,9]}, which is not in the history of the code here (${head[1,9]})")
    fi
  fi
  if [[ $bstate == running ]]; then fail+=("the build has not ended")
  elif [[ $bexit != 0 ]]; then
    if [[ -n ${ALLOW_FAILED:-} ]] && grep -q '^steps: OK' <<< "$st"; then echo "  (its check failed; ALLOW_FAILED=1 takes it)"
    else fail+=("the build ended with exit $bexit (ALLOW_FAILED=1 takes one whose steps ran and whose check failed)"); fi
  fi
fi
for t_ in data/raw/$area data/derived/$area output/$area; do [[ -d $t_ ]] || fail+=("no $t_ here"); done
# the inputs no step downloads (inputs.txt): their sha256 when the build started (build_map.sh), unchanged since
if [[ ! -f data/worker_inputs_$area.json ]]; then
  fail+=("no data/worker_inputs_$area.json: built without the inputs' checksums (an older build_map.sh); build again")
else
  ichk=$(mkdir -p $OUTBOX && $PY tools/worker/inputs.py hash tools/worker/inputs.txt $area > ${OUTBOX}/inputs_now_$area.json &&
         $PY tools/worker/inputs.py compare data/worker_inputs_$area.json ${OUTBOX}/inputs_now_$area.json "at the build's start" now tools/worker/inputs.txt)
  [[ $? == 0 ]] || fail+=("the inputs changed while it built: ${${(f)ichk}[1]}")
  rm -f ${OUTBOX}/inputs_now_$area.json
fi
# a lean push is for the publish, so the publish gate (scripts/build_stamp.py) must take the map here first: the Mac
# refused or_cascades after a 35-minute send and 19 minutes of checks, because its stored layers had been read after
# 11e_coverage and the rebuild began at 06_map (2026-12-24)
if [[ -n ${PUSH_LEAN:-} && -d output/$area ]]; then
  gate=$(ls output/$area | sed "s|^|docs/$area/|" | (cd scripts && $PY build_stamp.py gate) 2>&1) || { fail+=("the publish gate refuses this map:"); fail+=(${${(f)gate}:#note:*}); }
fi
(( ${#fail} )) && { print -l -- "STOP, nothing sent:" ${fail/#/  - }; exit 1; }

# ---- stage (hard links) and write the manifest
S=$OUTBOX/maps/$area
rm -rf $S && mkdir -p $S || exit 1
$PY - $R $S $area $j "$B" <<'PY' || { echo "FAILED: staging"; exit 1; }
import glob, hashlib, json, os, shutil, sys, time
root, stage, area, rec_path, branch = sys.argv[1:]
rec = json.load(open(rec_path))
def put(rel):
    # realpath: a link (a worktree's data/*.log point at the main checkout's) goes as the file it points at. Linked as
    # it is, the Mac got a link to a path it does not have (2026-12-24)
    src, dst = os.path.realpath(os.path.join(root, rel)), os.path.join(stage, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
trees = [f"data/raw/{area}", f"data/derived/{area}", f"output/{area}", f"audit/tables/build_{area}"]
# the stored layers' own files (11g_stored: up to 13 GB a map, published nowhere, read by no map step) stay on this
# machine; their tables (stored_reach.csv.gz, stored_manifest.csv) go with the map. PUSH_STORED=1 sends them too
# (2026-12-24: Oregon Cascades' 13.3 GB with its 7 GB map would have filled the Mac's disk)
stored = os.path.join(root, f"output/{area}/context/stored")
lean = bool(os.environ.get("PUSH_LEAN"))
left, left_raw = 0, 0
raw = os.path.join(root, f"data/raw/{area}", "")
def leave(d, f):
    """a file of data/raw/<area> that stays here: the stored layers' downloads (netcache/stored-*, 9.1 GB on
    or_cascades, read by 11g_stored alone); in a lean push the whole download cache. The rasters always go: popup_checks
    reads the elevation and canopy ones, and skips without a word where they are missing"""
    if not os.path.join(d, "").startswith(raw):
        return False
    return os.path.basename(d) == "netcache" and (lean or (f.startswith("stored-") and not os.environ.get("PUSH_STORED")))
for t in trees:
    for d, ds, fs in os.walk(os.path.join(root, t)):
        ds[:] = [x for x in ds if x != "__pycache__"]
        if not os.environ.get("PUSH_STORED") and os.path.join(d, "").startswith(os.path.join(stored, "")):
            left += sum(os.path.getsize(os.path.join(d, f)) for f in fs)
            continue
        os.makedirs(os.path.join(stage, os.path.relpath(d, root)), exist_ok=True)     # empty folders too
        for f in fs:
            if leave(d, f):
                left_raw += os.path.getsize(os.path.join(d, f)); continue
            put(os.path.relpath(os.path.join(d, f), root))
for p in sorted(glob.glob(f"{root}/data/outlines/{area}.*") + glob.glob(f"{root}/data/outlines/{area}_*")):
    put(os.path.relpath(p, root))
for f in ("base", "mid", "late", "checks"):
    if os.path.exists(f"{root}/data/{f}_{area}.log"):
        put(f"data/{f}_{area}.log")
put(f"data/worker_{area}.json")
# the national files: the area's HU4 units' NHD and WBD files, and those this build downloaded (written after it
# started: st_mtime, which no download step sets back; not st_ctime, which the hard links below move on)
nat = f"{root}/data/raw/_national"
hu4s = set()
try:
    w = json.load(open(f"{root}/data/derived/{area}/_shared/area.json"))
    hu4s = {h for r in w.get("ranges", {}).values() for h in r.get("hu4", ())}
except FileNotFoundError:
    pass
t0 = rec.get("started_epoch") or time.mktime(time.strptime(rec["started"], "%Y-%m-%d %H:%M:%S"))
national = set()
for d, ds, fs in os.walk(nat):
    ds[:] = [x for x in ds if x != "__pycache__"]
    for f in fs:
        p = os.path.join(d, f)
        mine = any(f.startswith(f"NHD_H_{h}_HU4_GPKG.") or f.startswith(f"hu4_{h}") for h in hu4s)
        if (mine and not lean) or os.stat(p).st_mtime >= t0:
            national.add(os.path.relpath(p, root))
for rel in sorted(national):
    put(rel)
files = {}
for d, ds, fs in os.walk(stage):
    for f in fs:
        p = os.path.join(d, f)
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
        files[os.path.relpath(p, stage)] = [os.path.getsize(p), h.hexdigest()]
inputs = json.load(open(f"{root}/data/worker_inputs_{area}.json"))     # sha256 of the inputs no step downloads
man = dict(area=area, commit=rec["commit"], branch=branch, host=os.uname().nodename,
           made=time.strftime("%Y-%m-%d %H:%M:%S"), record=rec, hu4=sorted(hu4s), inputs=inputs, lean=lean,
           files=dict(sorted(files.items())))
with open(os.path.join(os.path.dirname(os.path.dirname(stage)), f"MANIFEST_{area}.json"), "w") as f:
    json.dump(man, f, indent=0)
gb = sum(v[0] for v in files.values()) / 1e9
print(f"staged: {len(files)} files, {gb:.2f} GB ({len(national)} national: {', '.join(sorted(os.path.basename(n) for n in national)[:8])}"
      + (" ..." if len(national) > 8 else "") + ")")
if left:
    print(f"  left here: output/{area}/context/stored, {left / 1e9:.2f} GB of stored-layer files (PUSH_STORED=1 sends them)")
if left_raw:
    print(f"  left here: {left_raw / 1e9:.2f} GB of data/raw/{area} ({'lean push: its download cache' if lean else 'the stored layers downloads'})")
PY

# ---- send: the files (deleting what an earlier push left, the old manifest too), then the manifest
echo "sending to ${host}:maps/${area}/ (the Mac's inbox)"
n=$(cd $OUTBOX && $RS -rlt --delete -R --protocol=29 -e "$SSH" --out-format=%n ./maps/$area/ ${host}:) ||
  { echo "FAILED: rsync of the files (nothing is verified on the Mac until MANIFEST.json arrives)"; exit 1; }
echo "  $(print -r -- "$n" | grep -v '/$' | grep -c .) file(s) sent (the rest were there already)"
$RS -t --protocol=29 -e "$SSH" $OUTBOX/MANIFEST_$area.json ${host}:maps/${area}/MANIFEST.json ||
  { echo "FAILED: rsync of MANIFEST.json"; exit 1; }
echo "  MANIFEST.json sent"
cat <<EOF

sent: $area as built here (${head[1,9]}, $B) is in the Mac's inbox, maps/$area/.
Next, on the Mac (the overview session):
  zsh /Users/mac/Fishing/tools/worker/receive_map.sh $area <scratch clone root>
EOF
