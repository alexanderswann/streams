#!/bin/zsh
# Put the maps into a local copy of the site branch of github.com/alexanderswann/streams (branch gh-pages, folder
# docs/, which GitHub Pages serves at https://alexanderswann.github.io/streams/), and commit them there. Until
# 2026-11-22 the maps lived in the streams/ folder of the user's own site repo (alexanderswann.github.io); the user
# moved them to their own repo that night, code on main and the site on gh-pages, at the same address.
#   ./publish_site.sh          commit only; the last lines say how to publish
#   ./publish_site.sh push [now]   commit and push, which puts it live (owner's standing OK, 2026-11-19; the login is a
#                              fine-grained token in the Mac's keychain for alexanderswann.github.io and streams, and
#                              it expires: when the push is refused, the owner renews it and pushes once from a
#                              terminal)
#   PUBLISH_ONLY="or_cascades" ./publish_site.sh ...   only these maps change; every other map's folder stays exactly as
#                              it is on the live site (a wave: a map goes out once it passes, 2026-12-24). The build
#                              gate judges every file that changes, as always; a map it would refuse simply isn't sent.
#                              PUBLISH_ONLY=none: no map, only the site's own files (index.html, lib/, sw.js ...)
#   SLIM_LIVE=1 with PUBLISH_ONLY   the other maps too give up their whole data files (map3d_data.js, map3d_layers.js)
#                              for export_data.json, made from the live files themselves: once, 2026-12-25, for space;
#                              the gate passes such a map only when that is all that changes in it, to the byte
#   KEEP_OLD_DATA=1            the maps sent keep the two beside export_data.json (weblib.pack)
#   docs/index.html                     the map of all areas (13_overview.py)
#   docs/preview.jpg                    the card shown when the link is sent in iMessage etc. (15_preview.py, run by hand)
#   docs/<area>/                        that area's 2D map, 3D map and data, creek profiles, hillshades, its build
#                                       stamp (build_stamp.json: which committed code made each file), and
#                                       offline.json (its files with sizes and hashes, for "Save for offline"); the
#                                       big files (weblib.GZ: the maps' data and scripts) as <name>.gz, which the pages
#                                       unpack (lib/streams/load.js; since 2026-11-25, for GitHub Pages' 1 GB limit).
#                                       Not the two whole data files, map3d_data.js and map3d_layers.js: what the site
#                                       reads of them is export_data.json.gz (exportdata.py; since 2026-12-25), and the
#                                       two of each published map are kept in publish/site-data for the audits
#   docs/sw.js, offline.js, manifest.webmanifest, icons/, lib/   the web app that keeps maps for use with no connection
#                                       and the libraries the pages load (weblib.py; 13_overview.py puts them in output/)
#   docs/offline.json                   the files at the root a saved area keeps too (the map of all areas, the credits
#                                       page, offline.js, the manifest)
# The copy lives in publish/streams-site (ignored by this project's git). Nothing outside docs/ is added, changed or
# removed (the site branch holds only the site), and the script stops if its commit would touch anything else. No .nojekyll either: GitHub's Jekyll step copies these
# files as they are (none starts with front matter, none has a name starting with _ or .).
# A push goes up area by area (see the push section below), and after it the phone copies are rebuilt from the same
# maps: the one-file map (14_portable.py) and phone/ (phone_sync.sh), so the phone and the website match (2026-11-20).
cd /Users/mac/Fishing
PY=.venv/bin/python
SITE=publish/streams-site
DEST=$SITE/docs
KEEP=publish/site-data        # the whole data files of the published maps, by their sha1 (audit/scripts/sitefile.py)
# Never while maps are being built, in this session or another: on 2026-11-19 a push picked up maps another
# session was still rebuilding and had not checked. Two tests, since a build pauses between its steps: no pipeline
# step or run_*.sh driver running, and nothing in output/ written in the last 15 minutes.
# With "now" (maps just built and checked), test runs launched from a session's scratchpad folder don't count, unless
# they run a step that writes published files (03_hydrology, 06_map, 06p_pages, 12_profiles, 13_overview, 15_preview)
# or are a run_*.sh driver from scripts/. On 2026-11-20 scratch-only lake checks kept stopping checked publishes, which were
# then copied by hand, around every guard here.
scratch_run() {   # pid: true when the process or one of its parents runs a script kept in a scratchpad folder
  local p=$1 c
  while [[ -n $p && $p -gt 1 ]]; do
    c=$(ps -o command= -p $p 2>/dev/null)
    [[ $c =~ '/scratchpad/[^ ]*\.(sh|py)' ]] && return 0
    p=$(ps -o ppid= -p $p 2>/dev/null | tr -d ' ')
  done
  return 1
}
# scratchrun.sh's test runs (2026-12-01): a process with scratchrun.sh <root> among its parents, the root outside the
# project and the process's working folder inside it, builds only that clone, whatever step it runs
clone_run() {    # pid
  local p=$1 c r cwd self=1
  cwd=$(lsof -a -p $1 -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')
  while [[ -n $p && $p -gt 1 ]]; do
    c=$(ps -o command= -p $p 2>/dev/null)
    if [[ $c =~ '/scripts/scratchrun\.sh +([^ ]+)' ]]; then
      r=$match[1]
      [[ $r != /Users/mac/Fishing && $r != /Users/mac/Fishing/* ]] || return 1
      (( self )) && return 0      # the launcher itself, or a wrapper around it (caffeinate, nice): it builds nothing
      [[ -n $cwd && ( $cwd == $r || $cwd == $r/* ) ]]; return
    fi
    self=0
    p=$(ps -o ppid= -p $p 2>/dev/null | tr -d ' ')
  done
  return 1
}
busy=""
for pid in $(pgrep -f 'run_[a-z_]+\.sh|[0-9][0-9][a-z]?_[a-z_]+\.py'); do
  cmd=$(ps -o command= -p $pid 2>/dev/null) || continue
  # a Claude session's tool shell (zsh/bash -c "source ~/.claude/shell-snapshots/..."): it only launches commands, and
  # its text names steps it writes into scripts or waits on; a step it starts runs as a process of its own, judged here
  # (2026-12-01: such a shell, waiting on a frozen build slot, held batch 3's publish while the freeze held it)
  [[ $cmd =~ '^/bin/(zsh|bash) -c source [^ ]*/\.claude/shell-snapshots/' ]] && continue
  # another project's script that only shares the name pattern (2026-12-01: ERCOT's run_user_pulls.sh held a
  # publish): neither its command nor its folder names this project or a clone of it, so it can't write output/
  if [[ ! ${(L)cmd} =~ fishing ]]; then
    pcwd=$(lsof -a -p $pid -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')
    [[ -n $pcwd && ! ${(L)pcwd} =~ fishing ]] && continue
  fi
  clone_run $pid && continue
  if [[ $2 == now && ! $cmd =~ '(03_hydrology|06_map|06p_pages|12_profiles|13_overview|15_preview)\.py' &&
        ! $cmd =~ '(^| )(\./|[^ ]*/Fishing/scripts/)run_[a-z_0-9]+\.sh' ]]; then
    scratch_run $pid && continue
  fi
  busy="$pid ${cmd[1,120]}"; break
done
[[ -n $busy ]] && { echo "STOP: a build is running ($busy). Publish when it has finished and the maps are checked."; exit 1; }
fresh=$(find output -type f -mmin -15 ! -name index.html ! -name overview.pmtiles ! -name stream_maps_all.html | head -1)
# "now" as the second word skips this wait, for maps that were just built and have been checked (the owner said
# "push it now" on 2026-11-19 after the hydrology rebuild); the running-build test above still applies, except to
# scratch test runs
[[ -n $fresh && $2 != now ]] && { echo "STOP: $fresh was written in the last 15 minutes; a build may be under way. Check the maps, then publish (or: push now)."; exit 1; }
if [[ ! -d $SITE/.git ]]; then
  mkdir -p publish
  git clone -q -b gh-pages https://github.com/alexanderswann/streams.git $SITE || exit 1
fi
git -C $SITE pull -q --ff-only 2>/dev/null
$PY scripts/13_overview.py || exit 1
rm -rf $DEST
mkdir -p $DEST
cp output/index.html output/overview.pmtiles $DEST/ || exit 1      # the map of all areas: its page and its tiles
[[ -f output/preview.jpg ]] && cp output/preview.jpg $DEST/
[[ -f output/credits.html ]] && cp output/credits.html $DEST/      # where the data comes from (credits.py, by 13_overview.py)
for a in $($PY -c "import sys; sys.path.insert(0, 'scripts'); import config; print(' '.join(config.AREAS))"); do
  [[ -f output/$a/stream_map.html ]] || continue
  mkdir -p $DEST/$a
  # map.pmtiles, detail.pmtiles, map3d_core.js, index.js, land.pmtiles, land_core.js, names.js: the maps' vector tiles and
  # what goes with them (tiles.py). The pages read no land_data.js or parcels_data.js since (land.pmtiles holds them), nor
  # map3d_data.js, map3d_layers.js or routes_data.js. The first two are copied for weblib.py pack, below, which makes
  # export_data.json of them ("Export for Gaia GPS / onX") and takes them off the site.
  # relief.pmtiles: the "DEM color relief" overlay as tiles (tiles.py relief()), in place of each range's hillshade.png
  for f in stream_map.html stream_map_3d.html map3d_data.js map3d_layers.js routes_data.js coverage_data.js profiles.html map.pmtiles detail.pmtiles map3d_core.js index.js land.pmtiles land_core.js relief.pmtiles names.js today_data.js public.pmtiles public_core.js streets.pmtiles facts.js build_stamp.json; do
    [[ -f output/$a/$f ]] && cp output/$a/$f $DEST/$a/$f
  done
  # the creek profiles' files (12_profiles.py: profiles_index.js and one per range; profiles_data.js before 2026-12-01)
  for f in output/$a/profiles_*.js(N); do cp $f $DEST/$a/; done
done
# the web app (weblib.py): the service worker, the offline code, the manifest, the icons and the pages' libraries; then
# each area's list of the files its folder now holds (<area>/offline.json, read by "Save for offline"), made last (below)
# so that any file a step adds to an area's folder is in it, and the root's (offline.json: the files there a saved area
# keeps too). The build gate below reads these as the web app's: their code (scripts/web/, weblib.py) committed
for f in sw.js offline.js manifest.webmanifest; do cp output/$f $DEST/$f || exit 1; done
cp -R output/lib output/icons $DEST/ || exit 1
# >>> only the named maps (tests/test_publish_only.py runs this part)
if [[ -n ${PUBLISH_ONLY:-} ]]; then
  only=(${=PUBLISH_ONLY:#none})
  for a in $only; do [[ -d $DEST/$a ]] || { echo "STOP: PUBLISH_ONLY names $a, and there is no such map to publish"; exit 1; }; done
  for d in $DEST/*(/N:t); do
    [[ $d == (lib|icons) ]] || (( ${only[(Ie)$d]} )) && continue
    rm -rf $DEST/$d
    if git -C $SITE cat-file -e origin/gh-pages:docs/$d 2>/dev/null; then git -C $SITE checkout -q origin/gh-pages -- docs/$d || exit 1
    else echo "NOTE: $d is not on the live site yet and stays off it"; fi
  done
  echo "publishing only: ${only:-no map} (every other map as it is on the live site)"
fi
# <<<
# the areas' whole data files into export_data.json, then their big files as <name>.gz (weblib.GZ; the pages unpack
# them), before the lists, which then name the .gz files. A map put back from the live site is packed already: only
# SLIM_LIVE=1 changes it (above)
SLIM_LIVE=${SLIM_LIVE:-} $PY scripts/weblib.py pack $DEST $KEEP || exit 1
# the lists of every map, those put back too: a list names the shared files (lib/) by their hashes, and with an older
# publish's hashes "Save for offline" stops at the first file that changed since. The same bytes where nothing did
$PY scripts/weblib.py lists $DEST || exit 1
# every file the pages and their code ask for is on the site (2026-12-25)
$PY audit/scripts/site_files.py $DEST || { echo "STOP: the pages ask for files the site would not have (above)"; exit 1; }
big=$(find $DEST -type f -size +95M | head -1)
[[ -n $big ]] && { echo "STOP: $big is over 95 MB; GitHub refuses files over 100 MB"; exit 1; }
hid=$(find $DEST \( -name '_*' -o -name '.*' \) | head -1)
[[ -n $hid ]] && { echo "STOP: $hid starts with _ or . ; GitHub Pages would not serve it"; exit 1; }
git -C $SITE add -A docs
out=$(git -C $SITE diff --cached --name-only | grep -v '^docs/' | head -1)
[[ -n $out ]] && { echo "STOP: the commit would touch $out, outside docs/"; exit 1; }
# The build gate (the new-area plan's B9, 2026-11-23; the user's OK: "Yes, refuse"). It only adds refusals: every map
# file this publish changes against the live site must come from a recorded step run on committed code, newer than
# every step before it, with no failed step and the standing checks passed on these very maps (scripts/build_stamp.py
# says each reason; the build stamps are written by the steps themselves)
git -C $SITE diff --cached --name-only origin/gh-pages -- docs | $PY scripts/build_stamp.py gate ||
  { echo "STOP: the build gate refused this publish (the REFUSED lines above); nothing was committed or pushed"; exit 1; }
if git -C $SITE diff --cached --quiet; then
  echo "nothing new to commit in $SITE"
else
  git -C $SITE commit -q -m "Stream maps: ${PUBLISH_ONLY:-all areas} ($(date '+%Y-%m-%d'))" || exit 1
fi
$PY scripts/weblib.py prune $DEST $KEEP
du -sh $DEST | awk '{print "docs/ is", $1}'
git -C $SITE log --oneline | head -2
if [[ $1 == push ]]; then
  out=$(git -C $SITE diff --name-only origin/gh-pages HEAD | grep -v '^docs/' | head -1)
  [[ -n $out ]] && { echo "STOP: not pushed, $out is outside docs/"; exit 1; }
  # -- push, area by area --
  # Packing a push, git sends a changed file as a difference from its last version only when it finds that version,
  # and it looks for just one file of each name: every area's files have the same names, so a full republish went up
  # nearly whole (134 MB at 10:35 and 85 MB at 12:43 on 2026-11-20, for about 5 MB of real change). So the areas go up
  # one per push, to a temporary branch (publish-upload) that GitHub Pages doesn't build: each step is the site as it
  # stands plus one more area from the new commit. The last area goes in the same push as gh-pages, whose commit then
  # costs nothing more (git counts as already sent only what the steps of that same push lead from); the site builds
  # once, the temporary branch is deleted, and gh-pages' history is the same as with one push.
  base=$(git -C $SITE rev-parse origin/gh-pages)
  if [[ $base == $(git -C $SITE rev-parse HEAD) ]]; then
    echo "Nothing to push: the live site already has these maps"
    exit 0
  fi
  idx=$(mktemp -t publish_index) || exit 1
  trap 'rm -f $idx' EXIT
  GIT_INDEX_FILE=$idx git -C $SITE read-tree $base || exit 1
  parts=($(git -C $SITE diff --name-only $base HEAD | awk -F/ '{print (NF > 2 ? $1 "/" $2 : $0)}' | sort -u))
  step=$base
  for p in $parts; do
    GIT_INDEX_FILE=$idx git -C $SITE restore --staged --source=HEAD -- $p || exit 1
    step=$(git -C $SITE commit-tree $(GIT_INDEX_FILE=$idx git -C $SITE write-tree) -p $step -m "Upload step: $p") || exit 1
    if [[ $p != $parts[-1] ]]; then
      GIT_TERMINAL_PROMPT=0 git -C $SITE push -q origin "+${step}:refs/heads/publish-upload" ||
        { echo "NOT PUSHED: the upload of $p was refused (see above; the saved GitHub login?); gh-pages is unchanged"; exit 1; }
    fi
  done
  [[ $(git -C $SITE rev-parse "${step}^{tree}") == $(git -C $SITE rev-parse "HEAD^{tree}") ]] ||
    { echo "STOP: the upload steps don't add up to the commit; gh-pages not pushed"; exit 1; }
  GIT_TERMINAL_PROMPT=0 git -C $SITE push origin "+${step}:refs/heads/publish-upload" gh-pages ||
    { echo "NOT PUSHED: the saved GitHub login was refused"; exit 1; }
  GIT_TERMINAL_PROMPT=0 git -C $SITE push -q origin --delete publish-upload ||
    echo "NOTE: the temporary branch is still on GitHub: git -C /Users/mac/Fishing/$SITE push origin --delete publish-upload"
  # -- end of push --
  echo "Pushed. Live in a minute or two at https://alexanderswann.github.io/streams/"
  echo "For the other sessions, freeze this build once nothing runs: scripts/baseline.sh make <name>"
  # the phone copies follow what was just published: the one-file map, then phone/
  { $PY scripts/14_portable.py > /dev/null && zsh scripts/phone_sync.sh | tail -1; } ||
    echo "NOTE: the phone copies were not refreshed; run 14_portable.py and phone_sync.sh"
else
  echo "Ready. To publish:  scripts/publish_site.sh push   (uploads area by area, then refreshes the phone copies)"
  echo "Then it is at https://alexanderswann.github.io/streams/"
fi
