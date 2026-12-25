#!/bin/zsh
# One batch: rebuild, the site pages, every check, and the gate rows in one table (the overview session's; 2026-12-01,
# replacing the per-batch stream*.sh and check_*.sh copies in its notes folder).
#   zsh tools/overview/batch.sh <from-step> [map ...]      default: every active map (config.py's AREAS, areas.py)
#   zsh tools/overview/batch.sh checks [map ...]           the checks alone, on what is built now
# 1. Rebuild: the maps from <from-step> (`python build_stamp.py steps` lists them) in up to two streams side by side,
#    each a driver of its own (audit/tables/<label>/stream_<A|B>.sh, its log beside it) that takes one build slot
#    (scripts/buildslot.sh) and runs run_area.sh map after map (CHECKS=0: the checks come at the end, once). The maps
#    are weighed by their last build's step times from <from-step> on (build_stamp.json; else by map3d_data.js's size):
#    the biggest leads stream A, and each next one goes to the lighter stream, so the biggest builds alone whenever it
#    takes as long as the others together.
# 2. One minute after the start, buildslot.log must show each stream taking a slot; if one hasn't, a loud warning with
#    who holds the slots and who waits (2026-12-01: a batch sat 7 h unstarted), repeated every 15 minutes while it waits.
#    A batch started inside a held slot (buildslot.sh run, BUILDSLOT_HELD) runs both streams in that slot.
# 3. 13_overview.py and 14_portable.py.
# 4. The checks, against the live maps as frozen at the last publish (OLD, default <baselines>/<newest pub_*>/output):
#    tiles_check, drawn lines gone/new, fish-score moves, flow-class moves, lake outlets, fish_moves (place-matched drier
#    pieces and fish 10+ down), the lidar share of 05e and 05f against the live map's (lidarshare.py), the standing audit tables (audit/scripts/run_all.sh, which also writes the status the
#    publish gate reads), the tile files' size, and the USGS and FCC keys on the built site (counts only: the keys are
#    never printed). Then one table of gate rows: FAIL (must be fixed), JUDGE (moves to reason about, one by one, in the
#    moves table), ok. Exit 1 when a row FAILs.
# Everything goes to audit/tables/<label>/ (batch.log, the streams' scripts and logs, each check's full output).
#   env ROOT        where the maps are built (default: the project this file is in); a scratch root (baseline.sh
#                   clone) builds there, by its own drivers, under scratch slots
#       LABEL       the audit label (default batch_<yyyymmdd_hhmm>)
#       OLD         the maps to compare with (a folder of <map>/map3d_data.js, plain or .gz, or the live site: sitefile.py)
#       BASELINES   where the pub_* baselines are (default <project>/baselines)
set -u
T=${0:a:h:h:h}; S=${0:a:h}; PY=$T/.venv/bin/python
source $T/scripts/oscompat.sh     # os_cwd; OS_TMP (/private/tmp on the Mac, /tmp on Linux)
ROOT=${ROOT:-$T}; ROOT=${ROOT:a}
(( $# >= 1 )) || { sed -n '2,6p' $0; exit 2; }
from=$1; shift
[[ -d $ROOT/scripts && -d $ROOT/output ]] || { echo "STOP: $ROOT has no scripts/ and output/"; exit 2; }
ACTIVE=($($PY $S/areas.py $ROOT)) || exit 2
maps=(${@:-$ACTIVE})
$PY $S/areas.py --check $ROOT $maps || exit 2
if [[ $from != checks ]]; then
  STEPS=($(cd $ROOT/scripts && ../.venv/bin/python build_stamp.py steps)) || exit 2
  (( ${STEPS[(Ie)$from]} )) || { echo "STOP: no step $from; the steps, in order: $STEPS"; exit 2; }
fi
LABEL=${LABEL:-batch_$(date +%Y%m%d_%H%M)}
[[ $LABEL =~ '^[A-Za-z0-9_.-]+$' ]] || { echo "STOP: a label is letters, digits, . _ -"; exit 2; }
OUT=$T/audit/tables/$LABEL
[[ -e $OUT/batch.log && $from != checks ]] && { echo "STOP: $OUT exists (a batch with this label ran): pick another LABEL"; exit 2; }
mkdir -p $OUT || exit 1
BASELINES=${BASELINES:-$T/baselines}
if [[ -z ${OLD:-} ]]; then
  newest=($BASELINES/pub_*/BASELINE.txt(N.om))
  (( ${#newest} )) || { echo "STOP: no pub_* baseline in $BASELINES (set OLD)"; exit 2; }
  OLD=${newest[1]:h}/output
fi
OLD=${OLD:a}
[[ -d $OLD ]] || { echo "STOP: no maps folder $OLD"; exit 2; }
SLOTDIR=${BUILDSLOT_DIR:-$OS_TMP/fishing-build-slots}
exec > >(tee -a $OUT/batch.log) 2>&1
echo "== batch $LABEL $(date '+%Y-%m-%d %H:%M:%S'): ${from} on ${#maps} map(s): $maps"
c=$(git -C $T log --oneline -1 2>/dev/null | cut -c1-100); echo "   code ${c:-(the tools' folder is not a git work tree)}"
[[ $ROOT != $T ]] && echo "   build root $ROOT ($( [[ -f $ROOT/BASELINE.txt ]] && head -1 $ROOT/BASELINE.txt || echo 'no BASELINE.txt'))"
echo "   compared with $OLD ($(head -1 ${OLD:h}/BASELINE.txt 2>/dev/null || echo 'no BASELINE.txt'))"

rows=()     # check, result, numbers: joined by \x1f (numbers hold "|")
row() { rows+=("$1"$'\x1f'"$2"$'\x1f'"$3"); }
fails=0

# ---- 1-3. the build
if [[ $from != checks ]]; then
  for p in $(pgrep -f 'run_(area|base|mid|late|rebuild_a)\.sh|[0-9][0-9][a-z]?_[a-z_]+\.py'); do
    [[ $(os_cwd $p) == $ROOT/scripts ]] &&
      { echo "STOP: a build already runs in $ROOT (pid $p: $(ps -o command= -p $p | cut -c1-100))"; exit 1; }
  done
  plan=("${(@f)$(STEPS="$STEPS" $PY - $ROOT $from $maps <<'PY'
import json, os, sys
root, frm, *maps = sys.argv[1:]
steps = os.environ["STEPS"].split()
i0 = steps.index(frm)
if "11g_soils" in steps and steps.index("11g_soils") < i0 and frm != "11g_stored":     # run_late.sh leaves the stored
    steps = [s for s in steps if s != "11g_stored"]                                    # layers alone in such a build
    i0 = steps.index(frm)
w = {}
for m in maps:          # the last build's step times from frm on (each step and box's latest run)
    s = 0.0
    try:
        for r in json.load(open(f"{root}/output/{m}/build_stamp.json"))["runs"].values():
            if r.get("step") in steps and steps.index(r["step"]) >= i0 and r.get("started") is not None and r.get("ended"):
                s += max(0.0, r["ended"] - r["started"])
    except (OSError, ValueError, KeyError):
        pass
    w[m] = s
unit = "min"
if not all(w.values()):    # a map without stamps: weigh them all by their map data's size instead
    unit = "MB"
    w = {m: os.path.getsize(f"{root}/output/{m}/map3d_data.js") if os.path.exists(f"{root}/output/{m}/map3d_data.js")
         else 0 for m in maps}
A, B, ta, tb = [], [], 0.0, 0.0
for m in sorted(maps, key=lambda m: -w[m]):
    if not A:
        A.append(m); ta += w[m]
    elif tb <= ta:
        B.append(m); tb += w[m]
    else:
        A.append(m); ta += w[m]
k = 60 if unit == "min" else 1e6
for name, ms, t in (("A", A, ta), ("B", B, tb)):
    if ms:
        print(f"{name}|{t / k:.0f} {unit}|{' '.join(ms)}|{', '.join(f'{m} {w[m] / k:.0f}' for m in ms)}")
PY
)}")
  touch $OUT/.start
  streams=(); pids=()
  for line in $plan; do
    parts=("${(@s:|:)line}"); k=$parts[1]; list=($=parts[3])
    echo "   stream $k: ${parts[4]} (${parts[2]} in the last build)"
    f=$OUT/stream_$k.sh
    cat > $f <<EOF
#!/bin/zsh
# $LABEL stream $k: $list from $from (written by tools/overview/batch.sh $(date '+%Y-%m-%d %H:%M'))
set -u
cd $ROOT/scripts || exit 1
source ./buildslot.sh
buildslot_acquire "$LABEL stream $k: $list from $from"
echo "== stream $k has its build slot \$(date +%H:%M:%S)"
for a in $list; do
  CHECKS=0 ./run_area.sh \$a $from || echo "FAILED \$a"
  echo "\$a done \$(date +%H:%M:%S)"
done
echo "stream $k end \$(date +%H:%M:%S)"
EOF
    zsh $f > $OUT/stream_$k.log 2>&1 &
    pids+=($!); streams+=($k)
    sleep 2
  done
  t0=$(date +%s)
  echo "   started $(date +%H:%M:%S): ${#streams} stream(s); logs $OUT/stream_*.log"

  slot_check() {   # 0 when every stream took a slot (or runs in the caller's held slot); else the loud warning, or
    local k late=()  # with "quiet" nothing

    if [[ -n ${BUILDSLOT_HELD:-} ]]; then
      [[ -L $BUILDSLOT_HELD ]] && { held=1; echo "   slot check: the streams run in the caller's slot ${BUILDSLOT_HELD:t} ($(readlink $BUILDSLOT_HELD | cut -d'|' -f5))"; return 0; }
      late=($streams)
    else
      for k in $streams; do
        grep -F ": $LABEL stream $k: " $SLOTDIR/buildslot.log 2>/dev/null | grep -q ' take slot\.' || late+=($k)
      done
    fi
    if (( ! ${#late} )); then
      echo "   slot check $(date +%H:%M:%S): every stream took a build slot: $(grep -F ": $LABEL stream " $SLOTDIR/buildslot.log | grep ' take slot\.' | sed -E 's/^[0-9-]+ ([0-9:]+) take (slot\.[0-9]): .* stream ([AB]): .*\(([a-z]+), .*/\3 \2 at \1 (\4)/' | paste -sd ';' -)"
      return 0
    fi
    [[ ${1:-} == quiet ]] && return 1
    warned=1
    print -r -- "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!"
    print -r -- "!! NOT STARTED $(date +%H:%M:%S): stream(s) ${late} of $LABEL have no build slot $(( $(date +%s) - t0 )) s after the start"
    for k in $late; do
      local i=${streams[(i)$k]}
      kill -0 $pids[$i] 2>/dev/null && print -r -- "!!   stream $k (pid $pids[$i]) is waiting" ||
        print -r -- "!!   stream $k (pid $pids[$i]) is GONE: $(tail -2 $OUT/stream_$k.log | tr '\n' ' ')"
    done
    zsh $ROOT/scripts/buildslot.sh status 2>&1 | sed 's/^/!!   /'
    print -r -- "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!"
    return 1
  }
  checked=0; started=0; last=0; warned=0; held=0   # the check at one minute, loud; then quietly every 10 s, loud every 15 min
  while true; do
    alive=0; for p in $pids; do kill -0 $p 2>/dev/null && alive=1; done
    el=$(( $(date +%s) - t0 ))
    if (( ! started && el >= 60 )); then
      if (( ! checked || el - last >= 900 )); then
        slot_check && started=1; checked=1; last=$el
      else
        slot_check quiet && started=1
      fi
    fi
    (( alive )) || break
    sleep 10
  done
  wait
  (( started )) || { slot_check && started=1; }
  if (( started && held )); then row "build slots" ok "the streams ran in the caller's slot (${BUILDSLOT_HELD:t})"
  elif (( started && ! warned )); then row "build slots" ok "each stream took one within a minute"
  elif (( started )); then row "build slots" ok "each stream took one, LATE: after the warning (batch.log)"
  else row "build slots" FAIL "a stream never took one (batch.log)"; fails=1; fi
  failed=($(grep -h '^FAILED ' $OUT/stream_*.log | awk '{print $2}'))
  grep -h -E '^(FAILED|[a-z_0-9]+ done)' $OUT/stream_*.log | sed 's/^/   /'
  echo "   build ended $(date +%H:%M:%S), $(( ($(date +%s) - t0 + 59) / 60 )) min"
  (( ${#failed} )) && { row "build" FAIL "failed: $failed (data/*_<map>.log)"; fails=1; } || row "build" ok "${#maps} map(s) from $from"
  old_maps=()       # from 06_map or before: each map redrawn; from a later step: something of each map rewritten
  if (( ${STEPS[(Ie)$from]} <= ${STEPS[(Ie)06_map]} )); then
    for m in $maps; do [[ $ROOT/output/$m/map3d_data.js -nt $OUT/.start ]] || old_maps+=($m); done; what="map3d_data.js"
  else
    for m in $maps; do [[ -n $(find $ROOT/output/$m -maxdepth 1 -type f -newer $OUT/.start | head -1) ]] || old_maps+=($m); done; what="output"
  fi
  (( ${#old_maps} )) && { row "every map rebuilt" FAIL "not rebuilt: $old_maps"; fails=1; } || row "every map rebuilt" ok "${#maps} map(s): $what newer than the start"
  for s in 13_overview 14_portable; do
    (cd $ROOT/scripts && ../.venv/bin/python $s.py > $OUT/$s.log 2>&1) && row $s ok "" ||
      { row $s FAIL "$OUT/$s.log: $(tail -1 $OUT/$s.log | cut -c1-80)"; fails=1; }
  done
else
  row "build" ok "none (checks only)"
fi

# ---- 4. the checks
echo "== checks $(date +%H:%M:%S) against $OLD"
cmp_maps=(); for m in $maps; do $PY $T/audit/scripts/sitefile.py has $OLD/$m && cmp_maps+=($m); done
(( ${#cmp_maps} < ${#maps} )) && echo "   no old map to compare with for: ${maps:|cmp_maps}"
A=$T/audit/scripts
ex() { export OLDDIR=$OLD NOWDIR=$ROOT/output; }
$PY $A/tiles_check.py $ROOT/output $maps > $OUT/tiles_check.txt 2>&1; r=$?
(( r == 0 )) && row "tiles_check" ok "$(grep -c ': ok;' $OUT/tiles_check.txt) map(s) ok" ||
  { row "tiles_check" FAIL "$(grep -v ': ok;' $OUT/tiles_check.txt | tail -1 | cut -c1-90)"; fails=1; }
if (( ${#cmp_maps} )); then
  (ex; $PY $A/gone_new.py - $cmp_maps > $OUT/gone_new.txt 2>&1)
  l=$(grep '^ALL' $OUT/gone_new.txt | sed 's/^ALL *//')
  [[ -z $l ]] && { row "lines gone / new" FAIL "gone_new.py: $(tail -1 $OUT/gone_new.txt | cut -c1-80)"; fails=1; } ||
    row "lines gone / new" $([[ $l == "gone 0 mi"*"new 0 mi"* ]] && echo ok || echo JUDGE) "$l"
  (ex; $PY $A/score_moves.py $cmp_maps > $OUT/score_moves.txt 2>&1)
  l=$(grep '^ALL' $OUT/score_moves.txt | sed 's/^ALL *//')
  [[ -z $l ]] && { row "fish-score moves" FAIL "score_moves.py: $(tail -1 $OUT/score_moves.txt | cut -c1-80)"; fails=1; } ||
    row "fish-score moves" $([[ $l == "down 10+: 0 mi"*"up 10+: 0 mi"*"under 60: 0 mi"*"60+: 0 mi" ]] && echo ok || echo JUDGE) "$l"
  (ex; $PY $S/flow_moves.py $cmp_maps > $OUT/flow_moves.txt 2>&1)
  l=$(grep '^ALL' $OUT/flow_moves.txt | sed 's/^ALL *//')
  [[ -z $l ]] && { row "flow-class moves" FAIL "flow_moves.py: $(tail -1 $OUT/flow_moves.txt | cut -c1-80)"; fails=1; } ||
    row "flow-class moves" $([[ $l == *"drier 0.00 mi" ]] && echo ok || echo JUDGE) "$l"
  (ex; cd $OUT && $PY $A/outlets.py $cmp_maps > $OUT/outlets.txt 2>&1)
  l=$(grep '^ALL' $OUT/outlets.txt | sed 's/^ALL *//' | tr -s ' ')
  [[ -z $l ]] && { row "lake outlets" FAIL "outlets.py: $(tail -1 $OUT/outlets.txt | cut -c1-80)"; fails=1; } ||
    row "lake outlets" $([[ $l == *"lost 0 | gained 0"* ]] && echo ok || echo JUDGE) "$l"
  (ex; $PY $S/fish_moves.py $cmp_maps > $OUT/fish_moves.csv 2> $OUT/fish_moves.err); r=$?
  if (( r )); then row "drier / fish 10+ down" FAIL "fish_moves.py: $(tail -1 $OUT/fish_moves.err | cut -c1-80)"; fails=1
  else
    l=$($PY -c "
import csv, sys
R = list(csv.DictReader(open(sys.argv[1])))
d = [r for r in R if r['kind'] == 'drier']; f = [r for r in R if r['kind'] != 'drier']
print(f\"{len(d)} drier ({sum(float(r['miles']) for r in d):.2f} mi), {len(f)} fish 10+ down ({sum(float(r['miles']) for r in f):.2f} mi)\")" $OUT/fish_moves.csv)
    row "drier / fish 10+ down" $([[ $l == "0 drier"*", 0 fish"* ]] && echo ok || echo JUDGE) "$l: fish_moves.csv"
  fi
else
  row "against the live maps" FAIL "no old maps in $OLD for $maps"; fails=1
fi
# the lidar share of each lidar-reading step (05e, 05f) against the live map's (scripts/lidarshare.py, 2026-12-10: a build
# on a machine whose lidar store lacks a map's tiles quietly fell back to 10 m data on five maps)
(cd $ROOT/scripts && ../.venv/bin/python lidarshare.py compare $ROOT/output $OLD $maps > $OUT/lidar_share.txt 2>&1)
l=$(grep '^ALL' $OUT/lidar_share.txt | sed 's/^ALL *//')
if [[ -z $l ]]; then row "lidar share" FAIL "lidarshare.py: $(tail -1 $OUT/lidar_share.txt | cut -c1-80)"; fails=1
else row "lidar share" ${l%% *} "${l#* }: lidar_share.txt"; [[ ${l%% *} == FAIL ]] && fails=1; fi
echo "   run_all.sh $(date +%H:%M:%S) (about 2 min a map)"
AUDIT_AREAS="$maps" zsh $A/run_all.sh $LABEL $ROOT/output $ROOT/output > $OUT/run_all.log 2>&1; r=$?
bad=($(grep -h '^FAILED' $OUT/run_all.log | awk '{print $2}'))
(( r == 0 && ! ${#bad} )) && row "standing audit (run_all)" ok "audit/tables/$LABEL; run_all_status.json for the publish gate" ||
  { row "standing audit (run_all)" FAIL "exit $r; failed: ${bad:-?} (run_all.log)"; fails=1; }
l=$($PY - $ROOT/output $OLD $maps <<'PY'
import os, struct, sys
now, old, *maps = sys.argv[1:]
def size(p):        # a file's plain size, also where the folder keeps it as .gz (the gzip trailer's length)
    if os.path.exists(p):
        return os.path.getsize(p)
    if os.path.exists(p + ".gz"):
        with open(p + ".gz", "rb") as f:
            f.seek(-4, 2)
            return struct.unpack("<I", f.read(4))[0]
    return 0
F = ("map.pmtiles", "detail.pmtiles", "map3d_core.js", "index.js")
n = sum(size(f"{now}/{m}/{f}") for m in maps for f in F); o = sum(size(f"{old}/{m}/{f}") for m in maps for f in F)
print(f"{n / 1e6:.0f} MB (old {o / 1e6:.0f} MB, {(n - o) / 1e6:+.1f})")
PY
)
row "tile files' size" ok "$l: map, detail, core, index"
l=$($PY -I - $ROOT/output <<'PY'
import glob, os, sys
vals = []
try:
    k = open(os.path.expanduser("~/.config/usgs/api_key")).read().strip()
    if len(k) >= 16:
        vals.append(("usgs key", k.encode()))
except OSError:
    pass
try:
    for line in open(os.path.expanduser("~/.config/fcc/bdc_api")):
        a, _, v = line.strip().partition("="); v = v.strip().strip("<>").strip()
        if a.strip().lower() in ("token", "username") and len(v) >= 6:
            vals.append(("fcc " + a.strip().lower(), v.encode()))
except OSError:
    pass
files = [f for f in glob.glob(f"{sys.argv[1]}/**/*", recursive=True) if os.path.isfile(f) and
         f.endswith((".js", ".html", ".json", ".csv", ".txt", ".webmanifest", ".pmtiles", ".gz"))]
hits = {n: 0 for n, _ in vals}
for f in files:
    t = open(f, "rb").read()
    for n, v in vals:
        if v in t:
            hits[n] += 1
print(("FAIL" if any(hits.values()) else "ok") + f"|{len(files)} files; files holding " +
      ", ".join(f"{n}: {c}" for n, c in hits.items()) if vals else "FAIL|no key files to look for")
PY
)
row "secrets on the build" ${l%%|*} "${l#*|}"; [[ ${l%%|*} == FAIL ]] && fails=1

# ---- the gate rows
echo
echo "== gate rows: $LABEL ($(date '+%Y-%m-%d %H:%M')); built in $ROOT; old maps $OLD; maps: $maps"
printf '%-26s %-6s %s\n' check result numbers
printf '%-26s %-6s %s\n' -------------------------- ------ ------------------------------------------------------------
for r in $rows; do
  parts=("${(@ps:\x1f:)r}")
  printf '%-26s %-6s %s\n' "$parts[1]" "$parts[2]" "$parts[3]"
done
echo "full outputs: $OUT"
(( fails )) && { echo "GATE: FAIL (a FAIL row above)"; exit 1; }
echo "GATE: no FAIL row; JUDGE rows need a reason each (moves table)"
