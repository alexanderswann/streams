#!/bin/zsh
# Put a received map's output into the project's output/ for a wave publish (the laptop builds, the Mac publishes:
# the user's "In waves", 2026-12-18). Kept here since 2026-12-23: it lived in a session scratchpad, which was wiped.
#   zsh tools/overview/wave_output.sh <label> [keep:<area> ...] <wave area>=<clone root> ...
# Each wave area's output/<area> comes from <clone root>/output/<area> (cp -c -R -p: an APFS clone, exact times kept,
# which the publish gate matches). keep:<area> leaves that map as it is. Any other map goes back to the baseline copy
# (BASELINE, default the newest baselines/pub_*). Replaced trees move to baselines/.promote_undo/<label>/, never deleted.
set -u
P=${0:a:h:h:h}; label=${1:?label}; shift
B=${BASELINE:-$P/baselines/$(python3 $P/scripts/baselines.py $P/baselines)}
U=$P/baselines/.promote_undo/$label; mkdir -p $U || exit 1
typeset -A wave keep
for w in "$@"; do if [[ $w == keep:* ]]; then keep[${w#keep:}]=1; else wave[${w%%=*}]=${w#*=}; fi; done
for a in $($P/.venv/bin/python $P/tools/overview/areas.py); do
  [[ -n ${keep[$a]:-} ]] && { echo "$a: kept as it is (published)"; continue; }
  if [[ -n ${wave[$a]:-} ]]; then src=${wave[$a]}/output/$a; else src=$B/output/$a; fi
  [[ -d $src ]] || { echo "STOP: no $src"; exit 1; }
  if [[ -z ${wave[$a]:-} ]] && diff -rq $src $P/output/$a > /dev/null 2>&1; then echo "$a: already the live copy"; continue; fi
  [[ -e $U/$a ]] && { echo "STOP: $U/$a exists"; exit 1; }
  mv $P/output/$a $U/$a && cp -c -R -p $src $P/output/$a || { echo "FAILED at $a"; exit 1; }
  echo "$a: output from ${wave[$a]:-the baseline $B} (old one in $U/$a)"
done
