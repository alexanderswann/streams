import sys, geopandas as gpd, pandas as pd, numpy as np
WT="/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c"; sys.path.insert(0, WT+"/scripts"); import todaylive as tl
m, root = sys.argv[1:3]; F=f"/Users/mac/Fishing/data/raw/{m}/_shared/flow"; held, v = tl.held_back(F, f"{root}/output/{m}/context/nid_dams.gpkg")
s=gpd.read_file(f"{F}/gauge_sites.gpkg").drop_duplicates("site_no").to_crs(5070); s["km2"]=pd.to_numeric(s.drain_area_va,errors="coerce")*2.589988
j=gpd.sjoin(gpd.GeoDataFrame(s[["site_no","station_nm","km2"]],geometry=s.buffer(600),crs=5070),v[["totdasqkm","days","geometry"]]); j["o"]=np.abs(np.log(j.totdasqkm.clip(lower=.05)/j.km2.clip(lower=.05))); j=j[j.o<.5].sort_values("o").drop_duplicates("site_no")
j[["site_no","station_nm","km2","days"]].to_csv(f"out/gdays_{m}.csv",index=False); print(m); print(j[j.days>=3].sort_values("days")[["site_no","station_nm","km2","days"]].round(1).to_string(index=False))
