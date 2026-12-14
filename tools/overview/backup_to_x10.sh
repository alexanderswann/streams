#!/bin/zsh
# Safety copy of the project and the side-session notes onto the external drive (now the SanDisk Extreme; exFAT: no
# links, perms or clones), at background priority. Run after a publish, when no project build writes the project (it
# refuses while a pipeline step runs there).
#   zsh tools/overview/backup_to_x10.sh
#   env X (default /Volumes/Extreme/Claude/Fishing)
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
freegb() { df -k "$X" | awk 'NR==2 {print int($4/1048576)}' }
(( $(freegb) >= MIN_FREE_GB )) || { echo "STOP: only $(freegb) GB free on the drive (need $MIN_FREE_GB)"; exit 1; }
# Run one rsync at background priority; stop it if the drive runs low.
guarded() {
  os_bg /usr/bin/rsync "$@" >> $LOG 2>&1 &
  local rp=$!
  while kill -0 $rp 2>/dev/null; do
    if (( $(freegb) < STOP_GB )); then
      echo "STOP: drive under $STOP_GB GB free $(date '+%F %T'); copy stopped, partly done" | tee -a $LOG
      local kids=$(pgrep -P $rp)
      kill $rp $kids 2>/dev/null; sleep 2; kill $(pgrep -f "rsync.*${X}/" ) 2>/dev/null
      wait $rp; return 99
    fi
    sleep 20
  done
  wait $rp
}
for p in $(pgrep -f 'python.* [0-9][0-9a-z_]*\.py'); do
  [[ $(os_cwd $p) == $T/scripts ]] && { echo "STOP: a project step runs"; exit 1; }
done
mkdir -p $X/logs
LOG="$X/logs/backup_$(date +%Y%m%d-%H%M).log"
echo "start $(date '+%F %T')" | tee $LOG
guarded -rt --modify-window=1 --delete --delete-excluded \
  --exclude '/baselines/' --exclude '/.venv/' --exclude '__pycache__/' --exclude '/numba/' --exclude '.DS_Store' \
  $T/ "$X/project-copy/"; r1=$?
r2=skipped; (( r1 == 99 )) || { guarded -rt --modify-window=1 "$NOTES" "$X/notes-copy/"; r2=$?; }
# macOS writes a 4 KB "._" file beside each copied file on exFAT, and each takes a 1 MB block (243 GB by 2026-12-14).
os_bg python3 -I $T/tools/overview/strip_appledouble.py "$X/project-copy" | tee -a $LOG
os_bg python3 -I $T/tools/overview/strip_appledouble.py "$X/notes-copy" | tee -a $LOG
echo "done $(date '+%F %T') project rc=$r1 notes rc=$r2 (rc 23 = some links skipped: expected on exFAT; 99 = stopped, drive low) free $(freegb) GB" | tee -a $LOG
(( r1 == 99 )) && exit 1
exit 0
