#!/usr/bin/env python3
"""The insect sample summary of one map (data/raw/<area>/_shared/calendar/benthic_sites.json), made again as
scripts/11b_calendar.py makes it, without running that step: the samples' store is on this Mac's external drive only, so
the laptop's builds read a saved summary (tools/worker/inputs.txt) and an old one keeps newer sources off the map
(2026-12-29: 13 maps read summaries of Dec 3-17, before the added sources).

  cd scripts && AREA=<area> ../.venv/bin/python ../tools/overview/insect_summaries.py OUT.json

Writes OUT.json alone; putting it in place is the overview's step, between two builds."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "..", "scripts")]
import geopandas as gpd
import pandas as pd
from shapely.geometry import box
from config import REGIONS, CRS, SHARED, AREA, AREA_STATES, out_dir
import benthic
import troutcal as tc

out = sys.argv[1]
if benthic.store_ok() is None:
    raise SystemExit("STOP: the insect samples' store (the external drive) is not there")
W, S, E, N = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds
reaches = []
for r in REGIONS:
    p = f"{out_dir(r)}/streams_scored.gpkg"
    if os.path.exists(p):
        reaches.append(gpd.read_file(p).to_crs(CRS)[["name", "area_km2", "geometry"]])
new = benthic.sites(AREA, (W, S, E, N), gpd.GeoDataFrame(pd.concat(reaches, ignore_index=True), crs=CRS),
                    [g["sx"] for g in tc.FLY_GROUPS], tc.FLY_SAMPLE["km"], out, AREA_STATES)
p = f"{SHARED}/calendar/benthic_sites.json"
old = json.load(open(p)) if os.path.exists(p) else dict(sites=[], n=0)
if not new:
    raise SystemExit(f"{AREA}: no samples (now {old['n']} at {len(old['sites'])} sites)")
print(f"{AREA}: {old['n']:,} samples at {len(old['sites']):,} sites (of {old.get('fetched', '?')}) -> {new['n']:,} at "
      f"{len(new['sites']):,}: " + ", ".join(f"{k} {v:,}" for k, v in new["src"].items()))
