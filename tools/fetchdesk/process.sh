#!/bin/zsh
# One command per check: file what the user downloaded, turn the files into reads, apply decisions, rebuild the desk.
#   zsh tools/fetchdesk/process.sh [NOTES_INVENTORY_DIR]
# Prints a short report. Changes (only when there was an arrival or decision): data/stored_layers.csv, data/agency_inventory.csv,
# data/fetchdesk_status.csv, ~/fishing-inbox/{arrivals.csv,needs-reader.csv,fetch-desk.html}. Commit them like any inventory change.
HERE=${0:a:h}; REPO=${HERE:h:h}
export PYTHONDONTWRITEBYTECODE=1
PY=${FD_PYTHON:-$REPO/.venv/bin/python}; [[ -x $PY ]] || PY=/Users/mac/Fishing/.venv/bin/python; [[ -x $PY ]] || PY=python3
export FD_PYTHON=$PY
cd $HERE || exit 1
echo "== filing new downloads";  $PY watch.py   || exit 1
echo "== arrivals and decisions"; $PY process.py || exit 1
echo "== desk";                    $PY desk.py "$@"
$PY start.py
