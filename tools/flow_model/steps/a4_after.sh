while pgrep -f "a2_streamcat.py gauges jackson" >/dev/null; do sleep 2; done
/Users/mac/Fishing/.venv/bin/python -W ignore code/a5_more.py; /Users/mac/Fishing/.venv/bin/python -W ignore code/a2_streamcat.py gauges:area jackson:area central_vt:area lexington_va:area
