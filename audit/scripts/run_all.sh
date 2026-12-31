#!/bin/zsh
# Every audit measurement on one set of maps (about 19 minutes, 12 of them the completeness check's streams), and the
# golden places (golden_check.py: problems once fixed, each still fixed on these maps; audit/golden_places.csv). Read-only on the project; tables go to
# audit/tables/<label>/, with the report's per-area tables in report_tables.md and the completeness table in completeness.md
# (completeness.py: streams, lakes, falls and swimming holes against every independent list we may use; completeness.sh
# runs it alone). parcel_coverage.py: every county under every map has an owner-name parcel layer or a recorded reason.
#   audit/scripts/run_all.sh <label> <folder with <area>/map3d_data.js> [folder with <area>/stream_reaches_ranked.csv ...]
#   audit/scripts/run_all.sh live_<site commit> publish/streams-site/docs
#   audit/scripts/run_all.sh build output output          (a finished local build, before it is published)
#   AUDIT_AREAS="ne_ct" audit/scripts/run_all.sh build_ne_ct output output    these areas only (run_area.sh)
# The third argument is where the reach tables, drop tables and lakes.csv of the same build are (default: output/).
# At the end it writes run_all_status.json beside the tables: the label, the maps folder, when it finished, the check
# scripts that failed, and the sha1 of each area's map3d_data.js it measured. The publish gate (scripts/build_stamp.py)
# lets a map out only with a status that holds its sha1 and no failure (2026-11-23).
cd ${0:a:h:h:h}          # the project this script is in (a scratch copy's own, when run from one)
PY=.venv/bin/python
label=$1; maps=${2:a}; tabs=${3:+${3:a}}
[[ -z $label || ! -d $maps ]] && { echo "usage: run_all.sh <label> <maps folder> [tables folder]"; exit 1; }
export SITE_DIR=$maps SITE_NAME=$label AUDIT_TABLES=$PWD/audit/tables/$label
# the build being judged (common.BROOT, whose data/ the checks read): the root above its reach tables or maps when that
# root has data/derived (this project's output/, or a scratch root's), else this project (the live site's folder)
if [[ -z ${AUDIT_BUILD_ROOT:-} ]]; then b_=${${tabs:-$maps}:h}; [[ -d $b_/data/derived ]] && export AUDIT_BUILD_ROOT=$b_; fi
[[ -n $tabs ]] && export TABLES_DIR=$tabs
mkdir -p $AUDIT_TABLES
failed=()
rm -f $AUDIT_TABLES/run_all_status.json
for s in provenance_steps streams_vs_nhd area_vs_reference flow_vs_gauges low_vs_mean drawn_jumps popup_checks fish_score_audit falls_lakes_checks \
         watertemp_vs_sites stocking_recall fish_recall park_fish extra_tables completeness parcel_coverage golden_check lidar_currency area_settings report_tables; do
  echo "== $s $(date +%H:%M:%S)"
  if [[ $s == report_tables ]]; then $PY audit/scripts/$s.py $label > /dev/null 2>&1 || { echo "FAILED $s"; failed+=$s; }; continue; fi
  if [[ $s == provenance_steps ]]; then args=(); else args=(${=AUDIT_AREAS}); fi
  $PY audit/scripts/$s.py $args > $AUDIT_TABLES/$s.log 2>&1 || { echo "FAILED $s (see $AUDIT_TABLES/$s.log)"; failed+=$s; }
done
grep "^DUE " $AUDIT_TABLES/golden_check.log          # golden places whose source must be asked again: work to do, no failure
# coverage_matrix.py: every map x state (x county for parcels) x data kind has a source read, or a recorded reason why
# not, in the data inventory (data/agency_inventory.csv); cells from the outlines, never a hand list (2026-12-03).
# It stops on a gap that is not in data/coverage_known.csv, the ones that were there when it was first set to stop (2026-12-25:
# until then it only reported); "coverage_matrix.py --known" takes the settled ones off that list. Set to fail once it is empty.
echo "== coverage_matrix $(date +%H:%M:%S)"
COVERAGE_GATE=${COVERAGE_GATE:-known} $PY audit/scripts/coverage_matrix.py ${=AUDIT_AREAS} > $AUDIT_TABLES/coverage_matrix.log 2>&1 \
  || { echo "FAILED coverage_matrix (see $AUDIT_TABLES/coverage_matrix.md)"; failed+=coverage_matrix; }
# inventory_claims.py: no row of the inventory says what our own files contradict (a map it has nothing on, "read" for what only
# lies in the store, a copy of a row that isn't there; 2026-12-29). "--list DIR" writes the rows, "--fix" puts them right.
echo "== inventory_claims $(date +%H:%M:%S)"
$PY audit/scripts/inventory_claims.py > $AUDIT_TABLES/inventory_claims.log 2>&1 || { echo "FAILED inventory_claims (see $AUDIT_TABLES/inventory_claims.log)"; failed+=inventory_claims; }
# closed_land.py: no official access point, no state's own stocking and no unexplained public road or trail inside what the maps call closed
# to entry, and no closed creek whose table still says a list stocks it (2026-12-29; explained cases: data/closed_known.csv)
echo "== closed_land $(date +%H:%M:%S)"
$PY audit/scripts/closed_land.py ${=AUDIT_AREAS} > $AUDIT_TABLES/closed_land.log 2>&1 || { echo "FAILED closed_land (see $AUDIT_TABLES/closed_land.log)"; failed+=closed_land; }
# falls_rules.py: no waterfall with a rule against it (private, no swimming, closed) shown as a place to swim or given a way in; and the
# list of the rules due to be asked again, which is work to do, not a failure (2026-12-29)
echo "== falls_rules $(date +%H:%M:%S)"
$PY audit/scripts/falls_rules.py ${=AUDIT_AREAS} > $AUDIT_TABLES/falls_rules.log 2>&1 || { echo "FAILED falls_rules (see $AUDIT_TABLES/falls_rules.log)"; failed+=falls_rules; }
grep "  DUE " $AUDIT_TABLES/falls_rules.log
# trails_say.py: no trail on the Pacific Crest or Appalachian Trail or in closed land shown open to bikes, no card that contradicts itself (2026-12-30)
echo "== trails_say $(date +%H:%M:%S)"
$PY audit/scripts/trails_say.py ${=AUDIT_AREAS} > $AUDIT_TABLES/trails_say.log 2>&1 || { echo "FAILED trails_say (see $AUDIT_TABLES/trails_say.log)"; failed+=trails_say; }
grep "  DUE " $AUDIT_TABLES/trails_say.log
# access_says.py: no closed access site, trailhead or lot that doesn't say why, none that says "no closure", no agency's own site called
# private; and the rows of data/access_rules.csv due to be read again (2026-12-30)
echo "== access_says $(date +%H:%M:%S)"
$PY audit/scripts/access_says.py ${=AUDIT_AREAS} > $AUDIT_TABLES/access_says.log 2>&1 || { echo "FAILED access_says (see $AUDIT_TABLES/access_says.log)"; failed+=access_says; }
grep "  DUE " $AUDIT_TABLES/access_says.log
# land_says.py: no military or tribal land, and none that its own agency closes, worded as open to the public; no public owner's parcel worded
# as a private one's (2026-12-30)
echo "== land_says $(date +%H:%M:%S)"
$PY audit/scripts/land_says.py ${=AUDIT_AREAS} > $AUDIT_TABLES/land_says.log 2>&1 || { echo "FAILED land_says (see $AUDIT_TABLES/land_says.log)"; failed+=land_says; }
# roads_say.py: no drive and no start on a road our own layer has as closed to cars, no road kept for high-clearance vehicles that reads "car OK", no raw
# season (2026-12-30; a map whose road layer is older is told, not judged)
echo "== roads_say $(date +%H:%M:%S)"
$PY audit/scripts/roads_say.py ${=AUDIT_AREAS} > $AUDIT_TABLES/roads_say.log 2>&1 || { echo "FAILED roads_say (see $AUDIT_TABLES/roads_say.log)"; failed+=roads_say; }
grep "NOT JUDGED" $AUDIT_TABLES/roads_say.log
# label_glyphs.py: every character of a label on the maps has its glyph file (lib/glyphs): one without is a gap in the word (2026-12-30)
echo "== label_glyphs $(date +%H:%M:%S)"
$PY audit/scripts/label_glyphs.py ${=AUDIT_AREAS} > $AUDIT_TABLES/label_glyphs.log 2>&1 || { echo "FAILED label_glyphs (see $AUDIT_TABLES/label_glyphs.log)"; failed+=label_glyphs; }
grep "NOT JUDGED" $AUDIT_TABLES/label_glyphs.log
# flow_steps.py: the cards' late-summer flow doesn't jump by more than 2 times from one stretch of a creek to the next with the same drainage and
# nothing real between: no inflow, dam, diversion or two measurements (Pacific Creek: 52, 161, 52 cfs; 2026-12-30)
echo "== flow_steps $(date +%H:%M:%S)"
$PY audit/scripts/flow_steps.py ${=AUDIT_AREAS} > $AUDIT_TABLES/flow_steps.log 2>&1 || { echo "FAILED flow_steps (see $AUDIT_TABLES/flow_steps.log)"; failed+=flow_steps; }
echo "== native_trout $(date +%H:%M:%S)"
$PY audit/scripts/native_trout.py > $AUDIT_TABLES/native_trout.log 2>&1 || { echo "FAILED native_trout (see $AUDIT_TABLES/native_trout.log)"; failed+=native_trout; }
# closed_fishing.py: the waters a state closes to fishing (data/closed_fishing.geojson), "tracked, not shown yet" per map; no failure until the
# user wants the rules on the cards (its switch FAILS, or CLOSED_FISHING=fail; 2026-12-30)
echo "== closed_fishing $(date +%H:%M:%S)"
$PY audit/scripts/closed_fishing.py ${=AUDIT_AREAS} > $AUDIT_TABLES/closed_fishing.log 2>&1 || { echo "FAILED closed_fishing (see $AUDIT_TABLES/closed_fishing.log)"; failed+=closed_fishing; }
grep "  DUE \|^closed_fishing" $AUDIT_TABLES/closed_fishing.log
# open_says.py: no card says "open", "no closure" or "car OK" with no record behind it; land, access sites and lakes fail, trails and roads are
# counted until their repairs are in (its switches FAILS; 2026-12-30)
echo "== open_says $(date +%H:%M:%S)"
$PY audit/scripts/open_says.py ${=AUDIT_AREAS} > $AUDIT_TABLES/open_says.log 2>&1 || { echo "FAILED open_says (see $AUDIT_TABLES/open_says.log)"; failed+=open_says; }
grep "^open_says" $AUDIT_TABLES/open_says.log
# source_counts.py: no agency's records gone or down by over 10 % since the live build (data/source_counts_live.csv; "--save" writes it after a
# publish) without a line that says why (data/source_counts_known.csv; 2026-12-30)
echo "== source_counts $(date +%H:%M:%S)"
$PY audit/scripts/source_counts.py ${=AUDIT_AREAS} > $AUDIT_TABLES/source_counts.log 2>&1 || { echo "FAILED source_counts (see $AUDIT_TABLES/source_counts.log)"; failed+=source_counts; }
# one_program.py: every map of this publish made by the same script, step by step (build_stamp.json; explained: data/one_program_known.csv; 2026-12-30)
echo "== one_program $(date +%H:%M:%S)"
$PY audit/scripts/one_program.py ${=AUDIT_AREAS} > $AUDIT_TABLES/one_program.log 2>&1 || { echo "FAILED one_program (see $AUDIT_TABLES/one_program.log)"; failed+=one_program; }
# printed_day.py: the day on a card is the data's own, not the build's or the file's (2026-12-30)
echo "== printed_day $(date +%H:%M:%S)"
$PY audit/scripts/printed_day.py ${=AUDIT_AREAS} > $AUDIT_TABLES/printed_day.log 2>&1 || { echo "FAILED printed_day (see $AUDIT_TABLES/printed_day.log)"; failed+=printed_day; }
# the status the publish gate reads: which maps were measured (their sha1) and what failed
$PY - $AUDIT_TABLES $maps $label "${(j:,:)failed}" ${=AUDIT_AREAS} <<'PY'
import glob, json, os, sys, time
sys.path.insert(0, "audit/scripts")
from sitefile import sha1, exists     # the plain map3d_data.js's sha1, also where the folder holds it as .gz (the site)
tables, maps, label, failed, *areas = sys.argv[1:]
from common import NAMES             # config.py's areas: an archived area's map (ARCHIVED_AREAS) is not measured
areas = areas or [a for a in NAMES if exists(f"{maps}/{a}/map3d_data.js")]
golden = {"ran": False}
if os.path.exists(f"{tables}/golden_check.json"):      # the golden places (golden_check.py), when it ran
    g = json.load(open(f"{tables}/golden_check.json"))
    golden = {"ran": True, "failed": [f"{r['row']} ({r.get('status')})" for r in g.get("rows", []) if r.get("status") not in ("holds", "due", "tracked")],   # (golden_check.FINE)
              "due": [r["row"] for r in g.get("rows", []) if r.get("status") == "due"]}
st = dict(label=label, maps=maps, finished=time.strftime("%Y-%m-%d %H:%M:%S"), failed=[f for f in failed.split(",") if f],
          golden=golden, areas={a: sha1(f"{maps}/{a}/map3d_data.js") for a in areas if exists(f"{maps}/{a}/map3d_data.js")})
with open(f"{tables}/run_all_status.json.tmp", "w") as f:
    json.dump(st, f, indent=1)
os.replace(f"{tables}/run_all_status.json.tmp", f"{tables}/run_all_status.json")
print(f"status: {len(st['areas'])} map(s), {len(st['failed'])} check script(s) failed -> {tables}/run_all_status.json")
PY
echo "== done $(date +%H:%M:%S); tables in $AUDIT_TABLES"
