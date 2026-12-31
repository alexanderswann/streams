# waits for Dec 31 Pacific time, then asks USGS slowly (a7_usgs.py stops itself at a "busy")
cd /Users/mac/Fishing/local/work.noindex/flow-model
while [ "$(TZ=America/Los_Angeles date +%Y%m%d%H%M)" -lt 202612310010 ]; do sleep 60; done
nice /Users/mac/Fishing/.venv/bin/python -W ignore code/a7_usgs.py > out/a7.log 2>&1
