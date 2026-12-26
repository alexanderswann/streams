# fresh_settings <area> <step>, for run_mid.sh and run_late.sh: before the first step a driver runs for a map, its
# settings (area.json: the states it reaches into, the sources whose coverage it meets) are worked out again
# (00_area.py: seconds, no download while the boxes stand, written only when something changed). A build that starts at
# a later step (run_area.sh's FROM, a wave of the last steps) otherwise reads the settings of the map's last whole build
# on this machine and leaves out, without a word, every source added to sources.py since (2026-12-25: this Mac's
# w_nc settings were of Dec 2, and a rebuild of its last steps lost South Carolina's stockings and trout water classes).
# Not before the steps that only draw or store what the others made: they read no source by its name, and settings that
# changed then would make the publish gate refuse a map whose pages alone were made again.
typeset -gA _settings_fresh
fresh_settings() {
  [[ -n ${_settings_fresh[$1]:-} ]] && return 0
  _settings_fresh[$1]=1
  [[ " 06_map 12_profiles fish_score_diagram 06p_pages 11g_stored store " == *" $2 "* ]] && return 0
  echo "== $1/all 00_area $(date +%H:%M:%S)" >> $LOG
  AREA=$1 $PY 00_area.py >> $LOG 2>&1 || echo "NOTE $1: settings not worked out again (00_area.py failed); the last ones stay" >> $LOG
  return 0
}
