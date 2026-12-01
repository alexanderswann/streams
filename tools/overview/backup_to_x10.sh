#!/bin/zsh
# Safety copy of the project and the side-session notes onto the external drive (now the SanDisk Extreme; exFAT: no
# links, perms or clones), at background priority. Run after a publish, when no project build writes the project (it
# refuses while a pipeline step runs there).
#   zsh tools/overview/backup_to_x10.sh
#   env X (default /Volumes/Extreme/Claude/Fishing)
T=${0:a:h:h:h}
X=${X:-/Volumes/Extreme/Claude/Fishing}
NOTES="/Users/mac/Library/Application Support/Claude/side-session-notes/"
[[ -d $X ]] || { echo "the external drive is not mounted ($X)"; exit 1; }
for p in $(pgrep -f 'python.* [0-9][0-9a-z_]*\.py'); do
  [[ $(lsof -a -p $p -d cwd -Fn 2>/dev/null | sed -n 's/^n//p') == $T/scripts ]] && { echo "STOP: a project step runs"; exit 1; }
done
mkdir -p $X/logs
LOG="$X/logs/backup_$(date +%Y%m%d-%H%M).log"
echo "start $(date '+%F %T')" | tee $LOG
taskpolicy -b nice -n 15 /usr/bin/rsync -rt --modify-window=1 --delete --delete-excluded \
  --exclude '/baselines/' --exclude '/.venv/' --exclude '__pycache__/' --exclude '/numba/' --exclude '.DS_Store' \
  $T/ "$X/project-copy/" >> $LOG 2>&1; r1=$?
taskpolicy -b nice -n 15 /usr/bin/rsync -rt --modify-window=1 "$NOTES" "$X/notes-copy/" >> $LOG 2>&1; r2=$?
echo "done $(date '+%F %T') project rc=$r1 notes rc=$r2 (rc 23 = some links skipped: expected on exFAT)" | tee -a $LOG
