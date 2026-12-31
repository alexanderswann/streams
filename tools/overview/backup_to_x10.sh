#!/bin/zsh
# Safety copy of the project and the side-session notes onto the external drive (now the SanDisk Extreme; exFAT: no
# links, perms or clones), at background priority. Run after a publish, when no project build writes the project (it
# refuses while a pipeline step runs there).
#   zsh tools/overview/backup_to_x10.sh
#   env X (default /Volumes/Extreme/Claude/Fishing); CHECK_ARGS=--full compares whole files at the end, not only their last 1 MB
T=${0:a:h:h:h}
source $T/scripts/oscompat.sh     # os_cwd, os_bg (macOS and Linux)
X=${X:-/Volumes/Extreme/Claude/Fishing}
NOTES="/Users/mac/Library/Application Support/Claude/side-session-notes/"
MIN_FREE_GB=${MIN_FREE_GB:-30}   # refuse to start with less free on the drive
STOP_GB=${STOP_GB:-10}           # stop the copy, cleanly, when the drive falls under this
[[ -d $X ]] || { echo "the external drive is not mounted ($X)"; exit 1; }
# One backup at a time: three overlapping runs filled the drive on 2026-12-10/11.
LOCK=$OS_TMP/fishing-backup.lock
if ! mkdir $LOCK 2>/dev/null; then
  op=$(cat $LOCK/pid 2>/dev/null)
  if [[ -n $op ]] && kill -0 $op 2>/dev/null; then echo "STOP: a backup is already running (pid $op)"; exit 1; fi
  rm -rf $LOCK; mkdir $LOCK || { echo "STOP: cannot take the lock $LOCK"; exit 1; }
fi
echo $$ > $LOCK/pid
trap 'rm -rf $LOCK' EXIT INT TERM
freegb() { df -k "$X" 2>/dev/null | awk 'NR==2 {print int($4/1048576)}' }
# The drive can go away in the middle (unplugged, or its connection drops: 2026-12-28, 47 minutes into a copy, and the
# run still ended with status 0). Then nothing more is tried and the run fails, with the words "NOT COMPLETE".
gone() {
  [[ -d $X && -n $(freegb) ]] && return 1
  echo "NOT COMPLETE: the external drive went away $(date '+%F %T')"; return 0
}
(( $(freegb) >= MIN_FREE_GB )) || { echo "STOP: only $(freegb) GB free on the drive (need $MIN_FREE_GB)"; exit 1; }
# Run one rsync at background priority; stop it if the drive runs low. Files over 1 MB don't go through rsync: it wrote
# zeros over the end of 387 of them (2026-12-29 to 31, see check_backup.py). A dry run with the same options lists them, our
# own checked copy brings them over, and rsync does the rest with --max-size (it still deletes what is gone, big or small).
BIGLEFT=0
guarded() {
  local todo=$(mktemp $OS_TMP/fishing-backup-list.XXXXXX) b
  mkdir -p "${@[-1]}"
  os_bg /usr/bin/rsync -n -i "$@" > $todo 2> $todo.err
  # a file rsync can't open is missing from the list, and its status 23 also means "links skipped": so its words count
  if grep -q 'error:' $todo.err; then BIGLEFT=1; sed 's/^/NOT COPIED: /' $todo.err | grep 'error:' | tee -a $LOG; fi
  os_bg python3 -I $T/tools/overview/check_backup.py "${@[-2]}" "${@[-1]}" --big $todo --stop-gb $STOP_GB 2>&1 | tee -a $LOG; b=${pipestatus[1]}
  rm -f $todo $todo.err
  gone && exit 2
  (( b == 99 )) && return 99
  (( b == 0 )) || BIGLEFT=1
  os_bg /usr/bin/rsync --max-size=1048576 "$@" >> $LOG 2>&1 &
  local rp=$!
  while kill -0 $rp 2>/dev/null; do
    if gone; then
      kill $(pgrep -P $rp) $rp 2>/dev/null; exit 2
    fi
    if (( $(freegb) < STOP_GB )); then
      echo "STOP: drive under $STOP_GB GB free $(date '+%F %T'); copy stopped, partly done" | tee -a $LOG
      local kids=$(pgrep -P $rp)
      kill $rp $kids 2>/dev/null; sleep 2; kill $(pgrep -f "rsync.*${X}/" ) 2>/dev/null
      wait $rp; return 99
    fi
    sleep 3
  done
  wait $rp; local rc=$?
  gone && exit 2
  return $rc
}
for p in $(pgrep -f 'python.* [0-9][0-9a-z_]*\.py'); do
  [[ $(os_cwd $p) == $T/scripts ]] && { echo "STOP: a project step runs"; exit 1; }
done
mkdir -p $X/logs
LOG="$X/logs/backup_$(date +%Y%m%d-%H%M).log"
echo "start $(date '+%F %T')" | tee $LOG
# What exists only on this Mac goes first: the notes, then the project without the two parts that can be fetched or built
# again and hold most of its size (data/raw's downloads, output's stored layers: 170 of 220 GB on 2026-12-28), and
# without the clones and test folders in local/ (they look like 550 GB, APFS shares them with the project). Those two
# parts follow, each only where its growth fits. No --delete-excluded: a part left out keeps its older copy.
COMMON=(-rt --modify-window=1 --exclude __pycache__/ --exclude .DS_Store)
# Every folder in local/ with a data/raw of its own is a clone of a whole map (test3-, recv5- ...: 7 of them, 1.1 TB copied
# out, on 2026-12-30), whatever its name is.
MAPS=(); for d in $T/local/*/data/raw(N/); do MAPS+=(--exclude "/local/${d:h:h:t}/"); done
guarded $COMMON "$NOTES" "$X/notes-copy/"; r2=$?
r1=skipped
if (( r2 != 99 )); then
  # Left out: whole-map roots under local/ (clones: 600 GB copied out), the site's own clones (on GitHub), and saved work
  # folders of many small files: the drive gives every file 1 MB at least (12,000 files of 4 GB took 12 GB and more on
  # 2026-12-28, with 16 GB left), so each of those goes over as one archive below
  guarded $COMMON --delete --exclude '/baselines/' --exclude '/.venv/' --exclude '/numba/' --exclude '/local/fishing-*/' \
    --exclude '/local/recv-*/' --exclude '/local/work.noindex/' --exclude '/local/scratch-saved-*/' --exclude '/publish/streams-site/' \
    --exclude '/publish/alexanderswann.github.io/' $MAPS \
    --exclude '/data/raw/' --exclude '/output/*/context/stored/' $T/ "$X/project-copy/"; r1=$?
  for d in $T/local/scratch-saved-*(N/); do
    z="$X/archive/${d:t}.tar.gz"
    [[ -s $z || $r1 == 99 ]] && continue            # saved once: such a folder isn't written to again
    if os_bg tar -czf "$z.part" -C $T/local ${d:t} 2>> $LOG && gzip -t "$z.part"; then mv "$z.part" "$z"; echo "archive ${z:t} $(du -m "$z" | cut -f1) MB" | tee -a $LOG
    else rm -f "$z.part"; echo "NOT COMPLETE: ${d:t} was not archived" | tee -a $LOG; r1=1; fi
  done
fi
mb() { du -sm "$@" 2>/dev/null | awk '{s+=$1} END {print int(s)}' }
part() {    # name, folder in the project: copied whole when what it adds leaves MIN_FREE_GB / 2 on the drive
  local from=$T/$1 to="$X/project-copy/$1" grow
  [[ -d $from ]] || return 0
  grow=$(( ($(mb $from) - $(mb "$to")) / 1024 )); (( grow < 0 )) && grow=0
  if (( $(freegb) - grow < MIN_FREE_GB / 2 )); then
    echo "left out: $1 would add $grow GB, $(freegb) GB free (it can be fetched or built again; its older copy stays)" | tee -a $LOG
    return 0
  fi
  mkdir -p "$to"; guarded $COMMON --delete $from/ "$to/"
}
if (( r1 != 99 && r2 != 99 )); then
  # data/raw (117 GB of downloads) goes to iCloud Drive/Archive/Fishing maps as checked archives with a list of every file
  # (the user, 2026-12-30: "lets move the raw maps off the copmuter and x10 to icloud"). WITH_RAW=1 copies it here as before.
  if [[ ${WITH_RAW:-0} == 1 ]]; then part data/raw; else echo "left out: data/raw (since 2026-12-30 it goes to iCloud Drive as archives, not here; WITH_RAW=1 copies it)" | tee -a $LOG; fi
  for d in $T/output/*/context/stored(N/); do part ${d#$T/}; done
fi
# macOS writes a 4 KB "._" file beside each copied file on exFAT, and each takes a 1 MB block (243 GB by 2026-12-14).
os_bg python3 -I $T/tools/overview/strip_appledouble.py "$X/project-copy" | tee -a $LOG
os_bg python3 -I $T/tools/overview/strip_appledouble.py "$X/notes-copy" | tee -a $LOG
# Last of all, the copies are compared with the originals by content, read from the drive
c=0
for pair in "$T|$X/project-copy" "$NOTES|$X/notes-copy"; do
  gone && exit 2
  os_bg python3 -I $T/tools/overview/check_backup.py "${pair%%|*}" "${pair#*|}" $=CHECK_ARGS 2>&1 | tee -a $LOG
  (( ${pipestatus[1]} > c )) && c=${pipestatus[1]}
done
echo "done $(date '+%F %T') project rc=$r1 notes rc=$r2 (rc 23 = some links skipped: expected on exFAT; 99 = stopped, drive low) free $(freegb) GB" | tee -a $LOG
gone && exit 2
[[ $r1 == 99 || $r2 == 99 ]] && exit 1
(( BIGLEFT == 0 )) || { echo "NOT COMPLETE: some files were not copied (NOT COPIED in $LOG)"; exit 1; }
(( c == 0 )) || { echo "NOT COMPLETE: the content check found files that stay wrong (see $LOG)"; exit 1; }
# 23: some links skipped (exFAT holds none), all else copied; any other status is a copy that did not go through
for r in $r1 $r2; do [[ $r == (0|23) ]] || { echo "NOT COMPLETE: a copy ended with status $r (see $LOG)"; exit 1; }; done
exit 0
