#!/bin/zsh
# Take a map the laptop sent (tools/worker/push_map.sh, into the inbox) into a scratch clone root on the Mac, for
# promote.py's map mode (2026-12-01). The overview session runs it.
#   zsh /Users/mac/Fishing/tools/worker/receive_map.sh <area> <clone root>
# It refuses, changing nothing, unless the inbox's maps/<area>/ verifies:
#   - MANIFEST.json is there, for <area>;
#   - its commit is the Mac's main (EXPECT: another commit or ref, e.g. origin/worker-setup in a branch test);
#   - its build record ended with exit 0 (ALLOW_FAILED=1 takes one whose steps ran and whose check failed);
#   - every file it lists is there with its size and sha256, and nothing else is (a push still arriving, or one that
#     broke off, fails here);
#   - no rsync is receiving right now.
# The clone root: when it doesn't exist, made with scripts/baseline.sh clone from the newest pub_* baseline (BASELINE
# names another); when it does, it must be a scratch root (its own scripts/, data/, output/, outside the project) with
# nothing building in it. Its scripts/ become the manifest commit's tree (the code that made the data).
# Then the files move in (renames: instant, no space):
#   data/raw/<area>/, data/derived/<area>/, output/<area>/      in place of the clone's (whole trees)
#   data/outlines/<area>.* and <area>_*                         over the clone's
#   data/raw/_national/ files                                   only those the clone lacks; one that differs is listed and
#                                                               the clone's stays
#   the logs and data/worker_<area>.json -> data/; audit/tables/build_<area>/ and MANIFEST.json -> worker_checks/
# The three trees are checked once more against the manifest (sizes) after the move; then the inbox's maps/<area>/ is
# removed (what is left there: national files the clone already had). Last, the run_promote.sh map line. Mac only.
#   env INBOX (default /Users/mac/fishing-inbox), EXPECT, BASELINE, ALLOW_FAILED=1
set -u
source ${0:a:h:h:h}/scripts/oscompat.sh       # os_cwd; FISHING_ROOT (/Users/mac/Fishing on the Mac)
P=$FISHING_ROOT
PY=$P/.venv/bin/python
INBOX=${INBOX:-/Users/mac/fishing-inbox}
area=${1:-}; dest=${2:+${2:A}}
[[ -n $area && -n $dest && $# == 2 ]] || { sed -n '2,8p' ${0:a}; exit 2; }
[[ $area =~ '^[a-z0-9_]+$' ]] || { echo "STOP: an area is a name like feather_yuba"; exit 2; }
[[ $area == adk_* ]] && { echo "STOP: the Adirondack maps are archived"; exit 2; }
# (local/: the git-ignored folder of the project's own working roots, 2026-12-17, the user's "everything in the Fishing folder")
[[ ($dest == $P || $dest == $P/*) && $dest != $P/local/* ]] && { echo "STOP: $dest is inside the project; use a scratch clone root (under $P/local/ is fine)"; exit 2; }
[[ $dest != *' '* ]] || { echo "STOP: a clone root without spaces, please"; exit 2; }
src=$INBOX/maps/$area
[[ -d $src ]] || { echo "STOP: nothing in the inbox for $area ($src)"; exit 1; }
# a push arriving now may be another map's (push_map.sh sends MANIFEST.json last, and every file below is checked against
# it by size and sha256, so a push of this map still arriving fails there); a manifest written in the last minute waits
if pgrep -f "rsync --server .*$INBOX" > /dev/null; then
  [[ -f $src/MANIFEST.json && -n $(find $src/MANIFEST.json -mmin +1) ]] ||
    { echo "STOP: an rsync is receiving into the inbox now and $area's manifest isn't there (or is under a minute old): try again when it ends"; exit 1; }
  echo "note: a push is arriving (another map's); $area's manifest is there, so its files are checked as usual"
fi
want=$(git -C $P rev-parse --verify "${EXPECT:-main}^{commit}") || exit 1

# ---- verify the inbox against its manifest
echo "verifying $src"
$PY - $src $area $want "${ALLOW_FAILED:-}" <<'PY' || { echo "STOP: the inbox's $area does not verify; nothing was changed"; exit 1; }
import hashlib, json, os, sys
src, area, want, allow = sys.argv[1:]
fail = []
try:
    man = json.load(open(os.path.join(src, "MANIFEST.json")))
except (OSError, ValueError) as e:
    sys.exit(f"  FAIL no readable MANIFEST.json ({e}): a push not finished, or broken off")
rec = man.get("record", {})
print(f"  manifest: {man.get('area')} from {man.get('host')}, made {man.get('made')}, commit {man.get('commit', '')[:9]} "
      f"({man.get('branch')}), build {rec.get('state')} exit {rec.get('exit')}")
for l in rec.get("summary", []):
    print(f"    {l}")
if man.get("area") != area:
    fail.append(f"the manifest is for {man.get('area')}, not {area}")
if man.get("commit") != want:
    fail.append(f"its commit {man.get('commit', '')[:9]} is not the Mac's {want[:9]} (EXPECT names another)")
if rec.get("state") != "done" or rec.get("exit") != 0:
    if allow and rec.get("state") == "failed" and any(l.startswith("steps: OK") for l in rec.get("summary", [])):
        print("  (its check failed; ALLOW_FAILED=1 takes it)")
    else:
        fail.append(f"the build ended {rec.get('state')} with exit {rec.get('exit')} (ALLOW_FAILED=1 takes one whose steps ran)")
files = man.get("files", {})
have = set()
for d, ds, fs in os.walk(src):
    for f in fs:
        rel = os.path.relpath(os.path.join(d, f), src)
        if rel != "MANIFEST.json" and f != ".DS_Store":
            have.add(rel)
missing, extra = sorted(set(files) - have), sorted(have - set(files))
bad = []
for rel in sorted(set(files) & have):
    size, sha = files[rel]
    p = os.path.join(src, rel)
    if os.path.getsize(p) != size:
        bad.append(rel); continue
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    if h.hexdigest() != sha:
        bad.append(rel)
for what, rows in (("missing", missing), ("not in the manifest", extra), ("size or sha256 differs", bad)):
    if rows:
        fail.append(f"{len(rows)} file(s) {what}: {', '.join(rows[:5])}" + (" ..." if len(rows) > 5 else ""))
for t in (f"data/raw/{area}", f"data/derived/{area}", f"output/{area}"):
    if not any(r.startswith(t + "/") for r in files):
        fail.append(f"no {t} in the push")
for m in fail:
    print(f"  FAIL {m}")
if fail:
    sys.exit(1)
print(f"  ok: {len(files)} files, {sum(v[0] for v in files.values()) / 1e9:.2f} GB, every size and sha256 as listed")
PY

# ---- the clone root
if [[ ! -e $dest ]]; then
  base=${BASELINE:-}
  if [[ -z $base ]]; then
    b=($P/baselines/pub_*/BASELINE.txt(N.om)); (( ${#b} )) || { echo "STOP: no pub_* baseline (set BASELINE)"; exit 1; }
    base=${b[1]:h:t}
  fi
  echo "making $dest from baseline $base"
  zsh $P/scripts/baseline.sh clone $base $dest > /dev/null || { echo "STOP: baseline.sh clone $base failed"; exit 1; }
fi
for d in scripts data output; do
  [[ -d $dest/$d && ! -L $dest/$d ]] || { echo "STOP: $dest/$d is missing or a link (not a scratch clone root)"; exit 1; }
done
for p in $(pgrep -f 'run_[a-z_]+\.sh|[0-9][0-9][a-z]?_[a-z_]+\.py'); do
  [[ $(os_cwd $p) == $dest/scripts ]] && { echo "STOP: a build runs in $dest (pid $p)"; exit 1; }
done
t=$(os_mktemp_d receive_map)
git -C $P archive $want scripts | tar -x -C $t && rsync -a --delete --exclude __pycache__ $t/scripts/ $dest/scripts/ ||
  { rm -rf $t; echo "FAILED: setting $dest/scripts to ${want[1,9]}"; exit 1; }
rm -rf $t
echo "clone scripts/ = ${want[1,9]}"

# ---- move in
mkdir -p $dest/data/raw $dest/data/derived $dest/data/outlines $dest/data/raw/_national $dest/worker_checks
for t_ in data/raw/$area data/derived/$area output/$area; do
  rm -rf $dest/$t_ && mkdir -p ${dest}/${t_:h} && mv $src/$t_ $dest/$t_ || { echo "FAILED: moving $t_ in"; exit 1; }
done
for f in $src/data/outlines/*(N.); do mv -f $f $dest/data/outlines/; done
nat_new=0; nat_same=0; nat_diff=()
if [[ -d $src/data/raw/_national ]]; then
  for f in $src/data/raw/_national/**/*(N.); do
    rel=${f#$src/data/raw/_national/}; q=$dest/data/raw/_national/$rel
    if [[ ! -e $q ]]; then mkdir -p ${q:h} && mv $f $q && (( nat_new++ ))
    elif [[ $(stat -f %z $f) == $(stat -f %z $q) ]]; then (( nat_same++ ))
    else nat_diff+=$rel; fi
  done
fi
for f in $src/data/*_$area.log(N.) $src/data/worker_$area.json(N.); do mv -f $f $dest/data/; done
if [[ -d $src/audit/tables/build_$area ]]; then
  rm -rf $dest/worker_checks/build_$area && mv $src/audit/tables/build_$area $dest/worker_checks/build_$area
fi
mv -f $src/MANIFEST.json $dest/worker_checks/MANIFEST_$area.json
echo "moved in: the three trees, outlines, logs and build check; national files: $nat_new new, $nat_same the clone had"
(( ${#nat_diff} )) && echo "  note: ${#nat_diff} national file(s) differ in size from the clone's, which stay: ${(j:, :)nat_diff[1,6]}"

# ---- check the moved trees once more (sizes), then clear the inbox
$PY - "$dest" "$area" <<'PY' || { echo "FAILED: the moved files don't match the manifest; see above"; exit 1; }
import json, os, sys
dest, area = sys.argv[1:]
man = json.load(open(f"{dest}/worker_checks/MANIFEST_{area}.json"))
trees = (f"data/raw/{area}/", f"data/derived/{area}/", f"output/{area}/")
listed = {r: v[0] for r, v in man["files"].items() if r.startswith(trees)}
have = {}
for t in trees:
    for d, ds, fs in os.walk(os.path.join(dest, t)):
        for f in fs:
            p = os.path.join(d, f)
            have[os.path.relpath(p, dest)] = os.path.getsize(p)
if have != listed:
    sys.exit(f"  {len(set(listed) ^ set(have))} file(s) differ between the trees and the manifest")
print(f"checked: the three trees hold exactly the manifest's {len(listed)} files")
PY
# rsync to the Mac keeps whole seconds; build_stamp.py's gate matches each map file to the run that wrote it by its time
# to the nanosecond, so the times the laptop's stamp names are put back (size and second must match: 2026-12-18)
$PY $P/tools/worker/restore_mtimes.py $dest $area || { echo "FAILED: restoring the files' build times"; exit 1; }
rm -rf $src      # what stayed there: national files the clone already had (the laptop keeps its copies)
cat <<EOF

ready: $dest holds $area as built on the laptop (${want[1,9]}). Its build check: $dest/worker_checks/build_$area/PREHANDOFF.md
Next:
  zsh $P/scripts/run_promote.sh map $dest $area --label worker_${area}_$(date +%m%d) --from 02f_known_falls --dry-run
then the same without --dry-run, then the rebuild from 02f_known_falls (promote.py's map mode takes data/ only).
EOF
