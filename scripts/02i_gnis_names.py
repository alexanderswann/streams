"""Today's names on NHD's lines of one box (gnisnames.py): the register's newer names, and the streams it names that NHD does not
yet. After 02_download_vectors.py (run_base.sh) and again before the falls and the reaches read the names (run_mid.sh), so a map
whose lines are old gets them without a new routing. Rewrites nhd_flowlines.gpkg only when a name changes; what was done, and what
was left and why, is in gnis_names.csv beside it. Run with AREA=<area> REGION=<range>."""
import json, os
import gnisnames
from config import AREA_STATES, REGION, REGIONS, SHARED_DERIVED, WORKED_OUT

did, changed, known = gnisnames.update(REGION, WORKED_OUT.get("gnis_states", AREA_STATES))
former = gnisnames.former(REGIONS)
os.makedirs(SHARED_DERIVED, exist_ok=True)
with open(f"{SHARED_DERIVED}/former_names.json.tmp", "w") as f:
    json.dump(former, f, ensure_ascii=False, indent=0)
os.replace(f"{SHARED_DERIVED}/former_names.json.tmp", f"{SHARED_DERIVED}/former_names.json")
for r in did[did.what.ne("left")].itertuples():
    print(f"  {r.what}: {r.name}" + (f" (NHD: {r.nhd_name})" if r.what == "newer name" else "") + f", {r.mi:.1f} mi, {r.lat:.5f} {r.lon:.5f}")
left = did[did.what.eq("left")]
print(f"{REGION}: today's names of streams (GNIS): {(did.what == 'newer name').sum()} newer, {(did.what == 'name added').sum()} added, "
      f"{len(left)} left ({'; '.join(f'{n} {w}' for w, n in left.why.value_counts().items()) or 'none'}); {changed} lines of the box's file changed")
if known < 0.999:
    print(f"NOTE: {100 * (1 - known):.1f}% of the box's lines are not in the NHD packages on this machine; they keep the names they have")
