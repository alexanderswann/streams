#!/bin/zsh
# Bring a map built on the Linux build machine (tools/worker/build_map.sh; README.md) into a scratch clone root on the
# Mac, for promote.py's map mode (2026-12-01).
#   zsh /Users/mac/Fishing/tools/worker/pull_map.sh <ssh host> <area> <clone root>
#   <ssh host>    the worker as ssh knows it (a Host in ~/.ssh/config, or user@address)
#   <clone root>  a scratch root made for this: scripts/baseline.sh clone <baseline> <root> (outside the project)
# It stops, copying nothing, unless: the worker's build of <area> has ended with exit 0 (data/worker_<area>.json;
# ALLOW_FAILED=1 takes a build whose steps ran but whose check failed: the PREHANDOFF.md says why); nothing of <area>
# still runs there; the worker's code is exactly the Mac's main (its HEAD is main's commit, with no local changes); and
# nothing builds in the clone root.
# Then, by rsync over ssh (only what differs travels; a second pass with checksums proves the copies equal, VERIFY=0
# leaves it out):
#   data/raw/<area>/, data/derived/<area>/, output/<area>/       whole (files the clone had there and the worker hasn't go)
#   data/outlines/<area>.* and <area>_*                          the area's outline files
#   data/raw/_national/                                          files the clone lacks only (the NHD units, PRISM, ...
#                                                                the worker downloaded); a file both have stays
#   data/{base,mid,late,checks}_<area>.log, data/worker_<area>.json    the build's logs and record
#   audit/tables/build_<area>/ -> <clone root>/worker_checks/build_<area>/   the worker's build check (PREHANDOFF.md)
# and the clone's scripts/ become main's committed tree (the code that made the data), so promote.py reads the clone as
# main's. It ends with the overview's next command (run_promote.sh map ... --dry-run first).
#   env PULL_SSH (default ssh: the command rsync and the checks reach the worker with), VERIFY=0, ALLOW_FAILED=1,
#       EXPECT (default main: the commit or ref the worker's code must be, e.g. origin/worker-setup in a branch test)
# The usual way is the other: the laptop sends (push_map.sh, into the inbox) and the Mac takes it in (receive_map.sh).
set -u
source ${0:a:h:h:h}/scripts/oscompat.sh       # os_cwd; FISHING_ROOT (/Users/mac/Fishing on the Mac)
P=$FISHING_ROOT
SSH=${PULL_SSH:-ssh}
host=${1:-}; area=${2:-}; dest=${3:+${3:A}}
[[ -n $host && -n $area && -n $dest && $# == 3 ]] || { sed -n '2,8p' ${0:a}; exit 2; }
[[ $area =~ '^[a-z0-9_]+$' ]] || { echo "STOP: an area is a name like feather_yuba"; exit 2; }
[[ $area == adk_* ]] && { echo "STOP: the Adirondack maps are archived"; exit 2; }
[[ $dest == $P || $dest == $P/* ]] && { echo "STOP: $dest is inside the project; use a scratch clone root"; exit 2; }
for d in scripts data output; do
  [[ -d $dest/$d && ! -L $dest/$d ]] || { echo "STOP: $dest/$d is missing or a link (make the root with scripts/baseline.sh clone)"; exit 2; }
done
for p in $(pgrep -f 'run_[a-z_]+\.sh|[0-9][0-9][a-z]?_[a-z_]+\.py'); do
  [[ $(os_cwd $p) == $dest/scripts ]] && { echo "STOP: a build runs in $dest (pid $p)"; exit 1; }
done
main=$(git -C $P rev-parse --verify "${EXPECT:-main}^{commit}") || exit 1

# ---- the worker's state
info=$($SSH $host sh -s <<EOF
[ -f ~/.config/fishing/worker.env ] && . ~/.config/fishing/worker.env
R=\${FISHING_ROOT:-\$HOME/Fishing}
echo "root=\$R"
echo "head=\$(git -C "\$R" rev-parse HEAD 2>/dev/null)"
echo "dirty=\$(git -C "\$R" status --porcelain --untracked-files=no -- scripts tools audit tests requirements.txt 2>/dev/null | wc -l)"
echo "running=\$(pgrep -f "(run_area|run_base|run_mid|run_late)\.sh.* $area( |\$)" | wc -l)"
[ -f "\$R/data/worker_$area.json" ] && echo "json=\$(tr -d '\n' < "\$R/data/worker_$area.json")"
EOF
) || { echo "STOP: could not reach $host with $SSH"; exit 1; }
val() { local l; for l in "${(@f)info}"; do [[ $l == $1=* ]] && { print -r -- "${l#$1=}"; return 0; }; done }   # val <key>: its value
R=$(val root); head=$(val head); json=$(val json)
[[ -n $R && -n $head ]] || { echo "STOP: no project on $host (setup_worker.sh)"; print -r -- $info; exit 1; }
echo "worker $host: $R, code ${head[1,9]}"
fail=()
[[ $head == $main ]] || fail+=("the worker's code is ${head[1,9]}, the Mac's main is ${main[1,9]}: build again on main")
(( $(val dirty) == 0 )) || fail+=("the worker's project has local changes")
(( $(val running) == 0 )) || fail+=("$area is still building there (build_map.sh status $area)")
if [[ -z $json ]]; then
  fail+=("no data/worker_$area.json there: $area was not built with build_map.sh")
else
  st=$($P/.venv/bin/python -c "import json, sys; d = json.loads(sys.argv[1]); print(d['state'], d.get('exit', ''), d['commit']); [print(l) for l in d.get('summary', [])]" "$json")
  echo "build: ${${(f)st}[1]}"; print -l -- ${${(f)st}[2,-1]} | sed 's/^/  /'
  read -r bstate bexit bcommit <<< "${${(f)st}[1]}"
  [[ $bcommit == $main ]] || fail+=("the build ran on ${bcommit[1,9]}, not main ${main[1,9]}")
  if [[ $bstate == running ]]; then fail+=("the build has not ended")
  elif [[ $bexit != 0 ]]; then
    if [[ -n ${ALLOW_FAILED:-} ]] && grep -q '^steps: OK' <<< "$st"; then echo "  (its check failed; ALLOW_FAILED=1 takes it)"
    else fail+=("the build ended with exit $bexit (ALLOW_FAILED=1 takes one whose steps ran and whose check failed)"); fi
  fi
fi
(( ${#fail} )) && { print -l -- "STOP, nothing copied:" ${fail/#/  - }; exit 1; }

# ---- the clone's code: main's tree
t=$(os_mktemp_d pull_map)
git -C $P archive $main scripts | tar -x -C $t || exit 1
rsync -a --delete --exclude __pycache__ $t/scripts/ $dest/scripts/ && rm -rf $t
echo "clone scripts/ = main ${main[1,9]}"

# ---- the data
RS=(rsync -a -e "$SSH")
pull() {   # pull <label> <rsync args...>
  local out
  out=$("${RS[@]}" --out-format='%n' "${@:2}") || return 1
  echo "  $1: $(print -r -- "$out" | grep -v '/$' | grep -c .) file(s) copied"
}
echo "copying from $host:$R"
mkdir -p $dest/data/raw/$area $dest/data/derived/$area $dest/output/$area $dest/data/outlines $dest/data/raw/_national $dest/worker_checks
for t_ in data/raw/$area data/derived/$area output/$area; do
  pull $t_ --delete --exclude __pycache__ $host:$R/$t_/ $dest/$t_/ || { echo "FAILED: rsync of $t_"; exit 1; }
done
pull "data/outlines ($area)" --include="$area.*" --include="${area}_*" --exclude='*' $host:$R/data/outlines/ $dest/data/outlines/ || exit 1
pull "data/raw/_national (new only)" --ignore-existing --exclude __pycache__ $host:$R/data/raw/_national/ $dest/data/raw/_national/ || exit 1
pull "logs and record" --include="base_$area.log" --include="mid_$area.log" --include="late_$area.log" \
  --include="checks_$area.log" --include="worker_$area.json" --exclude='*' $host:$R/data/ $dest/data/ || exit 1
pull "build check" --delete $host:$R/audit/tables/build_$area/ $dest/worker_checks/build_$area/ 2>/dev/null ||
  echo "  build check: none there (CHECKS=0?)"

# ---- proof: a second pass with checksums finds nothing to copy
if [[ ${VERIFY:-1} != 0 ]]; then
  left=0
  for t_ in data/raw/$area data/derived/$area output/$area; do
    n=$("${RS[@]}" -c --delete --dry-run --exclude __pycache__ --itemize-changes $host:$R/$t_/ $dest/$t_/) ||
      { echo "  VERIFY: rsync failed on $t_"; left=1; continue; }
    n=$(print -r -- "$n" | grep -c .)
    (( n )) && { echo "  VERIFY: $t_ differs in $n item(s) after the copy"; left=1; }
  done
  (( left )) && { echo "STOP: the copy is not equal to the worker's; run again"; exit 1; }
  echo "verified: the three trees equal the worker's, by checksum"
fi
du -sh $dest/data/raw/$area $dest/data/derived/$area $dest/output/$area | awk '{printf "  %s %s\n", $1, $2}'
cat <<EOF

ready: $dest holds $area as built on $host (main ${main[1,9]}).
The build check from the worker: $dest/worker_checks/build_$area/PREHANDOFF.md
Next (the overview session):
  zsh $P/scripts/run_promote.sh map $dest $area --label worker_${area}_$(date +%m%d) --from 02f_known_falls --dry-run
then the same without --dry-run, then the rebuild it names (run_area.sh $area 02f_known_falls, or batch.sh).
promote.py's map mode takes data/ only. The worker's base steps (00_area to 04b_bigcreek_steps: DEM, hydrology,
drops) write only data/, so the Mac rebuilds from 02f_known_falls, the first step that writes output/.
EOF
