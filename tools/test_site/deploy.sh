#!/bin/zsh
# The test site (the user, 2026-12-02: "a testing version of the app where we can try out different UI and other changes
# before fully building them into the live version, maybe just have it have VT or LA"): main + the patches given, on
# central_vt (maps.txt; add "la" there, or TEST_MAPS="central_vt la"), at https://alexanderswann.github.io/streams-test/.
#   zsh tools/test_site/deploy.sh [patch ...]        main + these patches, in order (the Mac)
#   zsh tools/test_site/deploy.sh build <ref>        build the site from a test/<label> branch (the laptop, or any)
#   zsh tools/test_site/deploy.sh publish <label>    check and push a site the laptop sent (the Mac)
#   zsh tools/test_site/status.sh                    what the test site holds now
#   zsh tools/test_site/reset.sh                     back to plain main
# Kept apart from the live site both ways: its own repo (alexanderswann/streams-test, gh-pages, /docs; the live publish
# empties the live docs/ each time, so no folder there would last), and in the browser, where the two share an origin,
# every page's storage, offline caches and channels are prefixed "streams-test/" (inject.py). Every page has a
# "TEST VERSION" bar linking the same page on the live site, and noindex.
#
# Where it builds (the user, 2026-12-02: "please fully utilize the other laptop to assist for these build slots"): a
# deploy never waits for a Mac build slot.
#  - The Mac first works out, per map, what the change needs against the Mac's test root (plan.py on main + the patches,
#    unpacked apart). Page code only (the page-only fast path below): done on the Mac, in seconds, no build slot.
#  - Anything that needs a step run (06_map, 12_profiles, FROM=): the code goes to GitHub as a branch test/<label>
#    (main + one commit per patch, "test-site patch <name> md5 <md5>"; nothing in the Mac's checkout changes) and the
#    deploy prints the laptop's command: `deploy.sh build origin/test/<label>` there builds the site in its own root and
#    sends it with tools/worker/push_dir.sh; then `deploy.sh publish <label>` on the Mac takes it from the inbox
#    (tools/worker/receive_dir.sh's checks), checks the pages, pushes it and deletes the branch.
#  - main's own changes since a root's build that are not page code (a file the patches leave as main has it) are
#    noted, not rebuilt: the test map keeps that step's old output, as for the steps before 06_map (the overview,
#    2026-12-02); REBUILD_MAIN=1 rebuilds them.
#  - LOCAL=1: the Mac builds it all, as before 2026-12-02 (through scratchrun.sh, in the critical lane): the fallback.
#    LAPTOP=1: the laptop builds it, even page code only.
# Each root keeps the code its map was built with (scripts/, and .test_site_built), so the Mac's and the laptop's never
# mix: each plans against its own.
#
# Steps (nothing is built or changed in the project; everything in TEST_SITE_HOME, default ~/fishing-test-site):
#  1. root/: the last deploy's root when its build ended well (and, on a machine with baselines/, was built from the
#     newest pub_*), else a fresh clone of that baseline (scripts/baseline.sh clone; FRESH=1 always). Without
#     baselines/ (the laptop) the root is seeded once by hand (below). Its code replaced by main's tree and the patches
#     (git apply, in order; one that doesn't apply stops it), or by the branch's tree in build mode. On a root built on,
#     the code files the last deploy wrote (root/.test_site_code) that the new tree hasn't go first, so a file a patch
#     added outside scripts/ never stays behind or blocks the same patch ("already exists");
#  2. per map, what changed against the code the map was last built with (plan.py). The page-only fast path: when the
#     files that changed are only page code (pages.PAGE_FILES: map3d.html, map_shell.js, map_filter.js ...), 06p_pages.py
#     writes the two pages again from the map as built, in seconds (code from before the pages step: map3d.html's diff
#     goes into the built pages, pagepatch.py, and each inlined file's new text replaces its old, inline.py; one that
#     finds no place means 06_map instead). A change 06_map reads runs 06_map, then 06p_pages. scripts/profiles.html alone, for
#     12_profiles: the page copied in. Else the step runs, offline (NET_FAIL=1). Changes that feed earlier steps are
#     listed (the map keeps their old output); FROM=<step> rebuilds from there with run_area.sh;
#  3. tiles_check on the maps;
#  4. the site as publish_site.sh lays it out (the maps' files, the web app), marked as the test (inject.py), packed
#     (build mode stops here: TEST_SITE_HOME/site/docs);
#  5. a page-load check, before the push on a local server and after it on the test site: the 2D and 3D maps, the
#     creek profiles and the index at 375x812 and 1440x860, no uncaught error, console.error or failed load of the
#     site's own files (pagecheck.py), and the one map: into a region, on, out, offline (onemap_check.py); a failure
#     before the push stops it (FORCE=1 pushes anyway);
#     NO_PUSH=1 stops here (a dry run: the site stays in TEST_SITE_HOME/site/docs);
#  6. one commit on gh-pages (force-pushed: the test repo keeps no history, so it stays small), then the test URL and
#     what is in it (main, each patch with its md5, what was rebuilt).
# Seeding a root without baselines/ (the laptop, once): central_vt built there (tools/worker/build_map.sh), its project
# folder copied to ~/fishing-test-site/root (scripts/, data/, output/, .venv), then in it: touch .test_site_root and
# printf 'seed\n<what it is, e.g. main 5daeb55>\n' > .test_site_built (its scripts/ must be the code that built it).
# How each page is made is written down in page_settings.txt and read here (2026-12-29): PAGES_ONLY (the map's data stays as it is
# in the root: its pages are written again, 06_map never runs) and WATER_SUMMERS (passed to every step run on that map). A
# page made with another WATER_SUMMERS than that file says, or than the page online, stops before the push (settings.py
# check; SETTINGS_OK=1 pushes it all the same). A map built elsewhere: build it with that setting, copy its output into
# TEST_SITE_HOME/root/output/<map>, then deploy as always.
# No full gate: the test site is for trying UI and other changes on the phone before they go live.
set -u
S=${0:a:h}
P=${FISHING_PROJECT:-${S:h:h}}                       # the project: read only (main, baselines, scratchrun.sh)
PY=$P/.venv/bin/python
source $P/scripts/oscompat.sh                       # os_md5 (macOS and Linux)
H=${TEST_SITE_HOME:-$HOME/fishing-test-site}
REPO=${TEST_SITE_REPO:-alexanderswann/streams-test}
URL=https://alexanderswann.github.io/${REPO#*/}/
LIVE=https://alexanderswann.github.io/streams/
MAPS=(${=TEST_MAPS:-$(grep -v '^#' $S/maps.txt)})
ROOT=$H/root; SITE=$H/site; DOCS=$SITE/docs
# a map's files on the site (publish_site.sh's list)
SITE_FILES=(stream_map.html stream_map_3d.html map3d_data.js map3d_layers.js routes_data.js coverage_data.js profiles.html map.pmtiles detail.pmtiles map3d_core.js index.js land.pmtiles land_core.js relief.pmtiles names.js today_data.js public.pmtiles public_core.js streets.pmtiles facts.js build_stamp.json)
# A build that gets a page of its own beside the map's page (a trial for the user to look at, 2026-12-29): its output/<map>
# as it came, in TEST_SITE_HOME/extra/<map>__<word>/, with extra.txt there, one line that says what it is. Every deploy here
# carries it, made as it is, until its folder goes. (Nothing is rebuilt in it, and page_settings.txt doesn't speak of it.)
EXTRA=($H/extra/*(N/:t))
for x in $EXTRA; do
  [[ $x =~ '^[a-z_]+__[a-z0-9]+$' && -f $H/extra/$x/stream_map.html && -s $H/extra/$x/extra.txt ]] ||
    { print "STOP: $H/extra/$x: named <map>__<word>, with stream_map.html and extra.txt (what it is, one line)"; exit 1; }
done
PAGES_ONLY=${PAGES_ONLY-$($PY $S/settings.py pages_only)} || { print "STOP: page_settings.txt can't be read"; exit 1; }
pt() { TZ=America/Los_Angeles date "+${1:-%Y-%m-%d %H:%M} PT"; }
say() { print -r -- "$*"; }
die() { say "STOP: $*"; exit 1; }

MODE=deploy
[[ ${1:-} == (build|publish) ]] && { MODE=$1; shift; }
[[ $MODE == deploy || $# -eq 1 ]] || die "usage: deploy.sh [patch ...] | build <ref> | publish <label>"
[[ $H != $P && $H != $P/* ]] || die "TEST_SITE_HOME is inside the project"
mkdir -p $H/logs || exit 1
mkdir $H/.lock 2>/dev/null || die "another deploy runs (or one stopped: remove $H/.lock once no deploy.sh runs)"
trap 'rmdir $H/.lock 2>/dev/null; [[ -n ${srv:-} ]] && kill $srv 2>/dev/null' EXIT
LOG=$H/logs/${MODE}_$(date +%Y%m%d_%H%M%S).log
exec > >(tee -a $LOG) 2>&1
B=$(python3 $P/scripts/baselines.py $P/baselines 2>/dev/null || echo seed)

# ---- 2.-4. (and 1.'s root) as functions: the Mac's deploy and the build mode share them
root_ready() {   # the last deploy's root, if its build ended well and fits; else a fresh baseline clone (Mac only)
  if [[ -z ${FRESH:-} && -f $ROOT/.test_site_built && $(head -1 $ROOT/.test_site_built) == $B ]]; then
    say "1. root: the last deploy's ($(sed -n 2p $ROOT/.test_site_built)), built on from there"
    rm -rf $ROOT/.base_scripts; mv $ROOT/scripts $ROOT/.base_scripts || exit 1
    rm -f $ROOT/.test_site_built            # until this deploy's build has ended well
  elif [[ $B == seed ]]; then
    die "no built root in $ROOT (no baselines/ here): seed it once (deploy.sh's header, 'Seeding a root')"
  else
    if [[ -e $ROOT ]]; then
      [[ -f $ROOT/.test_site_root ]] || die "$ROOT is not a test root (no .test_site_root): look first"
      rm -rf $ROOT || die "could not remove the old root"
    fi
    zsh $P/scripts/baseline.sh clone $B $ROOT > $H/logs/clone.log 2>&1 || { cat $H/logs/clone.log; die "baseline.sh clone $B failed"; }
    touch $ROOT/.test_site_root
    say "1. root: a fresh clone of baseline $B ($(sed -n 2p $ROOT/BASELINE.txt | cut -c9-80))"
    mv $ROOT/scripts $ROOT/.base_scripts || exit 1
  fi
}
tree_of() {      # tree_of <commit> <dir>: the commit's tree but output/ (its tracked pages, output/<map>/profiles.html,
                 # are old copies a build replaces; unpacked over a built map they broke its creek profiles, 2026-12-02)
  git -C $P archive $1 -- $(git -C $P ls-tree --name-only $1 | grep -vx output) | tar -x -C $2 || die "$1's tree did not unpack"
}
code_list() {    # code_list <commit> [<patch> ...]: the code files a deploy writes into the root: the commit's tree but
                 # output/, and every path the patches touch
  { git -C $P ls-tree -r --name-only $1 | grep -v '^output/'
    # (the header's own line: a binary file has no --- and +++ lines)
    for p in "${@:2}"; do sed -n -e 's#^diff --git a/.* b/##p' $p; done } | cut -f1 | sort -u
}
PLACED=$H/placed   # maps built elsewhere that the site shows: one line each, "<map> <folder>", the folder laid out as a root (output/<map>, data/raw/<map>/_shared/flow)
placed_same() { # placed_same <map> <folder>: the root's map is that folder's
  local f
  for f in map3d_data.js map.pmtiles calendar.json stream_reaches_ranked.csv; do cmp -s $2/output/$1/$f $ROOT/output/$1/$f || return 1; done
}
placed_here() { [[ -s $PLACED ]] && grep -q "^$1 " $PLACED; }   # placed_here <map>: is it on the list?
placed_acts() { # placed_acts <what plan.py wants done> ...: a map from the list always gets its pages from this deploy's code: they came with
                # it, written by the code it was built with, and plan.py, which compares this root's code with its last, finds nothing to do
  local a out=()
  # (no single file swapped into pages another code wrote: they are written whole)
  for a in $@; do [[ $a == none || $a == inline:* || $a == page:* ]] || out+=($a); done
  [[ " $out " == *" run:06p_pages "* || " $out " == *" pages:06p_pages "* ]] || out+=(pages:06p_pages)
  [[ " $out " == *" copy:profiles.html "* || " $out " == *" run:12_profiles "* ]] || out+=(copy:profiles.html)
  print -- $out
}
placed_maps() { # placed_maps put|check: put them in where the root has another map; check: stop where one isn't there. A run that
                # stops on the way leaves no .test_site_built, and the next one starts from a fresh clone of the baseline: it
                # showed the old maps again without a word (2026-12-30)
  local m d o
  [[ -s $PLACED ]] || return 0
  while read -r m d; do
    [[ -z $m || $m == \#* ]] && continue
    o=$d/output/$m
    [[ -s $o/map3d_data.js && -s $o/map.pmtiles && -s $o/calendar.json && -s $o/stream_reaches_ranked.csv ]] || die "placed: no whole map of $m in $o"
    if [[ $1 == check ]]; then
      placed_same $m $d || die "placed: the root's $m isn't the one of $d"
      continue
    fi
    if ! placed_same $m $d; then
      rm -rf $ROOT/output/$m.new
      { cp -Rcp $o $ROOT/output/$m.new 2>/dev/null || cp -Rp $o $ROOT/output/$m.new; } || die "placed: could not copy $o"
      rm -rf $ROOT/output/$m && mv $ROOT/output/$m.new $ROOT/output/$m || die "placed: $m"
      say "   $m: the map of $d put in"
    fi
    o=$d/data/raw/$m/_shared/flow
    if [[ -s $o/gauges_daily.csv.gz ]] && ! cmp -s $o/gauges_daily.csv.gz $ROOT/data/raw/$m/_shared/flow/gauges_daily.csv.gz; then
      mkdir -p $ROOT/data/raw/$m/_shared; rm -rf $ROOT/data/raw/$m/_shared/flow
      { cp -Rcp $o $ROOT/data/raw/$m/_shared/flow 2>/dev/null || cp -Rp $o $ROOT/data/raw/$m/_shared/flow; } || die "placed: could not copy $o"
      rm -f $ROOT/output/$m/today_data.js      # (its files' dates are older than it: made again)
    fi
  done < $PLACED
}
clear_old_code() { # clear_old_code <commit> [<patch> ...]: on a root built on, the code files the last deploy wrote
                 # (.test_site_code) that this one won't write go first. Unpacking a tree only adds and overwrites, so a
                 # file a patch added outside scripts/ (audit/scripts/card_fields.py, 2026-12-02) stayed behind and the
                 # same patch then stopped on "already exists" (scripts/ is replaced whole: root_ready)
  local old=$ROOT/.test_site_code new=$H/next_code tree=$H/next_tree n=0 f
  code_list "$@" > $new || die "code_list"
  code_list $1 > $tree || die "code_list"
  if [[ -f $old ]]; then
    # against the commit's tree alone: a file a patch adds goes too, and the patch adds it again
    for f in ${(f)"$(comm -23 $old $tree)"}; do
      [[ $f == scripts/* || -z $f ]] && continue
      [[ -e $ROOT/$f || -L $ROOT/$f ]] && { rm -f $ROOT/$f && n=$((n + 1)); }
    done
    (( n )) && say "   $n file(s) the last deploy's code added outside scripts/: removed before this one's"
  fi
  mv $new $ROOT/.test_site_code; rm -f $tree
}
new_files_clear() { # new_files_clear <patch>: a file the patch creates that the root has although main's tree hasn't is
                 # what an earlier deploy's patch left (a root from before .test_site_code): it goes, so the patch applies
  local f
  for f in ${(f)"$(awk '/^diff --git a\// {f = $0; sub(/^diff --git a\/.* b\//, "", f); next} /^new file mode / && f != "" {print f} {f = ""}' $1)"}; do
    [[ -n $f && -e $ROOT/$f ]] || continue
    git -C $P cat-file -e main:$f 2>/dev/null && continue
    rm -f $ROOT/$f && say "   $f: left by an earlier deploy's patch, removed before ${1:t} adds it"
  done
}
main_scripts() { # main_scripts <commit>: its scripts/ in $H/main/, for plan.py (main's own non-page changes are noted, not
                 # rebuilt: the overview, 2026-12-02); REBUILD_MAIN=1 rebuilds them too
  MAINSCR=""
  [[ -n ${REBUILD_MAIN:-} ]] && return
  rm -rf $H/main; mkdir -p $H/main
  git -C $P archive $1 -- scripts | tar -x -C $H/main || die "$1's scripts did not unpack"
  MAINSCR=$H/main/scripts
}
rebuild_maps() { # 2. per map
  typeset -gA rebuilt
  for m in $MAPS; do
    plan=("${(@f)$(cd $ROOT/scripts && ../.venv/bin/python $S/plan.py $ROOT $m $ROOT/.base_scripts "" ${MAINSCR:-})}") || die "plan.py failed on $m"
    say "2. $m: $plan[1]$([[ -n ${FROM:-} ]] && echo " (FROM=$FROM given)")"
    for l in ${plan[2,-1]}; do [[ $l == note* ]] && say "   NOTE ${l#note } (the test map keeps that step's old output)"; done
    run=(); done_=(); ws=$($PY $S/settings.py get $m WATER_SUMMERS); ws=${ws:-off}
    acts=(${=plan[1]#do})
    placed_here $m && acts=($(placed_acts $acts))
    for act in $acts; do
      [[ $act == none ]] && continue
      # (page_settings.txt: the map's data stays as it is, built elsewhere or kept: the pages alone)
      [[ " $PAGES_ONLY " == *" $m "* && $act == run:06_map ]] && { say "   06_map not run on $m (PAGES_ONLY)"; continue; }
      [[ " $PAGES_ONLY " == *" $m "* && $act == run:06p_pages ]] && act=pages:06p_pages
      # (the creek profiles too: their page is copied in, their data stays; what changed under them is named)
      [[ " $PAGES_ONLY " == *" $m "* && $act == run:12_profiles ]] && {
        say "   12_profiles not run on $m (PAGES_ONLY): its page is copied in, its data stays (changed:$(for l in ${plan[2,-1]}; do [[ $l == changed* ]] && printf ' %s' ${l#changed }; done | tr ' ' '\n' | grep -E '\.py$|^profiles' | tr '\n' ' '))"
        act=copy:profiles.html; }
      case $act in
        pages:06p_pages)  # the page code alone: the two pages written again from the map as built (seconds, no slot)
          if (cd $ROOT/scripts && AREA=$m NET_FAIL=1 WATER_SUMMERS=$ws ../.venv/bin/python 06p_pages.py > $H/logs/pages_$m.log 2>&1); then
            done_+=("pages written by 06p_pages ($(tail -1 $H/logs/pages_$m.log))")
          else tail -5 $H/logs/pages_$m.log; die "06p_pages failed on $m ($H/logs/pages_$m.log)"; fi ;;
        page:map3d.html)
          diff -u $ROOT/.base_scripts/map3d.html $ROOT/scripts/map3d.html > $H/logs/map3d.diff
          if $PY $S/pagepatch.py $H/logs/map3d.diff $ROOT/output/$m/stream_map.html $ROOT/output/$m/stream_map_3d.html | sed 's/^/   /'
             (( ${pipestatus[1]} == 0 )); then done_+=("map3d.html patched into the pages")
          else say "   a map3d.html hunk found no single place in a page: 06_map instead"; run+=(06_map); fi ;;
        inline:*)        # a file 06_map inlines as it is: the new text for the old in the built pages (inline.py)
          f=${act#inline:}
          if $PY $S/inline.py $ROOT/scripts $ROOT/.base_scripts/$f $ROOT/scripts/$f $ROOT/output/$m/stream_map.html \
               $ROOT/output/$m/stream_map_3d.html | sed 's/^/   /'; (( ${pipestatus[1]} == 0 )); then
            done_+=("$f swapped into the pages")
          else run+=(06_map); fi ;;
        copy:profiles.html)
          cp $ROOT/scripts/profiles.html $ROOT/output/$m/profiles.html && done_+=("profiles.html copied in") ;;
        run:*) run+=(${act#run:}) ;;
      esac
    done
    run=(${(u)run})
    if [[ -n ${FROM:-} || ${#run} -gt 0 ]]; then
      what=$([[ -n ${FROM:-} ]] && echo "run_area.sh from $FROM" || echo "${(j: + :)run}")
      r=$H/rebuild_$m.sh
      {
        print -r -- "#!/bin/zsh"
        print -r -- "# test site: $m ($what), written by tools/test_site/deploy.sh $(pt)"
        print -r -- "cd $ROOT/scripts || exit 1"
        print -r -- "export AREA=$m NET_FAIL=1 CHECKS=0 WATER_SUMMERS=$ws"
        if [[ -n ${FROM:-} ]]; then
          print -r -- "./run_area.sh $m $FROM || exit 1"
        else
          for s in $run; do print -r -- "echo \"== $s \$(date +%H:%M:%S)\"; ../.venv/bin/python $s.py || exit 1"; done
        fi
      } > $r
      t0=$(date +%s)
      if [[ $(uname) == Darwin ]]; then   # the Mac shares its slots (scripts/buildslot.sh); the laptop builds alone
        say "   $what on $m through scratchrun.sh (critical lane) $(pt %H:%M)"
        BUILDSLOT_PRIORITY=critical zsh $P/scripts/scratchrun.sh $ROOT zsh $r > $H/logs/rebuild_$m.log 2>&1
      else
        say "   $what on $m $(pt %H:%M)"
        os_bg zsh $r > $H/logs/rebuild_$m.log 2>&1
      fi || { tail -15 $H/logs/rebuild_$m.log; die "the rebuild of $m failed ($H/logs/rebuild_$m.log)"; }
      done_+=("$what rebuilt in $(( ($(date +%s) - t0 + 59) / 60 )) min")
    fi
    # the creek profiles' page as 12_profiles leaves it (it copies scripts/profiles.html beside its data at its end)
    [[ -f $ROOT/output/$m/profiles_index.js ]] && cp $ROOT/scripts/profiles.html $ROOT/output/$m/profiles.html
    rebuilt[$m]=${(j:; :)done_:-nothing it shows changed since its last build}
    say "   $m: $rebuilt[$m]"
  done
  # 3. tiles_check
  (cd $ROOT && .venv/bin/python audit/scripts/tiles_check.py $ROOT/output $MAPS > $H/logs/tiles_check.txt 2>&1) ||
    { cat $H/logs/tiles_check.txt; die "tiles_check failed"; }
  placed_maps check
  say "3. tiles_check: $(grep -c ': ok;' $H/logs/tiles_check.txt) map(s) ok"
  # ... and each flow table (data/today) is this build's own: another build's numbers would put other creeks' flows on the cards
  for m in ${=MAPS}; do
    [[ -f $ROOT/data/today/${m}_flow.csv.gz.b64 ]] || continue
    (cd $ROOT && .venv/bin/python tools/today_test/flow_model/fitcheck.py $m output/$m data/today) > $H/logs/fitcheck_$m.txt 2>&1 || { cat $H/logs/fitcheck_$m.txt; die "the flow table of $m is not this map's"; }
    say "   $(tail -1 $H/logs/fitcheck_$m.txt)"
  done
  printf '%s\n%s\n' $B "$code" > $ROOT/.test_site_built     # the next deploy builds on this root
}
assemble() {     # 4. the site in $DOCS, with test-site.json (what it holds)
  rm -rf $DOCS; mkdir -p $DOCS
  for m in $MAPS; do
    mkdir -p $DOCS/$m
    for f in $SITE_FILES; do
      [[ -f $ROOT/output/$m/$f ]] && cp $ROOT/output/$m/$f $DOCS/$m/$f
    done
    for f in $ROOT/output/$m/profiles_*.js(N); do cp $f $DOCS/$m/; done
  done
  for m in $EXTRA; do
    mkdir -p $DOCS/$m
    for f in $SITE_FILES; do [[ -f $H/extra/$m/$f ]] && cp $H/extra/$m/$f $DOCS/$m/$f; done
    for f in $H/extra/$m/profiles_*.js(N); do cp $f $DOCS/$m/; done
    rebuilt[$m]=$(head -1 $H/extra/$m/extra.txt | tr -d '"\\')
  done
  (cd $ROOT/scripts && ../.venv/bin/python weblib.py install $DOCS > /dev/null) || die "weblib.py install failed"
  # the front page of these maps, once the code makes it a map the regions open in (frontmap.py, 2026-12-29); the page that
  # says what this deploy holds is test.html then (inject.py)
  if [[ -f $ROOT/scripts/frontmap.py ]]; then
    (cd $ROOT/scripts && OVERVIEW_MAPS="$MAPS" ../.venv/bin/python 13_overview.py > $H/logs/overview.log 2>&1) || { tail -5 $H/logs/overview.log; die "13_overview.py failed"; }
    cp $ROOT/output/{index.html,overview.pmtiles,credits.html} $DOCS/ || die "no front page"
  fi
  deploy_id=$(date +%s)
  $PY - $DOCS/test-site.json <<EOF || die "state"
import json, sys
json.dump({"id": "$deploy_id", "deployed": "$(pt)", "main": "$main", "baseline": "$B", "built_on": "$(uname -n)",
           "settings": json.loads("""$($PY $S/settings.py made $DOCS $MAPS)"""), "maps": "${MAPS}".split(), "extra": "${EXTRA}".split(), "patches": [{"name": n, "md5": m} for n, m in zip("${pnames}".split(), "${pmd5}".split())],
           "rebuilt": {$(for m in $MAPS $EXTRA; do printf '"%s": "%s", ' $m "${rebuilt[$m]//\"/}"; done)}}, open(sys.argv[1], "w"), indent=1)
EOF
  $PY $S/inject.py $DOCS $LIVE $DOCS/test-site.json || die "inject.py failed"
  (cd $ROOT/scripts && ../.venv/bin/python weblib.py pack $DOCS && ../.venv/bin/python weblib.py lists $DOCS) > $H/logs/pack.log 2>&1 ||
    { tail -5 $H/logs/pack.log; die "weblib.py pack / lists failed"; }
  big=$(find $DOCS -type f -size +95M | head -1); [[ -z $big ]] || die "$big is over 95 MB"
  # every character of a label has its font file: said here with the names, not by the page check minutes later as a 404 (Jackson's
  # Shoshone names, 2026-12-31)
  if [[ -f $ROOT/audit/scripts/label_glyphs.py ]]; then
    (cd $ROOT && SITE_DIR=$DOCS .venv/bin/python audit/scripts/label_glyphs.py $MAPS) > $H/logs/label_glyphs.txt 2>&1 || { cat $H/logs/label_glyphs.txt; die "a label's character has no font file (lib/glyphs)"; }
  fi
  # the pages' marks are those of their files (weblib.marks): a page never runs a file with another
  if grep -q 'def marks' $ROOT/scripts/weblib.py; then
    (cd $ROOT && .venv/bin/python audit/scripts/site_files.py $DOCS marks) > $H/logs/site_files.txt 2>&1 || { cat $H/logs/site_files.txt; die "a page and its files don't go together"; }
    say "   $(tail -1 $H/logs/site_files.txt)"
  fi
  say "4. site: $(du -sh $DOCS | cut -f1) in $DOCS"
}
push_site() {    # the site's one commit to GitHub. GitHub out of reach (2026-12-30: the Mac looked up no names for some minutes, after an hour's
                 # checks): again every minute, 15 times in all. Refused for another reason: once, and its words
  local i out head
  head=$(git -C $SITE rev-parse HEAD) || return 1
  for (( i = 1; i <= ${PUSH_TRIES:-15}; i++ )); do
    out=$(git -C $SITE push -q -f origin gh-pages 2>&1) && return 0
    # it is there all the same (the answer got lost, or somebody pushed the same commit)
    [[ $(git -C $SITE ls-remote origin refs/heads/gh-pages 2>/dev/null) == $head* ]] && return 0
    say "   push $i: $(print -r -- $out | grep -v '^To ' | head -1 | cut -c1-160)"
    print -r -- $out | grep -qiE 'could not resolve|failed to connect|couldn.t connect|connection (was )?(reset|refused|timed out)|timed out|hung up|early EOF|RPC failed|returned error: 5' || return 1
    (( i < ${PUSH_TRIES:-15} )) && sleep ${PUSH_WAIT:-60}
  done
  return 1
}
publish() {      # 5.-6. check the site in $DOCS and push it (the Mac)
  [[ -d $SITE/.git ]] || {
    local tmp=$H/site.new; rm -rf $tmp
    # gh's login pushes (the keychain's GitHub credential may be the live repo's alone), set in the clone's own config
    git -c credential.helper= -c 'credential.helper=!gh auth git-credential' clone -q -b gh-pages https://github.com/$REPO.git $tmp 2>/dev/null &&
      git -C $tmp config credential.helper '' && git -C $tmp config --add credential.helper '!gh auth git-credential' ||
      { [[ -n ${NO_PUSH:-} ]] && git init -q -b gh-pages $tmp; } || die "no repo $REPO to clone (tools/test_site/setup.sh makes it)"
    [[ -d $DOCS ]] && mv $DOCS $tmp/docs.keep; rm -rf $SITE; mv $tmp $SITE; rm -rf $DOCS
    [[ -d $SITE/docs.keep ]] && mv $SITE/docs.keep $DOCS
  }
  git -C $SITE fetch -q origin 2>/dev/null
  local st=$DOCS/test-site.json
  deploy_id=$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['id'])" $st) || die "no test-site.json in $DOCS"
  # made as page_settings.txt says, and as the page online (settings.py)
  $PY $S/settings.py check $DOCS "$(curl -s --max-time 30 "${URL}test-site.json?nocache=$RANDOM")" $MAPS | sed 's/^/   /'
  (( ${pipestatus[1]} == 0 )) || [[ -n ${SETTINGS_OK:-} ]] || die "a page made with another setting (above); nothing pushed (page_settings.txt says how to change one)"
  pages=(index.html); for m in $MAPS $EXTRA; do pages+=($m/stream_map.html $m/stream_map_3d.html $m/profiles.html); done
  mkdir -p $H/serve; ln -sfn $DOCS $H/serve/${REPO#*/}
  port=$(( 18000 + RANDOM % 2000 ))
  $PY $P/scripts/serve.py $port --bind 127.0.0.1 --directory $H/serve > $H/logs/server.log 2>&1 &   # byte ranges
  srv=$!; sleep 1
  say "5. page-load check (local, 375x812 and 1440x860)"
  $PY $S/pagecheck.py ${pages/#/http://127.0.0.1:$port/${REPO#*/}/} | sed 's/^/   /'; pc=${pipestatus[1]}
  kill $srv 2>/dev/null; srv=""
  # the front page and its regions as one map, and a saved region with no connection (onemap_check.py)
  if grep -q 'id="om-areas"' $DOCS/index.html; then $PY $S/onemap_check.py $DOCS | sed 's/^/   /'; (( pc += ${pipestatus[1]} )); fi
  (( pc == 0 )) || [[ -n ${FORCE:-} ]] || die "a page has errors (above); nothing pushed (FORCE=1 pushes anyway)"
  [[ -n ${NO_PUSH:-} ]] && { say "NO_PUSH: stopped before the push; the site is in $DOCS"; exit 0; }
  # 6. push: one commit, no history
  local msg="Test site $(pt): $($PY -c "import json,sys; s=json.load(open(sys.argv[1])); print('main', s['main'], ('+ ' + ', '.join(p['name'] for p in s['patches'])) if s['patches'] else '', 'on', ' '.join(s['maps']))" $st)"
  (
    cd $SITE || exit 1
    git checkout -q --orphan next || exit 1
    git rm -r -q --cached . 2>/dev/null
    git add -A docs || exit 1
    git commit -q -m "$msg" || exit 1
    git branch -D -q gh-pages 2>/dev/null
    git branch -m gh-pages
  ) || die "the commit of the site failed"
  push_site || die "the push failed; the checked commit stands in $SITE (git push -f origin gh-pages there, no new deploy needed)"
  say "6. pushed: $(git -C $SITE log --oneline -1 | cut -c1-110)"
  cp $st $H/state.json
  say "   waiting for GitHub Pages to serve it ..."
  local t0=$(date +%s)
  until curl -s --max-time 30 "${URL}test-site.json?nocache=$RANDOM" | grep -q "\"$deploy_id\""; do
    (( $(date +%s) - t0 > 900 )) && { say "   NOT served after 15 minutes: check the repo's Pages settings"; break; }
    sleep 15
  done
  say "   served after $(( $(date +%s) - t0 )) s; page-load check on the test site:"
  $PY $S/pagecheck.py ${pages/#/$URL} | sed 's/^/   /'
  # (every check above has the live services' answers from stored.py: this one look asks them for real)
  $PY $S/live_look.py ${URL}${${=MAPS}[1]}/stream_map.html $H/live-look.json 2>&1 | sed 's/^/   /'
  say ""
  say "TEST SITE: $URL"
  $PY - $st $URL <<'EOF'
import json, sys
s, url = json.load(open(sys.argv[1])), sys.argv[2]
for m in s["maps"] + s.get("extra", []):
    print(f"  {m}: {url}{m}/stream_map.html  (3D: {url}{m}/stream_map_3d.html) - {s['rebuilt'].get(m, '')}")
print(f"  main {s['main']}; built on {s.get('built_on', '?')} (baseline {s['baseline']}); patches: "
      + (" ".join(f"{p['name']} (md5 {p['md5']})" for p in s["patches"]) or "none"))
EOF
  say "  log $LOG"
}

# ---- publish mode: a site the laptop built (tools/worker/push_dir.sh -> the inbox -> receive_dir.sh)
if [[ $MODE == publish ]]; then
  label=$1
  (( ${#EXTRA} == 0 )) || die "a site the laptop built doesn't hold $EXTRA ($H/extra): it would go off the test site; move its folder away first if that is meant"
  say "== test publish $(pt): $label, built elsewhere"
  rm -rf $H/received; mkdir -p $H/received
  zsh $P/tools/worker/receive_dir.sh $label $H/received/$label || die "receive_dir.sh refused $label (above)"
  src=$H/received/$label; [[ -d $src/docs ]] && src=$src/docs
  [[ -f $src/test-site.json ]] || die "what arrived holds no test-site.json ($src)"
  rm -rf $DOCS; mkdir -p ${DOCS:h}; mv $src $DOCS || exit 1
  MAPS=($($PY -c "import json,sys; print(' '.join(json.load(open(sys.argv[1]))['maps']))" $DOCS/test-site.json))
  publish
  git -C $P push -q origin ":refs/heads/test/$label" 2>/dev/null && say "  branch test/$label deleted on GitHub"
  exit 0
fi

$PY $P/tools/overview/areas.py --check $P $MAPS || exit 1

# ---- build mode: the code of a test/<label> branch (main + one commit per patch), steps 1-4
if [[ $MODE == build ]]; then
  ref=$1
  [[ $ref == origin/* ]] && { git -C $P fetch -q origin "+refs/heads/${ref#origin/}:refs/remotes/$ref" || die "could not fetch $ref"; }
  sha=$(git -C $P rev-parse --verify -q "$ref^{commit}") || die "no commit $ref"
  # the patches: the commits from the tip down while they are "test-site patch <name> md5 <md5>"; below them, main
  pnames=(); pmd5=(); base=$sha
  while read -r c subj; do
    [[ $subj == "test-site patch "* ]] || { base=$c; break; }
    w=(${=subj}); pnames=($w[3] $pnames); pmd5=($w[5] $pmd5)
  done < <(git -C $P log --first-parent --format='%H %s' $sha)
  main=$(git -C $P rev-parse --short $base)
  code="main $main$( (( ${#pnames} )) && echo " + ${(j:, :)pnames}")"
  say "== test build $(pt) on $(uname -n): $ref ($code), maps $MAPS"
  main_scripts $base
  root_ready
  clear_old_code $sha
  tree_of $sha $ROOT
  say "   code: $code"
  rebuild_maps
  mkdir -p $SITE
  assemble
  say "BUILT: $DOCS. Send it to the Mac: zsh $P/tools/worker/push_dir.sh <the Mac's ssh host> ${${ref#origin/}#test/} $DOCS"
  say "then on the Mac: zsh tools/test_site/deploy.sh publish ${${ref#origin/}#test/}"
  exit 0
fi

# ---- deploy mode (the Mac): the patches
patches=(); pnames=(); pmd5=()
for p in "$@"; do
  [[ -f $p ]] || die "no patch $p"
  patches+=(${p:a}); pnames+=(${p:t}); pmd5+=($(os_md5 $p))
done
main=$(git -C $P rev-parse --short main) || exit 1
say "== test deploy $(pt): main $main, maps $MAPS, ${#patches} patch(es)"
for i in {1..${#patches}}; do (( ${#patches} )) && say "   $pnames[$i] (md5 $pmd5[$i])"; done
code="main $main$( (( ${#patches} )) && echo " + ${(j:, :)pnames}")"

# where: page code only against this Mac's root -> here, now; a step to run -> the laptop (LOCAL=1: here)
NEXT=$H/next; rm -rf $NEXT; mkdir -p $NEXT
git -C $P archive main -- scripts | tar -x -C $NEXT || die "main's scripts did not unpack"
main_scripts main
for i in {1..${#patches}}; do
  (( ${#patches} )) || break
  (cd $NEXT && git apply --include='scripts/*' $patches[$i] 2>&1) ||
    die "$pnames[$i] does not apply on main $main + the patches before it"
done
where=here
if [[ -n ${LAPTOP:-} ]]; then
  where=laptop; why="LAPTOP=1"
elif [[ -z ${LOCAL:-} ]]; then
  # planned against the root's build, or, when the root is from an older baseline (or none), against the newest
  # baseline's: a fresh clone of it plus page code is quick here too (a publish makes a new baseline every time)
  if [[ -z ${FRESH:-} && -f $ROOT/.test_site_built && $(head -1 $ROOT/.test_site_built 2>/dev/null) == $B ]]; then
    PR=$ROOT
  elif [[ $B != seed ]]; then
    PR=$P/baselines/$B
  else
    PR=""
  fi
  if [[ -n ${FROM:-} || -z $PR ]]; then
    where=laptop; why=${FROM:+"FROM=$FROM"}; why=${why:-"no built root here to start from"}
  else
    for m in $MAPS; do
      d=$(cd $PR/scripts && $PY $S/plan.py $PR $m $PR/scripts $NEXT/scripts ${MAINSCR:-} | head -1) || die "plan.py failed on $m"
      [[ " $PAGES_ONLY " == *" $m "* ]] && d=${${d//run:06_map/}//run:06p_pages/}
      [[ $d == *run:* ]] && { where=laptop; why="$m: $d"; }
    done
  fi
fi
rm -rf $NEXT

if [[ $where == laptop ]]; then
  label=$(date +%Y%m%d-%H%M%S)
  say "1. a step must run ($why): built on the laptop, not here (LOCAL=1 builds here)"
  # main + one commit per patch, in a throwaway index: the project's checkout and branches don't change
  idx=$H/next.index; rm -f $idx
  GIT_INDEX_FILE=$idx git -C $P read-tree main || die "read-tree"
  tip=$(git -C $P rev-parse main)
  for i in {1..${#patches}}; do
    (( ${#patches} )) || break
    GIT_INDEX_FILE=$idx git -C $P apply --cached $patches[$i] || die "$pnames[$i] does not apply (index)"
    tip=$(GIT_INDEX_FILE=$idx git -C $P commit-tree $(GIT_INDEX_FILE=$idx git -C $P write-tree) -p $tip \
          -m "test-site patch $pnames[$i] md5 $pmd5[$i]") || die "commit-tree"
  done
  rm -f $idx
  [[ -n ${NO_PUSH:-} ]] && { say "NO_PUSH: the branch test/$label (${tip[1,10]}) not pushed"; exit 0; }
  git -C $P push -q origin ${tip}:refs/heads/test/$label || die "could not push the branch test/$label"
  say "   branch test/$label on GitHub: $code"
  say "LAPTOP: cd ~/Fishing && ${FROM:+FROM=$FROM }zsh tools/test_site/deploy.sh build origin/test/$label && zsh tools/worker/push_dir.sh <the Mac's ssh host> $label ~/fishing-test-site/site/docs"
  say "THEN THE MAC: zsh $S/deploy.sh publish $label"
  exit 0
fi

# ---- here (the Mac): 1. the root, 2.-4., 5.-6.
root_ready
clear_old_code main $patches
tree_of main $ROOT
for i in {1..${#patches}}; do
  (( ${#patches} )) || break
  new_files_clear $patches[$i]
  (cd $ROOT && git apply --check $patches[$i] 2>&1 && git apply $patches[$i]) ||
    die "$pnames[$i] does not apply on main $main + the patches before it"
done
say "   code: $code"
placed_maps put
rebuild_maps
assemble
publish
