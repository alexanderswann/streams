#!/bin/zsh
# The one check of a build (the new-area plan's B9, 2026-11-23). It is the overview session's tools/prehandoff.sh (the
# user's speed-up 1), folded in here so that a hand-off, a build (scripts/run_area.sh) and a publish (the gate reads the
# status run_all.sh writes) run the same checks, with the golden places among them.
#   audit/scripts/check_build.sh <label> <build root> [<patch> ...]
#     <label>       a new name for the audit tables, e.g. brook_v1 or build_ne_ct
#     <build root>  the root that was built (scripts/ and output/): a scratch root, or the project itself
#     <patch> ...   a hand-off: the whole chain on top of BASE, in order, the session's own patch last. Without patches
#                   (a build) the build's scripts/ must be BASE's committed tree
#   env BASE     commit the chain applies on (default: main for a hand-off, the checked-out commit for a build); set it
#                to the commit the build was made on if main has moved since (the build's scripts/ are compared with
#                BASE + the chain)
#       LIVE     audit label of the live site to compare drainage with (default: the newest audit/tables/live_*)
#       OLDMAPS  the live maps (default: publish/streams-site/docs)
#       AREAS    the areas to check (default: config.py's AREAS, archived areas left out; run_area.sh gives its one)
#       QUICK=1  leave out the 17-minute run_all.sh (then no drainage comparison and no status for the publish gate)
# Hard checks (FAIL = not ready, exit 1):
#   the chain applies on BASE; every script compiles; no name is read that nothing binds; the build's scripts/ are
#   exactly the patched (or, without patches, the committed) tree; no golden place is broken (golden_check.py, when
#   it is in; it runs with QUICK=1 too).
# Judged checks (numbers for the overview and the user, against the live maps where an area has one): drawn lines gone
# and new, drainage at gauges and NHDPlus points, fish-score moves, lake outlets, the standing audit tables (run_all.sh,
# completeness included, which also writes run_all_status.json for the publish gate).
# A judged check that could not run is NOT RUN, loudly, never a quiet pass (2026-12-02: the notes-folder copy of this
# check read only a plain map3d_data.js, found none on the site, which keeps map3d_data.js.gz, and printed nothing): a
# comparison tool that exits non-zero or prints no summary line, an OLDMAPS that holds no map at all, or a map built
# here with no old map in OLDMAPS although a published baseline (baselines/pub_*) has one. Then exit 3 (no hard check
# failed, but the numbers are incomplete). A map with no old map anywhere (not in OLDMAPS, not in any baseline) is a
# first build: a new area's first publish or a test place (tests/new_areas.json); it is listed as such, not flagged
# (2026-12-02). Either folder may hold map3d_data.js plain or as .gz, and the live maps' are kept off the site
# (sitefile.py; 2026-12-25): on a machine without that folder (publish/site-data, on the Mac) a live map's comparison is
# NOT RUN, never taken for a first build.
# Output: audit/tables/<label>/PREHANDOFF.md (the summary a hand-off message carries).
set -u
T=${0:a:h:h:h}; PY=$T/.venv/bin/python; TOOLS=$T/audit/scripts
source $T/scripts/oscompat.sh     # os_mktemp_d, os_md5 (macOS and Linux)
label=${1:-}; root=${2:+${2:a}}; shift 2 2>/dev/null; patches=("$@")
[[ -n $label && -d ${root:-/nonexistent}/scripts && -d $root/output ]] ||
  { echo "usage: check_build.sh <label> <build root> [<patch> ...]"; exit 2; }
# a hand-off is checked on main; a build on the code checked out
BASE=${BASE:-$( (( ${#patches} )) && git -C $T rev-parse --short main || git -C $T rev-parse --short HEAD)}
LIVE=${LIVE:-$(for d in $T/audit/tables/live_*(N/om); do [[ -f $d/area_vs_gauges.csv ]] && { basename $d; break; }; done)}
OLDMAPS=${OLDMAPS:-$T/publish/streams-site/docs}
AREAS=${AREAS:-}
OUT=$T/audit/tables/$label; mkdir -p $OUT; R=$OUT/PREHANDOFF.md; : > $R
say() { print -r -- "$*" | tee -a $R; }
say "# Build check: $label ($(date '+%Y-%m-%d %H:%M'))"
say "base $BASE; build $root; live label ${LIVE:-none}; live maps $OLDMAPS${AREAS:+; areas $AREAS}"
fail=0
# 1. the chain applies on BASE (a hand-off), or the committed tree as it is (a build)
W=$(os_mktemp_d check_build); git -C $T archive $BASE | tar -x -C $W; git -C $W init -q 2>/dev/null
for p in $patches; do
  if git -C $W apply --check "${p:a}" 2>/dev/null && git -C $W apply "${p:a}"; then
    say "- applies: ${p:t} (md5 $(os_md5 "$p" | cut -c1-8))"
  else say "- FAIL: ${p:t} does not apply on base + the patches before it"; fail=1; break; fi
done
# 2. compiles, and no unbound names; 3. the build was made with exactly this code
if (( ! fail )); then
  (cd $W && $PY -m py_compile scripts/*.py 2>&1 | head -3) | grep . && { say "- FAIL: a script does not compile"; fail=1; } || say "- all scripts compile"
  u=$($PY $TOOLS/undef_names.py $W/scripts | tail -1); say "- $u"
  [[ $u == "0 "* ]] || { $PY $TOOLS/undef_names.py $W/scripts | head -5 | tee -a $R; fail=1; }
  g=$($PY $TOOLS/gdal_hosts_check.py $W/scripts | tail -1); say "- $g"
  [[ $g == "0 "* ]] || { $PY $TOOLS/gdal_hosts_check.py $W/scripts | head -5 | tee -a $R; fail=1; }
  d=$(diff -rq -x __pycache__ -x '*.pyc' $W/scripts $root/scripts | head -5)
  what=$( (( ${#patches} )) && echo "the patched tree" || echo "the committed tree ($BASE)")
  [[ -z $d ]] && say "- the build's scripts/ are exactly $what" ||
    { say "- FAIL: the build's scripts/ differ from $what:"; say "$d"; fail=1; }
fi
rm -rf $W
(( fail )) && { say ""; say "**FAIL** on a hard check: fix it before handing off or publishing."; exit 1; }
# 4. the standing audit tables (about 17 minutes for 12 maps), and the status the publish gate reads
if [[ -z ${QUICK:-} ]]; then
  AUDIT_AREAS="$AREAS" zsh $T/audit/scripts/run_all.sh $label $root/output $root/output > $OUT/run_all.log 2>&1 &&
    say "- standing checks done: audit/tables/$label (log run_all.log)" || say "- NOTE: run_all.sh exited non-zero, see $OUT/run_all.log"
  grep -h '^FAILED' $OUT/run_all.log 2>/dev/null | sed 's/^/  /' | tee -a $R
fi
# 5. the golden places: problems once fixed, each still fixed in this build (a hard check)
if [[ -f $TOOLS/golden_check.py ]]; then
  SITE_DIR=$root/output AUDIT_TABLES=$OUT AUDIT_BUILD_ROOT=$root $PY $TOOLS/golden_check.py ${=AREAS} > $OUT/golden_check.txt 2>&1
  g=$?
  say ""; say "## Golden places (golden_check.txt)"
  grep -E '^(BROKEN|NOT FOUND|NO MAP)|^golden places' $OUT/golden_check.txt | tee -a $R
  if (( g != 0 )) && ! grep -q '^golden places' $OUT/golden_check.txt; then
    say "- FAIL: golden_check.py did not run to its end:"; tail -3 $OUT/golden_check.txt | sed 's/^/    /' | tee -a $R; fail=1
  elif (( g != 0 )); then
    say "- FAIL: a golden place is broken (a fixed problem is back, or the row needs the change's new value in the same patch)"; fail=1
  fi
else
  say ""; say "- golden places: golden_check.py is not in this project yet"
fi
# 6. against the live maps (areas that have one; a new area has nothing to compare with)
notrun=()
gz() { [[ -f $1/map3d_data.js || -f $1/map3d_data.js.gz ]] || $PY $TOOLS/sitefile.py has $1; }   # sitefile.py: where it can be
active=($($PY -c "import sys; sys.path.insert(0, sys.argv[1]); import sitefile; print(' '.join(sitefile.areas(sys.argv[2], sys.argv[3])))" \
  $TOOLS $root/output $T 2>/dev/null))
cmp_areas=(); firsts=()
oldany=($OLDMAPS/*/map3d_data.js(N) $OLDMAPS/*/map3d_data.js.gz(N) $OLDMAPS/*/export_data.json.gz(N))     # none at all: OLDMAPS is the wrong folder
published() {   # published <area>: the newest published baseline that has a map of it (none: it was never published)
  local b; for b in $(python3 $T/scripts/baselines.py $T/baselines all); do gz $T/baselines/$b/output/$1 && { echo $b; return 0; }; done; return 1
}
for a in ${=AREAS:-$(ls $root/output)}; do
  if ! gz $root/output/$a; then
    [[ -n $AREAS ]] && notrun+=("$a: no map3d_data.js(.gz) in the build ($root/output/$a)")
  elif gz $OLDMAPS/$a; then
    cmp_areas+=$a
  elif [[ -z $AREAS ]] && ! (( ${active[(Ie)$a]} )); then
    :                                       # not an area here (an archived map left in a baseline clone): skipped
  elif (( ! ${#oldany} )); then
    notrun+=("$a: OLDMAPS holds no map at all ($OLDMAPS)")
  elif [[ -f $OLDMAPS/$a/export_data.json || -f $OLDMAPS/$a/export_data.json.gz ]]; then
    notrun+=("$a: published, but its data files are not on this machine (publish/site-data on the Mac: sitefile.py); compare there")
  elif b=$(published $a); then              # it was published, but OLDMAPS has no copy: the comparison can't run
    notrun+=("$a: no map3d_data.js(.gz) in OLDMAPS ($OLDMAPS/$a), though baseline $b has one")
  else
    firsts+=$a                              # no old map anywhere: a first build, nothing to compare with
  fi
done
judged() {   # judged <name> <file> <pattern of its summary line>: NOT RUN when the tool failed or printed no summary
  local rc=$1 name=$2 f=$3 pat=$4
  if (( rc != 0 )) || ! grep -qE "$pat" $f; then
    notrun+=("$name: $( (( rc )) && echo "exit $rc" || echo "no summary line"): $(grep -v '^\s*$' $f | tail -1 | cut -c1-140)")
    say "- **NOT RUN**: $name (${f:t})"
  fi
}
if (( ${#cmp_areas} )); then
  say ""; say "## Drawn lines, against the live maps (gone = nothing drawn within 40 m now)"
  OLDDIR=$OLDMAPS NOWDIR=$root/output $PY $TOOLS/gone_new.py - $cmp_areas > $OUT/gone_new.txt 2>&1
  judged $? "lines gone/new (gone_new.py)" $OUT/gone_new.txt '^ALL'
  grep -E '^[a-z_]+ +gone|^ALL' $OUT/gone_new.txt | tee -a $R
  if [[ -z ${QUICK:-} && -n $LIVE && -f $OUT/area_vs_gauges.csv ]]; then
    say ""; say "## Drainage at gauges and NHDPlus points ($LIVE -> $label)"
    $PY $TOOLS/gauge_area_cmp.py $LIVE $label > $OUT/gauge_area_cmp.txt 2>&1
    judged $? "drainage at gauges (gauge_area_cmp.py)" $OUT/gauge_area_cmp.txt '.'
    tail -5 $OUT/gauge_area_cmp.txt | tee -a $R
    $PY $TOOLS/nhdplus_area_cmp.py $LIVE $label > $OUT/nhdplus_area_cmp.txt 2>&1
    judged $? "drainage at NHDPlus points (nhdplus_area_cmp.py)" $OUT/nhdplus_area_cmp.txt '.'
    tail -5 $OUT/nhdplus_area_cmp.txt | tee -a $R
  fi
  say ""; say "## Fish-score moves (full list: score_moves.txt)"
  OLDDIR=$OLDMAPS NOWDIR=$root/output $PY $TOOLS/score_moves.py $cmp_areas > $OUT/score_moves.txt 2>&1
  judged $? "fish-score moves (score_moves.py)" $OUT/score_moves.txt '^ALL'
  tail -8 $OUT/score_moves.txt | tee -a $R
  say ""; say "## Lake outlets NHD maps (outlets.csv)"
  (cd $OUT && OLDDIR=$OLDMAPS NOWDIR=$root/output $PY $TOOLS/outlets.py $cmp_areas > $OUT/outlets.txt 2>&1)
  judged $? "lake outlets (outlets.py)" $OUT/outlets.txt '^ALL'
  tail -5 $OUT/outlets.txt | tee -a $R
  # the unmapped finds' cards (falls-finder-v2, 2026-12-02: a test card had lost its creek, drainage, drive and walk,
  # and nothing caught it): for the finds the live map and this build both show, every card field the live card fills
  # (creek, drainage, summer flow, trailhead, walk, drive, run) is filled here too. A hard check: more than 2 finds of a
  # map losing a field fails
  say ""; say "## Unmapped-find cards, against the live maps (card_fields.py)"
  : > $OUT/card_fields.txt
  for a in $cmp_areas; do
    [[ -f $OLDMAPS/$a/detail.pmtiles && -f $root/output/$a/detail.pmtiles ]] || continue
    print -r -- "== $a" >> $OUT/card_fields.txt
    $PY $TOOLS/card_fields.py $OLDMAPS/$a $root/output/$a --max-lost 2 >> $OUT/card_fields.txt 2>&1
    rc=$?
    if (( rc == 1 )); then say "- FAIL: $a: unmapped-find cards lost a field (card_fields.txt)"; fail=1
    elif (( rc != 0 )); then notrun+=("card fields $a: exit $rc"); fi
  done
  grep -E '^== |^finds:|CARD FIELDS|lost on v2 +[1-9]' $OUT/card_fields.txt | tee -a $R
elif (( ! ${#notrun} )); then
  say ""; say "- no live map to compare with for these areas"
fi
if (( ${#firsts} )); then
  say ""; say "- first build (no old map in OLDMAPS or any published baseline), not compared: ${(j:, :)firsts}"
fi
if (( ${#notrun} )); then
  say ""; say "## NOT RUN (the judged numbers above are incomplete)"
  for x in $notrun; do say "- NOT RUN: $x"; done
fi
say ""
if (( fail )); then
  say "**FAIL** on a hard check (above)."; exit 1
fi
if (( ${#notrun} )); then
  say "Hard checks PASS, but ${#notrun} judged check(s) NOT RUN (above): fix the input and run it again before handing off."
  exit 3
fi
say "Hard checks PASS. The numbers above are for the overview's judgment: list every line lost, every creek"
say "shown drier, every fish 10+ lower that your change didn't mean to cause, with a reason or a fix."
