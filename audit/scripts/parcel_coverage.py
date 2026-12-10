"""Owners' names on every county of every map, or a recorded reason (2026-12-03: the parcel layers had been a hand list
of the first 12 maps' counties, so the maps added since, and whole states inside the old ones, had no names and nothing
said so).

For each map on the side measured (SITE_DIR/<area>/land_core.js, or land_data.js in a build's output): the counties its
land layer names (11c_land.py's county table), and for each, scripts/parcelsrc.py's status: a parcel layer in
scripts/parcel_sources.csv (by name, or its state's "*, XX" row), or a reason in scripts/parcel_gaps.csv ("terms
forbid", "none published", "blocked", "download only").

FAILS (exit 1) when a county has neither, or parcel_gaps.csv holds a reason that isn't one of those.
Notes (no failure): a county with a layer whose map has no named parcel in it (PARCELS.yn, written by 11d_parcels.py
since 2026-12-03; a layer that answered nothing, or a county with little private land at the water's edge).

Writes AUDIT_TABLES/parcel_coverage.csv: map, county, status, sources or reason, parcels named, withheld.
    .venv/bin/python audit/scripts/parcel_coverage.py [area ...]
"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import NAMES, SITE_DIR, TABLES, ROOT
import sitefile
sys.path.insert(0, f"{ROOT}/scripts")
import parcelsrc


def load(path, var):
    """window.<var> from a map's .js file (plain or .gz); None when the file or the variable isn't there"""
    if not sitefile.exists(path):
        return None
    txt = sitefile.read_text(path)
    for part in txt.split(";\nwindow."):
        part = part.removeprefix("window.")
        if part.startswith(var + "="):
            return json.loads(part.split("=", 1)[1].rstrip().rstrip(";"))
    return None


def main(areas):
    try:
        gap = parcelsrc.gaps()
    except ValueError as e:
        print(f"FAIL {e}")
        return 1
    srcs = parcelsrc.sources()
    rows, missing, quiet, measured = [], [], [], 0
    for a in areas:
        d = f"{SITE_DIR}/{a}"
        L = load(f"{d}/land_core.js", "LAND") or load(f"{d}/land_data.js", "LAND")
        if L is None:
            continue
        measured += 1
        P = load(f"{d}/land_core.js", "PARCELS") or load(f"{d}/parcels_data.js", "PARCELS") or {}
        yn = P.get("yn")
        for y in L.get("y") or []:
            c = y[0]
            st, what = parcelsrc.status(c, srcs, gap)
            n = (yn or {}).get(c, [0, 0])
            rows.append(dict(map=a, county=c, status=st,
                             detail=";".join(what) if st == "source" else (what["reason"] if st == "gap" else ""),
                             named=n[0] if yn is not None else "", withheld=n[1] if yn is not None else ""))
            if st == "missing":
                missing.append(f"{a}: {c}")
            elif st == "source" and yn is not None and not sum(n):
                quiet.append(f"{a}: {c} ({';'.join(what)})")
    os.makedirs(TABLES, exist_ok=True)
    with open(f"{TABLES}/parcel_coverage.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["map", "county", "status", "detail", "named", "withheld"])
        w.writeheader()
        w.writerows(rows)
    by = {}
    for r in rows:
        by.setdefault(r["map"], {"source": 0, "gap": 0, "missing": 0})[r["status"]] += 1
    for a, c in by.items():
        print(f"{a:14s} counties {sum(c.values()):3d}: with a parcel layer {c['source']:3d}, reason recorded {c['gap']:3d}, "
              f"neither {c['missing']:3d}")
    for q in quiet:
        print(f"note: no named parcel from its layer: {q}")
    if not measured:
        print(f"no land layer found under {SITE_DIR} for {', '.join(areas)}")
    if missing:
        print(f"FAIL {len(missing)} counties with no parcel layer (scripts/parcel_sources.csv) and no reason "
              f"(scripts/parcel_gaps.csv):")
        for m in missing:
            print(f"  {m}")
        return 1
    print(f"ok: every county of {measured} map(s) has a parcel layer or a recorded reason")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or NAMES))
