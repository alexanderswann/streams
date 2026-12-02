#!/bin/zsh
# Launch a session's test run on a scratch clone (2026-12-01, the user's "apply all" on the session rules): every test
# build goes through here, so the publish guard and the build slots know it is a test, wherever the clone lives.
#   zsh /Users/mac/Fishing/scripts/scratchrun.sh <clone root> <command ...>
# <clone root> is a scratch root (baseline.sh clone ... <root>) outside /Users/mac/Fishing, with its own data/ and
# output/ (no links into the project). The command runs in <root>/scripts under a build slot (a scratch ticket), with
# this script staying as its parent: publish_site.sh's guard finds "scratchrun.sh <root>" among a run's parents and lets
# it go when its working folder is inside that root (the root is given absolute, so the guard reads it). Example:
#   zsh /Users/mac/Fishing/scripts/scratchrun.sh /private/tmp/.../scratchpad/root ./run_area.sh la 06_map
set -u
(( $# >= 2 )) || { sed -n '2,10p' ${0:a}; exit 2; }
root=${1:A}; shift
source ${0:a:h}/oscompat.sh       # FISHING_ROOT: /Users/mac/Fishing on the Mac, ~/Fishing on a Linux worker
[[ $root == /* && $root != *' '* ]] || { echo "scratchrun: give the root as an absolute path without spaces"; exit 2; }
P=$FISHING_ROOT
[[ $root == $P || $root == $P/* ]] && { echo "scratchrun: $root is inside the project; use a scratch clone"; exit 2; }
[[ -d $root/scripts ]] || { echo "scratchrun: $root has no scripts/ (not a scratch root)"; exit 2; }
for d in data output; do
  [[ -L $root/$d ]] && { echo "scratchrun: $root/$d is a link; a scratch root holds its own copy (baseline.sh clone)"; exit 2; }
  [[ -e $root/$d && ${root}/$d(:A) == $P/* ]] && { echo "scratchrun: $root/$d resolves into the project"; exit 2; }
done
cd $root/scripts || exit 1
zsh $P/scripts/buildslot.sh run "$@"     # not exec: this process stays as the parent the guard looks for
