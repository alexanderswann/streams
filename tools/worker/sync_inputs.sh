#!/bin/zsh
# Copy the build inputs no build step downloads (tools/worker/inputs.txt) from the Mac to this build machine, over the
# LAN, and check them by checksum (2026-12-16). The laptop's maps can stand in for the Mac's only when they read the
# same inputs; receive_map.sh on the Mac refuses a map whose inputs differ from the Mac's.
#   zsh ~/Fishing/tools/worker/sync_inputs.sh <the Mac's ssh host> [area ...]    copy what differs, then verify
#   zsh ~/Fishing/tools/worker/sync_inputs.sh verify <the Mac's ssh host> [area ...]   verify only, copy nothing
#   zsh ~/Fishing/tools/worker/sync_inputs.sh list [area ...]     the entries: key, path here, path on the Mac
#   zsh ~/Fishing/tools/worker/sync_inputs.sh hash [area ...]     JSON {file: [size, sha256]} of the inputs here
# Areas: default every map in config.py's AREAS. Runs on the laptop; on the Mac it only reads: rsync's sender, through
# the read-only key "fishing-laptop-inputs" (tools/worker/mac/fishing-inputs-readonly.sh; README.md "Inputs from the
# Mac"). The Mac's files are never written, moved or deleted.
# Copy: one rsync per entry, -c (whole-file checksums decide what is sent, not sizes and times), --partial (a big file
# cut off goes on from where it stopped when run again), so running it again after a drop just finishes the job.
# A folder entry is made equal to the Mac's (--delete); every file here it replaces or removes is kept first, as a hard link,
# in ~/fishing-inputs-old/<time>/ (nothing here is lost). An entry the Mac doesn't have is moved there too.
# An entry marked copy-only (a history the builds here add to) is only added to: files the Mac has and this machine
# lacks come over; a file here is never replaced, removed or moved, also when the Mac has no such folder (2026-12-25:
# the laptop held the only copy of data/raw/_national/stock_archive, and a copy run would have moved it away).
# Verify: rsync -c -n (checksums on both machines, nothing copied) must list no difference; then the sha256 of every
# input here goes to ~/.config/fishing/inputs_synced.json (when, the Mac, the areas, the files).
# It stops, copying nothing, while a build runs here (inputs changed under a running build would mix two states), when
# the copy would leave under 40 GB free, or when the Mac refuses (the key is not installed yet: README.md).
# The Mac's ssh host: user@address (mac@192.168.1.71), not the ssh config's alias, which names the other key. The Mac's
# host key is the one already trusted for that alias (MAC_ALIAS, default mac: its HostKeyAlias or HostName in the ssh
# config), so another address of the Mac on another network is no new host; an unknown host key is refused.
#   env SYNC_SSH (default: ssh -F /dev/null -i ~/.ssh/fishing_inputs -o IdentitiesOnly=yes -o BatchMode=yes), RSYNC,
#   MIN_FREE_GB (default 40), SYNC_ROOT (default this script's checkout), SYNC_DRIVE=1 (the external drive's files too)
set -u
WORKER_ENV=${WORKER_ENV:-$HOME/.config/fishing/worker.env}     # another checkout beside a running build: its own settings file
[[ -f $WORKER_ENV ]] && source $WORKER_ENV
R=${SYNC_ROOT:-${0:a:h:h:h}}       # the checkout whose inputs these are (SYNC_ROOT: this script run from elsewhere)
export FISHING_ROOT=$R              # inputs.py's "here": this checkout, never ~/Fishing by default while another map builds there
source $R/scripts/oscompat.sh       # os_cwd
PY=$R/.venv/bin/python
LIST=$R/tools/worker/inputs.txt
RS=${RSYNC:-rsync}
# -F /dev/null: not the ssh config's "mac" entry, whose key is the inbox-only one (the Mac would refuse every read)
# the name the Mac's host key is trusted under here ("" when the ssh config has no such alias: the address itself then)
trusted=$(ssh -G ${MAC_ALIAS:-mac} 2>/dev/null | awk -v m=${MAC_ALIAS:-mac} '$1 == "hostkeyalias" {a = $2} $1 == "hostname" {h = $2}
  END {if (a != "" && a != "none") print a; else if (h != m) print h}')
SSH=${SYNC_SSH:-ssh -F /dev/null -i $HOME/.ssh/fishing_inputs -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes${trusted:+ -o HostKeyAlias=$trusted}}
OLD=$HOME/fishing-inputs-old/$(date +%Y%m%d_%H%M%S)
MIN_FREE_GB=${MIN_FREE_GB:-40}

mode=copy
[[ ${1:-} == (verify|list|hash) ]] && { mode=$1; shift; }
host=""
[[ $mode == (copy|verify) ]] && { host=${1:-}; shift 2>/dev/null; [[ -n $host ]] || { sed -n '5,9p' ${0:a}; exit 2; }; }
areas=("$@")
for a in $areas; do
  [[ $a =~ '^[a-z0-9_]+$' ]] || { echo "STOP: an area is a name like feather_yuba"; exit 2; }
  [[ $a == adk_* ]] && { echo "STOP: the Adirondack maps are archived"; exit 2; }
done
if (( ! ${#areas} )); then
  areas=(${(f)"$(cd $R/scripts && AREA=la $PY -c 'import config; print("\n".join(config.AREAS))' 2>/dev/null)"})
  (( ${#areas} )) || { echo "STOP: could not read config.AREAS; name the areas"; exit 2; }
fi

case $mode in
  list) exec $PY $R/tools/worker/inputs.py paths $LIST $areas ;;
  hash) exec $PY $R/tools/worker/inputs.py hash $LIST $areas ;;
esac

# ---- copy / verify
for p in $(pgrep -f '(run_area|run_base|run_mid|run_late)\.sh|[0-9][0-9][a-z]?_[a-z_]+\.py'); do
  [[ $(os_cwd $p) == $R/scripts ]] &&
    { echo "STOP: a build runs here (pid $p); sync the inputs before a build or after it, never during one"; exit 1; }
done
rows=("${(@f)$($PY $R/tools/worker/inputs.py paths $LIST $areas)}") || exit 1
# the files saved on the Mac's external drive: read only by 11g_stored, which the Mac runs for them (receive_map.sh), and
# the Mac lets no login over the network read that drive (rsync exit 23). They are left out, so the other inputs come over
if [[ ${SYNC_DRIVE:-0} != 1 ]]; then
  n=${#rows}; rows=(${rows:#drive/*})
  (( n > ${#rows} )) && echo "left out: $(( n - ${#rows} )) file(s) of the Mac's external drive (SYNC_DRIVE=1 asks for them)"
fi
echo "inputs: ${#rows} entries for ${#areas} map(s) (${(j:, :)areas}), from $host"
EXCL=(--exclude=.DS_Store --exclude='*.part' --exclude='*.tmp' --exclude=__pycache__)   # as inputs.py leaves them out

# one rsync of an entry: rs <here> <on the Mac> [rsync options...]; prints rsync's lines; returns 99 when the Mac has
# no such entry (its forced command says "not there")
rs() {
  local here=$1 mac=$2; shift 2
  local err=$(mktemp) out rc
  out=$($RS --protocol=29 -e "$SSH" $EXCL "$@" ${host}:$mac $here 2>$err); rc=$?
  if (( rc )) && grep -q 'refused: not there' $err; then rm -f $err; return 99; fi
  (( rc )) && sed 's/^/    /' $err >&2
  rm -f $err; print -r -- "$out"; return $rc
}
# the options of an entry (opts <path on the Mac> <only patterns or ->): a folder (path ends in /) is made equal to
# the Mac's, or with only= its files of those names (the rest of the folder here is left alone); a file is one file.
# <copy-only or check>: copy-only is never made equal, only added to
opts() {
  local all="--delete" one=""
  [[ $3 == copy-only ]] && { all="--ignore-existing"; one=" --ignore-existing"; }
  [[ $1 != */ ]] && { print -r -- "-l$one"; return; }
  [[ $2 == - ]] && { print -r -- "-rl $all"; return; }
  print -r -- "-rl $all ${(j: :)${(@)${(s:,:)2}/#/--include=}} --exclude=*"
}

if [[ $mode == copy ]]; then
  # a dry run first (nothing copied): what would change, and how much
  need=0; plan=()
  for row in $rows; do
    IFS=$'\t' read -r key here mac only flag <<< "$row"
    mkdir -p ${${here%/}:h}
    out=$(rs $here $mac ${=$(opts $mac $only $flag)} -c -n --stats --out-format='%i %n'); rc=$?
    (( rc == 99 )) && continue
    (( rc )) && { echo "STOP: the Mac refused or could not be reached (rsync exit $rc, above). Is the key installed (README.md, Inputs from the Mac)?"; exit 1; }
    n=$(print -r -- "$out" | grep -i 'total transferred file size' | tr -dc '0-9'); (( need += ${n:-0} ))
    plan+=("$key"$'\t'"$here"$'\t'"$(print -r -- "$out" | grep -E '^(>f|\*deleting)' | grep -v '/$' | sed -E 's/^(>f[^ ]*|\*deleting) +//' | tr '\n' '\034')")
  done
  free=$(( $(df -Pk $R | awk 'NR == 2 {print $4}') * 1024 ))
  printf 'to copy: %.2f GB; free here: %.0f GB\n' $(( need / 1e9 )) $(( free / 1e9 ))
  (( free - need > MIN_FREE_GB * 1000000000 )) || { echo "STOP: the copy would leave under $MIN_FREE_GB GB free"; exit 1; }
  # keep what the copy replaces or removes here: hard links in $OLD (rsync writes a new file and renames it over the
  # old one, so the link keeps the old content; no space used)
  kept=0
  for p in $plan; do
    IFS=$'\t' read -r key here names <<< "$p"
    for f in ${(ps:\034:)names}; do
      [[ $here == */ ]] && src=$here$f || src=$here
      [[ -f $src ]] || continue
      [[ $here == */ ]] && dst=$OLD/$key$f || dst=$OLD/$key
      mkdir -p ${dst:h} && ln $src $dst 2>/dev/null || cp -p $src $dst
      (( kept++ ))
    done
  done
  (( kept )) && echo "kept here before they change: $kept file(s) in $OLD"
  fails=0
  for row in $rows; do
    IFS=$'\t' read -r key here mac only flag <<< "$row"
    mkdir -p ${${here%/}:h}          # its parent; rsync makes a folder entry itself
    out=$(rs $here $mac ${=$(opts $mac $only $flag)} -t -c --partial --out-format='%i %n'); rc=$?
    if (( rc == 99 )); then
      if [[ -e ${here%/} && $flag == copy-only ]]; then
        echo "  $key: not on the Mac; kept here as it is (copy-only: a history)"
      elif [[ -e ${here%/} ]]; then
        mkdir -p $OLD/${key:h} && mv ${here%/} $OLD/${key%/} && echo "  $key: not on the Mac; the copy here moved to $OLD/${key%/}"
      else
        echo "  $key: not on the Mac, not here"
      fi
      continue
    fi
    (( rc )) && { echo "  FAILED $key (rsync exit $rc; run this again to go on)"; (( fails++ )); continue; }
    echo "  $key: $(print -r -- "$out" | grep -c '^>f') file(s) copied, $(print -r -- "$out" | grep -c '^\*deleting') removed"
  done
  (( fails )) && { echo "STOP: $fails entr(y/ies) failed; nothing is verified. Run the same line again: it goes on where it stopped"; exit 1; }
fi

# ---- verify: checksums on both machines (rsync -c -n: nothing copied); contents only, not times
echo "verifying by checksum"
diffs=0
for row in $rows; do
  IFS=$'\t' read -r key here mac only flag <<< "$row"
  out=$(rs $here $mac ${=$(opts $mac $only check)} -c -n --out-format='%i %n'); rc=$?
  if (( rc == 99 )); then
    [[ -e ${here%/} ]] || continue
    if [[ $flag == copy-only ]]; then echo "  note: $key: here, not on the Mac (copy-only: a history the builds here keep)"
    else echo "  DIFFERS $key: here, not on the Mac"; (( diffs++ )); fi
    continue
  fi
  (( rc )) && { echo "  FAILED $key (rsync exit $rc)"; (( diffs++ )); continue; }
  d=("${(@f)$(print -r -- "$out" | grep -v -E '^\.d|^cd|^created directory|^$')}"); d=(${d:#})
  if (( ${#d} )); then
    if [[ $flag == copy-only ]]; then echo "  note: $key: ${#d} file(s) differ (copy-only: a build added to it meanwhile)"
    else echo "  DIFFERS $key: ${#d} file(s):"; print -l -- ${d[1,5]} | sed 's/^/    /'; (( diffs++ )); fi
  fi
done
(( diffs )) && { echo "NOT VERIFIED: $diffs entr(y/ies) differ from the Mac's (above)"; exit 1; }
mkdir -p ~/.config/fishing
$PY - $LIST $host ~/.config/fishing/inputs_synced.json $areas <<'PY' || exit 1
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))
import inputs
lst, host, out, *areas = sys.argv[1:]
h = inputs.hashes(open(lst).read(), areas)
json.dump(dict(when=time.strftime("%Y-%m-%d %H:%M:%S"), mac=host, areas=areas, files=h), open(out + ".tmp", "w"), indent=0)
os.replace(out + ".tmp", out)
got = [v for v in h.values() if v]
print(f"verified: every input equals the Mac's ({len(got)} files, {sum(v[0] for v in got) / 1e9:.2f} GB); sha256 in {out}")
PY
