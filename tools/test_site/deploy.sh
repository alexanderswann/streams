#!/bin/zsh
# The test site (the user, 2026-12-02: "a testing version of the app where we can try out different UI and other changes
# before fully building them into the live version, maybe just have it have VT or LA"): main + the patches given, on
# central_vt (maps.txt; add "la" there, or TEST_MAPS="central_vt la"), at https://alexanderswann.github.io/streams-test/.
#   zsh tools/test_site/deploy.sh [patch ...]        main + these patches, in order
#   zsh tools/test_site/status.sh                    what the test site holds now
#   zsh tools/test_site/reset.sh                     back to plain main
# Kept apart from the live site both ways: its own repo (alexanderswann/streams-test, gh-pages, /docs; the live publish
# empties the live docs/ each time, so no folder there would last), and in the browser, where the two share an origin,
# every page's storage, offline caches and channels are prefixed "streams-test/" (inject.py). Every page has a
# "TEST VERSION" bar linking the same page on the live site, and noindex.
# Steps (nothing is built or changed in /Users/mac/Fishing; everything in TEST_SITE_HOME, default
# /Users/mac/fishing-test-site):
#  1. root/: the last deploy's root when it was built from the newest baselines/pub_* and its build ended well, else a
#     fresh clone of that baseline (scripts/baseline.sh clone; FRESH=1 always); its code replaced by main's tree and the
#     patches applied (git apply, in order; one that doesn't apply stops it);
#  2. per map, what changed against the code the map was last built with (plan.py). The page-only fast path, no build
#     slot: when the files 06_map reads that changed are only scripts/map3d.html and files it inlines as they are
#     (map_shell.js, map_filter.js ...), map3d.html's diff goes into the built pages (pagepatch.py) and each inlined
#     file's new text replaces its old (inline.py); one that finds no place means 06_map instead. Else 06_map; scripts/profiles.html alone, for 12_profiles: the page copied in; else
#     12_profiles if a file it reads changed. Run through scripts/scratchrun.sh in the critical lane, offline
#     (NET_FAIL=1). Changes that feed earlier steps are listed (the map keeps their old output); FROM=<step> rebuilds
#     from there with run_area.sh;
#  3. tiles_check on the maps;
#  4. the site as publish_site.sh lays it out (the maps' files, the web app), marked as the test (inject.py), packed;
#  5. a page-load check, before the push on a local server and after it on the test site: the 2D and 3D maps, the
#     creek profiles and the index at 375x812 and 1440x860, no uncaught error, console.error or failed load of the
#     site's own files (pagecheck.py); a failure before the push stops it (FORCE=1 pushes anyway);
#     NO_PUSH=1 stops here (a dry run: the site stays in TEST_SITE_HOME/site/docs);
#  6. one commit on gh-pages (force-pushed: the test repo keeps no history, so it stays small), then the test URL and
#     what is in it (main, each patch with its md5, what was rebuilt).
# No full gate: the test site is for trying UI and other changes on the phone before they go live.
set -u
S=${0:a:h}
P=${FISHING_PROJECT:-/Users/mac/Fishing}            # the project: read only (main, baselines, scratchrun.sh)
PY=$P/.venv/bin/python
H=${TEST_SITE_HOME:-/Users/mac/fishing-test-site}
REPO=${TEST_SITE_REPO:-alexanderswann/streams-test}
URL=https://alexanderswann.github.io/${REPO#*/}/
LIVE=https://alexanderswann.github.io/streams/
MAPS=(${=TEST_MAPS:-$(grep -v '^#' $S/maps.txt)})
ROOT=$H/root; SITE=$H/site; DOCS=$SITE/docs
pt() { TZ=America/Los_Angeles date "+${1:-%Y-%m-%d %H:%M} PT"; }
say() { print -r -- "$*"; }
die() { say "STOP: $*"; exit 1; }

[[ $H != $P && $H != $P/* ]] || die "TEST_SITE_HOME is inside the project"
mkdir -p $H/logs || exit 1
mkdir $H/.lock 2>/dev/null || die "another deploy runs (or one stopped: remove $H/.lock once no deploy.sh runs)"
trap 'rmdir $H/.lock 2>/dev/null; [[ -n ${srv:-} ]] && kill $srv 2>/dev/null' EXIT
LOG=$H/logs/deploy_$(date +%Y%m%d_%H%M%S).log
exec > >(tee -a $LOG) 2>&1

# ---- the patches
patches=(); pnames=(); pmd5=()
for p in "$@"; do
  [[ -f $p ]] || die "no patch $p"
  patches+=(${p:a}); pnames+=(${p:t}); pmd5+=($(md5 -q $p))
done
$PY $P/tools/overview/areas.py --check $P $MAPS || exit 1
main=$(git -C $P rev-parse --short main) || exit 1
say "== test deploy $(pt): main $main, maps $MAPS, ${#patches} patch(es)"
for i in {1..${#patches}}; do (( ${#patches} )) && say "   $pnames[$i] (md5 $pmd5[$i])"; done

# ---- 1. the root: the last deploy's (same baseline), else a fresh clone of the newest baseline; main's code, the patches
newest=($P/baselines/pub_*/BASELINE.txt(N.om))
(( ${#newest} )) || die "no baseline in $P/baselines"
B=${newest[1]:h:t}
if [[ -z ${FRESH:-} && -f $ROOT/.test_site_built && $(head -1 $ROOT/.test_site_built) == $B ]]; then
  say "1. root: the last deploy's ($(sed -n 2p $ROOT/.test_site_built)), built on from there (FRESH=1: a new clone)"
  rm -rf $ROOT/.base_scripts; mv $ROOT/scripts $ROOT/.base_scripts || exit 1
  rm -f $ROOT/.test_site_built            # until this deploy's build has ended well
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
# main's tree, but output/: its tracked pages (output/<map>/profiles.html) are old copies a build replaces with
# scripts/profiles.html; unpacked over a built map they broke its creek profiles (2026-12-02)
git -C $P archive main -- $(git -C $P ls-tree --name-only main | grep -vx output) | tar -x -C $ROOT ||
  die "main's tree did not unpack"
for i in {1..${#patches}}; do
  (( ${#patches} )) || break
  (cd $ROOT && git apply --check $patches[$i] 2>&1 && git apply $patches[$i]) ||
    die "$pnames[$i] does not apply on main $main + the patches before it"
done
code="main $main$( (( ${#patches} )) && echo " + ${(j:, :)pnames}")"
say "   code: $code"

# ---- 2. rebuild what the changes need, per map
typeset -A rebuilt
for m in $MAPS; do
  plan=("${(@f)$(cd $ROOT/scripts && ../.venv/bin/python $S/plan.py $ROOT $m $ROOT/.base_scripts)}") || die "plan.py failed on $m"
  say "2. $m: $plan[1]$([[ -n ${FROM:-} ]] && echo " (FROM=$FROM given)")"
  for l in ${plan[2,-1]}; do [[ $l == note* ]] && say "   NOTE ${l#note } (the test map keeps that step's old output)"; done
  run=(); done_=()
  for act in ${=plan[1]#do}; do
    [[ $act == none ]] && continue
    case $act in
      page:map3d.html)
        diff -u $ROOT/.base_scripts/map3d.html $ROOT/scripts/map3d.html > $H/logs/map3d.diff
        if $PY $S/pagepatch.py $H/logs/map3d.diff $ROOT/output/$m/stream_map.html $ROOT/output/$m/stream_map_3d.html | sed 's/^/   /'
           (( ${pipestatus[1]} == 0 )); then done_+=("map3d.html patched into the pages")
        else say "   a map3d.html hunk found no single place in a page: 06_map instead"; run+=(06_map); fi ;;
      inline:*)          # a file 06_map inlines as it is: the new text for the old in the built pages (inline.py)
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
  if [[ -n ${FROM:-} || ${#run} -gt 0 ]]; then
    what=$([[ -n ${FROM:-} ]] && echo "run_area.sh from $FROM" || echo "${(j: + :)run}")
    r=$H/rebuild_$m.sh
    {
      print -r -- "#!/bin/zsh"
      print -r -- "# test site: $m ($what), written by tools/test_site/deploy.sh $(pt)"
      print -r -- "cd $ROOT/scripts || exit 1"
      print -r -- "export AREA=$m NET_FAIL=1 CHECKS=0"
      if [[ -n ${FROM:-} ]]; then
        print -r -- "./run_area.sh $m $FROM || exit 1"
      else
        for s in $run; do print -r -- "echo \"== $s \$(date +%H:%M:%S)\"; ../.venv/bin/python $s.py || exit 1"; done
      fi
    } > $r
    t0=$(date +%s)
    say "   $what on $m through scratchrun.sh (critical lane) $(pt %H:%M)"
    BUILDSLOT_PRIORITY=critical zsh $P/scripts/scratchrun.sh $ROOT zsh $r > $H/logs/rebuild_$m.log 2>&1 ||
      { tail -15 $H/logs/rebuild_$m.log; die "the rebuild of $m failed ($H/logs/rebuild_$m.log)"; }
    done_+=("$what rebuilt in $(( ($(date +%s) - t0 + 59) / 60 )) min")
  fi
  # the creek profiles' page as 12_profiles leaves it (it copies scripts/profiles.html beside its data at its end)
  [[ -f $ROOT/output/$m/profiles_index.js ]] && cp $ROOT/scripts/profiles.html $ROOT/output/$m/profiles.html
  rebuilt[$m]=${(j:; :)done_:-nothing it shows changed since its last build}
  say "   $m: $rebuilt[$m]"
done

# ---- 3. tiles_check
(cd $ROOT && .venv/bin/python audit/scripts/tiles_check.py $ROOT/output $MAPS > $H/logs/tiles_check.txt 2>&1) ||
  { cat $H/logs/tiles_check.txt; die "tiles_check failed"; }
say "3. tiles_check: $(grep -c ': ok;' $H/logs/tiles_check.txt) map(s) ok"
printf '%s\n%s\n' $B "$code" > $ROOT/.test_site_built     # the next deploy builds on this root

# ---- 4. the site
if [[ ! -d $SITE/.git ]]; then
  # gh's login pushes (the keychain's GitHub credential may be the live repo's alone), set in the clone's own config
  git -c credential.helper= -c 'credential.helper=!gh auth git-credential' clone -q -b gh-pages https://github.com/$REPO.git $SITE 2>/dev/null &&
    git -C $SITE config credential.helper '' && git -C $SITE config --add credential.helper '!gh auth git-credential' ||
    { [[ -n ${NO_PUSH:-} ]] && git init -q -b gh-pages $SITE; } || die "no repo $REPO to clone (tools/test_site/setup.sh makes it)"
fi
git -C $SITE fetch -q origin 2>/dev/null
rm -rf $DOCS; mkdir -p $DOCS
for m in $MAPS; do
  mkdir -p $DOCS/$m
  # publish_site.sh's list
  for f in stream_map.html stream_map_3d.html map3d_data.js map3d_layers.js routes_data.js coverage_data.js profiles.html map.pmtiles detail.pmtiles map3d_core.js index.js land.pmtiles land_core.js relief.pmtiles names.js build_stamp.json; do
    [[ -f $ROOT/output/$m/$f ]] && cp $ROOT/output/$m/$f $DOCS/$m/$f
  done
  for f in $ROOT/output/$m/profiles_*.js(N); do cp $f $DOCS/$m/; done
done
(cd $ROOT/scripts && ../.venv/bin/python weblib.py install $DOCS > /dev/null) || die "weblib.py install failed"
deploy_id=$(date +%s)
$PY - $DOCS/test-site.json <<EOF || die "state"
import json, sys
json.dump({"id": "$deploy_id", "deployed": "$(pt)", "main": "$main", "baseline": "$B",
           "maps": "${MAPS}".split(), "patches": [{"name": n, "md5": m} for n, m in zip("${pnames}".split(), "${pmd5}".split())],
           "rebuilt": {$(for m in $MAPS; do printf '"%s": "%s", ' $m "${rebuilt[$m]//\"/}"; done)}}, open(sys.argv[1], "w"), indent=1)
EOF
$PY $S/inject.py $DOCS $LIVE $DOCS/test-site.json || die "inject.py failed"
(cd $ROOT/scripts && ../.venv/bin/python weblib.py pack $DOCS && ../.venv/bin/python weblib.py lists $DOCS) > $H/logs/pack.log 2>&1 ||
  { tail -5 $H/logs/pack.log; die "weblib.py pack / lists failed"; }
big=$(find $DOCS -type f -size +95M | head -1); [[ -z $big ]] || die "$big is over 95 MB"
say "4. site: $(du -sh $DOCS | cut -f1) in $DOCS"

# ---- 5. page-load check on a local server (the site's path, /streams-test/)
pages=(index.html); for m in $MAPS; do pages+=($m/stream_map.html $m/stream_map_3d.html $m/profiles.html); done
mkdir -p $H/serve; ln -sfn $DOCS $H/serve/${REPO#*/}
port=$(( 18000 + RANDOM % 2000 ))
$PY $ROOT/scripts/serve.py $port --bind 127.0.0.1 --directory $H/serve > $H/logs/server.log 2>&1 &   # byte ranges
srv=$!; sleep 1
say "5. page-load check (local, 375x812 and 1440x860)"
$PY $S/pagecheck.py ${pages/#/http://127.0.0.1:$port/${REPO#*/}/} | sed 's/^/   /'; pc=${pipestatus[1]}
kill $srv 2>/dev/null; srv=""
(( pc == 0 )) || [[ -n ${FORCE:-} ]] || die "a page has errors (above); nothing pushed (FORCE=1 pushes anyway)"

[[ -n ${NO_PUSH:-} ]] && { say "NO_PUSH: stopped before the push; the site is in $DOCS"; exit 0; }

# ---- 6. push: one commit, no history
msg="Test site $(pt): main $main$( (( ${#patches} )) && echo " + ${(j:, :)pnames}") on $MAPS"
(
  cd $SITE || exit 1
  git checkout -q --orphan next || exit 1
  git rm -r -q --cached . 2>/dev/null
  git add -A docs || exit 1
  git commit -q -m "$msg" || exit 1
  git branch -D -q gh-pages 2>/dev/null
  git branch -m gh-pages && git push -q -f origin gh-pages
) || die "the push failed"
say "6. pushed: $(git -C $SITE log --oneline -1 | cut -c1-110)"
cp $DOCS/test-site.json $H/state.json
say "   waiting for GitHub Pages to serve it ..."
t0=$(date +%s)
until curl -s --max-time 30 "${URL}test-site.json?nocache=$RANDOM" | grep -q "\"$deploy_id\""; do
  (( $(date +%s) - t0 > 900 )) && { say "   NOT served after 15 minutes: check the repo's Pages settings"; break; }
  sleep 15
done
say "   served after $(( $(date +%s) - t0 )) s; page-load check on the test site:"
$PY $S/pagecheck.py ${pages/#/$URL} | sed 's/^/   /'
say ""
say "TEST SITE: $URL"
for m in $MAPS; do say "  $m: ${URL}$m/stream_map.html  (3D: ${URL}$m/stream_map_3d.html) - $rebuilt[$m]"; done
say "  main $main; baseline $B; patches: $( (( ${#patches} )) && for i in {1..${#patches}}; do printf '%s (md5 %s) ' $pnames[$i] $pmd5[$i]; done || echo none)"
say "  log $LOG"
