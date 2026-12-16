"""The soil under each reach (soils.py: NRCS SSURGO through Soil Data Access), for each range
  output/<area>/<range>/soils_streams.csv    per reach: the map unit under most of its line, its drainage class,
                                             hydrologic group, Ksat and water table, and the popup's "Soil" line
Runs after 05_score.py (the reaches) and before 06_map.py. The old files go first, so a run that fails leaves the map
without the line, never with an old one (build_stamp.py: a step the drivers go on without).
"""
import os
import pandas as pd, geopandas as gpd
from config import REGIONS, CRS, out_dir
import soils

for r in REGIONS:
    p = f"{out_dir(r)}/{soils.FILE}"
    if os.path.exists(p):
        os.remove(p)

for r in REGIONS:
    s = gpd.read_file(f"{out_dir(r)}/streams_scored.gpkg", columns=["sid"]).to_crs(CRS)
    units = soils.outlines(s.to_crs(4326)).to_crs(CRS)
    attrs = soils.attributes(units.mukey.unique())
    t = soils.per_reach(s, units, attrs)
    t.to_csv(f"{out_dir(r)}/{soils.FILE}", index=False)
    print(f"{r}: soil under {t.soil_mukey.notna().sum():,} of {len(t):,} reaches, a Soil line on "
          f"{t.soil_text.notna().sum():,}; drainage " +
          ", ".join(f"{k} {v:,}" for k, v in t.soil_drain.value_counts().items()))
