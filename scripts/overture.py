"""Overture Maps places (Meta, Microsoft, BrightQuery and Foursquare points of interest; CDLA-Permissive-2.0 and
Apache-2.0, credited on the map) that could be waterfalls, swimming holes or named water, for 02f_known_falls.py:
data/raw/<area>/_shared/overture_places.csv, for every map from its own boxes (2026-12-10). Until then
audit/scripts/completeness_overture.py wrote the file by hand, with a Python outside the project's .venv, and only
north Georgia had it, so 13 maps got no Overture falls or swimming holes.

Read with DuckDB (pinned in requirements.txt) straight from Overture's GeoParquet on S3, the latest release that its
STAC catalog names, the places in the map's lon/lat box only. Kept: places Overture files as waterfall, beach, river,
lake, hot spring or swimming hole, and any place whose name says falls, cascade, swimming hole, swim area, blue hole,
punch bowl, pothole, gorge or plunge (its categories are loose: Notchbrook Swimming Hole in Stowe is filed as pool
cleaning); 02f_known_falls.py decides which count. Refreshed when the box changes or the copy is REFRESH_DAYS old;
offline (NET_FAIL) or failing, the last copy stands (netfetch.keep_old).
"""
import json, os, time
import netfetch

CATS = ("waterfall", "beach", "river", "lake", "hot_springs", "swimming_hole")
NAME_RE = (r"\bfalls?\b|waterfall|cascade|swimming hole|swim(ming)? area|swimmin|swim hole|blue hole|punch ?bowl|"
           r"pothole|gorge|plunge")
STAC = "https://stac.overturemaps.org/catalog.json"
S3 = "s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*"
REFRESH_DAYS = 30
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}


def places(path, bounds_ll):
    """Write `path` (csv: id, name, cat, basic, confidence, status, lon, lat, datasets, licence, release) with the
    Overture places in bounds_ll (west, south, east, north), unless the copy there is for the same box and fresh."""
    w, s, e, n = (round(float(v), 4) for v in bounds_ll)
    meta = path + ".json"
    try:
        old = json.load(open(meta))
    except (OSError, ValueError):
        old = {}
    if (os.path.exists(path) and old.get("bounds") == [w, s, e, n]
            and time.time() - os.path.getmtime(path) < REFRESH_DAYS * 86400):
        return

    def fetch():
        for i in range(3):                # the catalog sometimes answers with an error page for a moment
            try:
                rel = netfetch.get(STAC, headers=UA, timeout=60).json()["latest"]
                break
            except ValueError:
                if i == 2:
                    raise netfetch.FetchError("Overture's STAC catalog gave no JSON 3 times")
                netfetch.wait(10 * (i + 1), STAC)
        src = S3.format(rel=rel)
        if netfetch._forced(src.replace("s3://", "https://")):        # NET_FAIL: nothing is tried
            raise netfetch.FetchError("NET_FAIL: Overture's S3 not tried")
        import duckdb                     # pinned in requirements.txt (2026-12-10)
        con = duckdb.connect()
        con.sql("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET enable_progress_bar=false;")
        cats = "(" + ", ".join(f"'{c}'" for c in CATS) + ")"
        con.sql(f"""COPY (
          SELECT id, names.primary AS name, taxonomy.primary AS cat, basic_category AS basic, confidence,
                 operating_status AS status, round((bbox.xmin + bbox.xmax) / 2, 6) AS lon,
                 round((bbox.ymin + bbox.ymax) / 2, 6) AS lat,
                 array_to_string(list_distinct(list_transform(sources, lambda x: x.dataset)), ';') AS datasets,
                 array_to_string(list_distinct(list_transform(sources, lambda x: x.license)), ';') AS licence,
                 '{rel}' AS release
          FROM read_parquet('{src}', hive_partitioning=1)
          WHERE bbox.xmin BETWEEN {w} AND {e} AND bbox.ymin BETWEEN {s} AND {n}
            AND (taxonomy.primary IN {cats} OR regexp_matches(lower(names.primary), '{NAME_RE}'))
        ) TO '{path}.tmp' (FORMAT CSV, HEADER)""")
        os.replace(path + ".tmp", path)
        with open(meta, "w") as f:
            json.dump(dict(bounds=[w, s, e, n], release=rel), f)
        print(f"Overture places: release {rel}, box {w}, {s}, {e}, {n}")

    os.makedirs(os.path.dirname(path), exist_ok=True)
    netfetch.keep_old(path, fetch, "Overture Maps places")
