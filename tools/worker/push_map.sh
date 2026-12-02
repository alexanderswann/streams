#!/bin/zsh
# Send a map built here (tools/worker/build_map.sh) to a scratch clone root on the Mac, by rsync over ssh: pull_map.sh
# turned around, for a Claude session on the laptop that runs the steps itself (2026-12-01). The same checks, the same
# copies, the same proof.
#   zsh ~/Fishing/tools/worker/push_map.sh <the Mac's ssh host> <area> <clone root on the Mac>
#   <clone root>  made on the Mac beforehand: scripts/baseline.sh clone <baseline> <root> (outside the project, no spaces)
# It stops, copying nothing, unless: this machine's build of <area> ended with exit 0 (data/worker_<area>.json;
# ALLOW_FAILED=1 takes one whose steps ran and whose check failed); nothing of <area> still runs here; the code here is
# exactly the Mac's main (EXPECT: another commit or ref, read in the Mac's project, e.g. origin/worker-setup), with no
# local changes; and on the Mac the clone root exists with its own scripts/, data/ and output/, outside the project,
# with nothing building in it.
# Then, to the Mac: data/raw/<area>/, data/derived/<area>/, output/<area>/ whole; data/outlines/<area>.* and <area>_*;
# the data/raw/_national files the clone lacks; data/{base,mid,late,checks}_<area>.log and data/worker_<area>.json;
# audit/tables/build_<area>/ as <clone root>/worker_checks/build_<area>/. A second pass with checksums proves the copies
# equal (VERIFY=0 leaves it out). Last, the clone's scripts/ become the Mac's main tree (the code that made the data).
#   env PUSH_SSH (default ssh), MAC_ROOT (default /Users/mac/Fishing), MAC_RSYNC (the Mac's rsync, if its own
#       openrsync won't talk to this one: e.g. /opt/homebrew/bin/rsync), EXPECT, VERIFY=0, ALLOW_FAILED=1
set -u
[[ -f ~/.config/fishing/worker.env ]] && source ~/.config/fishing/worker.env
R=${0:a:h:h:h}
PY=$R/.venv/bin/python
SSH=${PUSH_SSH:-ssh}
MR=${MAC_ROOT:-/Users/mac/Fishing}
host=${1:-}; area=${2:-}; dest=${3:-}
[[ -n $host && -n $area && -n $dest && $# == 3 ]] || { sed -n '2,8p' ${0:a}; exit 2; }
[[ $area =~ '^[a-z0-9_]+$' ]] || { echo "STOP: an area is a name like feather_yuba"; exit 2; }
[[ $area == adk_* ]] && { echo "STOP: the Adirondack maps are archived"; exit 2; }
[[ $dest == /* && $dest != *' '* ]] || { echo "STOP: give the Mac's clone root as an absolute path without spaces"; exit 2; }

# ---- the Mac's side
info=$($SSH $host zsh -s <<EOF
cd /
echo "main=\$(git -C $MR rev-parse --verify '${EXPECT:-main}^{commit}' 2>/dev/null)"
d=$dest
if [[ \$d == $MR || \$d == $MR/* ]]; then echo "dest=is inside the project $MR"
else
  bad=""
  for x in scripts data output; do [[ -d \$d/\$x && ! -L \$d/\$x ]] || bad="\$d/\$x is missing or a link (make it with scripts/baseline.sh clone)"; done
  echo "dest=\${bad:-ok}"
fi
n=0
for p in \$(pgrep -f 'run_[a-z_]+\.sh|[0-9][0-9][a-z]?_[a-z_]+\.py'); do
  [[ \$(lsof -a -p \$p -d cwd -Fn 2>/dev/null | sed -n 's/^n//p') == \$d/scripts ]] && n=\$((n + 1))
done
echo "busy=\$n"
EOF
) || { echo "STOP: could not reach $host with $SSH"; exit 1; }
val() { local l; for l in "${(@f)info}"; do [[ $l == $1=* ]] && { print -r -- "${l#$1=}"; return 0; }; done }
main=$(val main)
fail=()
[[ -n $main ]] || fail+=("the Mac has no commit ${EXPECT:-main} in $MR")
[[ $(val dest) == ok ]] || fail+=("on the Mac: $(val dest)")
(( $(val busy) == 0 )) || fail+=("a build runs in $dest on the Mac")

# ---- this side
cd $R || exit 1
head=$(git rev-parse HEAD)
[[ -n $main && $head == $main ]] || fail+=("the code here is ${head[1,9]}, the Mac's ${EXPECT:-main} is ${main[1,9]:-none}: build again on it")
[[ -z $(git status --porcelain --untracked-files=no -- scripts tools audit tests requirements.txt) ]] || fail+=("local changes here")
(( $(pgrep -f "(run_area|run_base|run_mid|run_late)\.sh.* $area( |\$)" | wc -l) == 0 )) || fail+=("$area is still building here")
j=data/worker_$area.json
if [[ ! -f $j ]]; then
  fail+=("no $j: $area was not built with build_map.sh")
else
  st=$($PY -c "import json, sys; d = json.load(open(sys.argv[1])); print(d['state'], d.get('exit', ''), d['commit']); [print(l) for l in d.get('summary', [])]" $j)
  echo "build: ${${(f)st}[1]}"; print -l -- ${${(f)st}[2,-1]} | sed 's/^/  /'
  read -r bstate bexit bcommit <<< "${${(f)st}[1]}"
  [[ $bcommit == $head ]] || fail+=("the build ran on ${bcommit[1,9]}, the code here is now ${head[1,9]}")
  if [[ $bstate == running ]]; then fail+=("the build has not ended")
  elif [[ $bexit != 0 ]]; then
    if [[ -n ${ALLOW_FAILED:-} ]] && grep -q '^steps: OK' <<< "$st"; then echo "  (its check failed; ALLOW_FAILED=1 takes it)"
    else fail+=("the build ended with exit $bexit (ALLOW_FAILED=1 takes one whose steps ran and whose check failed)"); fi
  fi
fi
(( ${#fail} )) && { print -l -- "STOP, nothing copied:" ${fail/#/  - }; exit 1; }

# ---- the data
RS=(rsync -a -e "$SSH" ${MAC_RSYNC:+--rsync-path=$MAC_RSYNC})
push() {   # push <label> <rsync args...>
  local out
  out=$("${RS[@]}" --out-format='%n' "${@:2}") || return 1
  echo "  $1: $(print -r -- "$out" | grep -v '/$' | grep -c .) file(s) sent"
}
$SSH $host mkdir -p $dest/data/raw/$area $dest/data/derived/$area $dest/output/$area $dest/data/outlines \
  $dest/data/raw/_national $dest/worker_checks || { echo "FAILED: mkdir on the Mac"; exit 1; }
echo "sending to $host:$dest"
for t_ in data/raw/$area data/derived/$area output/$area; do
  push $t_ --delete --exclude __pycache__ $R/$t_/ $host:$dest/$t_/ || { echo "FAILED: rsync of $t_"; exit 1; }
done
push "data/outlines ($area)" --include="$area.*" --include="${area}_*" --exclude='*' $R/data/outlines/ $host:$dest/data/outlines/ || exit 1
push "data/raw/_national (new only)" --ignore-existing --exclude __pycache__ $R/data/raw/_national/ $host:$dest/data/raw/_national/ || exit 1
push "logs and record" --include="base_$area.log" --include="mid_$area.log" --include="late_$area.log" \
  --include="checks_$area.log" --include="worker_$area.json" --exclude='*' $R/data/ $host:$dest/data/ || exit 1
if [[ -d audit/tables/build_$area ]]; then
  push "build check" --delete $R/audit/tables/build_$area/ $host:$dest/worker_checks/build_$area/ || exit 1
else
  echo "  build check: none here (CHECKS=0?)"
fi
if [[ ${VERIFY:-1} != 0 ]]; then
  left=0
  for t_ in data/raw/$area data/derived/$area output/$area; do
    n=$("${RS[@]}" -c --delete --dry-run --exclude __pycache__ --itemize-changes $R/$t_/ $host:$dest/$t_/) ||
      { echo "  VERIFY: rsync failed on $t_"; left=1; continue; }
    n=$(print -r -- "$n" | grep -c .)
    (( n )) && { echo "  VERIFY: $t_ differs in $n item(s) after the copy"; left=1; }
  done
  (( left )) && { echo "STOP: the copy is not equal to this machine's; run again"; exit 1; }
  echo "verified: the three trees on the Mac equal this machine's, by checksum"
fi

# ---- the clone's code: the Mac's tree of that commit
$SSH $host zsh -s <<EOF || { echo "FAILED: setting $dest/scripts to ${main[1,9]} on the Mac"; exit 1; }
set -e
t=\$(mktemp -d -t push_map)
git -C $MR archive $main scripts | tar -x -C \$t
rsync -a --delete --exclude __pycache__ \$t/scripts/ $dest/scripts/
rm -rf \$t
EOF
echo "clone scripts/ on the Mac = ${main[1,9]}"
cat <<EOF

sent: $host:$dest holds $area as built here (${main[1,9]}).
The build check: $dest/worker_checks/build_$area/PREHANDOFF.md
Next, on the Mac (the overview session):
  zsh $MR/scripts/run_promote.sh map $dest $area --label worker_${area}_$(date +%m%d) --from 02f_known_falls --dry-run
then the same without --dry-run, then the rebuild from 02f_known_falls (promote.py's map mode takes data/ only).
EOF
