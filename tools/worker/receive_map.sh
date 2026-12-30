#!/bin/zsh
# Take a map the laptop sent (tools/worker/push_map.sh, into the inbox) into a scratch clone root on the Mac, for
# promote.py's map mode (2026-12-01). The overview session runs it.
#   zsh /Users/mac/Fishing/tools/worker/receive_map.sh <area> <clone root>
# It refuses, changing nothing, unless the inbox's maps/<area>/ verifies:
#   - MANIFEST.json is there, for <area>;
#   - its commit is the Mac's main (EXPECT: another commit or ref, e.g. origin/worker-setup in a branch test);
#   - its build record ended with exit 0 (ALLOW_FAILED=1 takes one whose steps ran and whose check failed);
#   - every file it lists is there with its size and sha256, and nothing else is (a push still arriving, or one that
#     broke off, fails here); only the laptop's own check logs may differ, with a note;
#   - no rsync is receiving right now.
#   - the inputs no build step downloads (tools/worker/inputs.txt at that commit; sync_inputs.sh copies them to the
#     laptop) were, when the laptop's build started, byte for byte the Mac's now: every file's sha256 (inputs.py; the
#     Mac's own are hashed here, cached by size and time in ~/.cache/fishing). A map built from other inputs is refused.
#     INPUTS_UNCHECKED=1 skips this, loudly, only for a push that carries no checksums (a build on a commit before them).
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
#   env INBOX (default /Users/mac/fishing-inbox), EXPECT, BASELINE, ALLOW_FAILED=1, INPUTS_UNCHECKED=1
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
lst=$(os_mktemp_d receive_inputs)/inputs.txt
git -C $P show ${want}:tools/worker/inputs.txt > $lst 2>/dev/null || : > $lst     # the list of the code that built it
git -C $P show ${want}:data/stored_layers.csv > ${lst:h}/stored_layers.csv 2>/dev/null ||   # and the drive files it names
  : > ${lst:h}/stored_layers.csv

# ---- verify the inbox against its manifest
echo "verifying $src"
$PY - $src $area $want "${ALLOW_FAILED:-}" $lst "${INPUTS_UNCHECKED:-}" ${0:a:h} <<'PY' || { rm -rf ${lst:h}; echo "STOP: the inbox's $area does not verify; nothing was changed"; exit 1; }
import hashlib, json, os, sys
src, area, want, allow, lst, unchecked, here = sys.argv[1:]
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
elif not any(l.startswith("steps: OK") for l in rec.get("summary", [])):     # stopped, yet exit 0 (2026-12-25)
    fail.append("the build's record says done, but it has no 'steps: OK' line: it was stopped before its last step")
files = man.get("files", {})
# a lean push (push_map.sh PUSH_LEAN=1) leaves the area's HU4 files to the Mac's own copies: they must be here
if man.get("lean"):
    nat = os.path.join(here, "..", "..", "data", "raw", "_national")
    gone = [h for h in man.get("hu4", []) if not os.path.exists(f"{nat}/NHD_H_{h}_HU4_GPKG.gpkg")]
    if gone or not man.get("hu4"):
        fail.append(f"a lean push, and the Mac lacks the NHD file of HU4 {', '.join(gone) or '(none named)'} (push without PUSH_LEAN)")
    print("  LEAN push: for the checks and the publish only; its data/ is not whole: never promote it into the project")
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
    if os.path.islink(p) or os.path.getsize(p) != size:     # a link points at the laptop's own path: not the file
        bad.append(rel); continue
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    if h.hexdigest() != sha:
        bad.append(rel)
# the laptop's own check logs (audit/tables/build_<area>/) are no part of the map: its checks may still write them while the
# push runs (lexington_va, 2026-12-30: 4 logs of 2,900 files refused the whole map). They are named, never a reason to
# refuse; every file of the map itself stays as strict as before.
logs = f"audit/tables/build_{area}/"
late = sorted(r for r in missing + extra + bad if r.startswith(logs))
missing, extra, bad = ([r for r in rows if not r.startswith(logs)] for rows in (missing, extra, bad))
if late:
    print(f"  note: {len(late)} of the laptop's check logs differ from the manifest (still written during the push; not refused): "
          f"{', '.join(r[len(logs):] for r in late[:5])}" + (" ..." if len(late) > 5 else ""))
for what, rows in (("missing", missing), ("not in the manifest", extra), ("size or sha256 differs", bad)):
    if rows:
        fail.append(f"{len(rows)} file(s) {what}: {', '.join(rows[:5])}" + (" ..." if len(rows) > 5 else ""))
for t in (f"data/raw/{area}", f"data/derived/{area}", f"output/{area}"):
    if not any(r.startswith(t + "/") for r in files):
        fail.append(f"no {t} in the push")
# the inputs no build step downloads: the laptop's, when its build started, against the Mac's now
listed = open(lst).read()
if "inputs" not in man or not listed.strip():
    why = "the push carries no input checksums" if "inputs" not in man else f"commit {want[:9]} has no tools/worker/inputs.txt"
    if unchecked:
        print(f"  NOTE INPUTS_UNCHECKED=1: {why}; this map's inputs were NOT compared with the Mac's")
    else:
        fail.append(f"{why}: its inputs can't be compared with the Mac's (INPUTS_UNCHECKED=1 takes it anyway)")
else:
    sys.path.insert(0, here)
    import inputs
    mac = inputs.hashes(listed, [area], open(os.path.join(os.path.dirname(lst), "stored_layers.csv")).read())
    skip = inputs.copy_only(listed, [area])     # histories the builds add to: shown, not refused
    # a saved drive file (a stored-layers row's {stored-files}) is read only by 11g_stored, and is on the Mac alone
    # (2026-12-23: the laptop never had one): never a reason to refuse. The Mac reads those layers itself afterwards
    # (11g_stored.py --saved --merge, the last lines of this script)
    stored_csv = open(os.path.join(os.path.dirname(lst), "stored_layers.csv")).read()
    drive = tuple(e[0] for e in inputs.entries(listed, [area], stored_csv) if e[1] == "drive")
    skip = tuple(skip) + drive
    diff = inputs.compare(man["inputs"], mac, "laptop", "Mac", skip=skip)
    grown = [k for k in set(man["inputs"]) | set(mac) if k.startswith(skip) and not k.startswith(drive) and man["inputs"].get(k, 0) != mac.get(k, 0)]
    if grown:
        print(f"  note: {len(grown)} file(s) of the histories the builds add to differ from the Mac's (copy-only; not refused)")
    if diff:
        fail.append(f"{len(diff)} input file(s) differ from the Mac's (sync_inputs.sh on the laptop, then build again):")
        fail += [f"    {d}" for d in diff[:8]] + ([f"    ... {len(diff) - 8} more"] if len(diff) > 8 else [])
    else:
        n = [v for v in mac.values() if v]
        print(f"  inputs: the laptop's equal the Mac's ({len(n)} files, {sum(v[0] for v in n) / 1e9:.2f} GB, sha256)")
for m in fail:
    print(f"  FAIL {m}")
if fail:
    sys.exit(1)
print(f"  ok: {len(files)} files, {sum(v[0] for v in files.values()) / 1e9:.2f} GB, every size and sha256 as listed")
PY

rm -rf ${lst:h}

# ---- the clone root
if [[ ! -e $dest ]]; then
  base=${BASELINE:-}
  if [[ -z $base ]]; then
    base=$(python3 $P/scripts/baselines.py $P/baselines) || { echo "STOP: no pub_* baseline (set BASELINE)"; exit 1; }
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
Where the laptop read the stored layers (11g_stored), the ones from files saved on the Mac's drive are not in them. With
the drive plugged in and the map in the project:
  cd $P/scripts && AREA=$area ../.venv/bin/python 11g_stored.py --saved --merge
EOF
