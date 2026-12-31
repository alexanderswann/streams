"""what only our maps' stretches have (rock, springs, canopy, heights), as in c1_places.py -> out/l_<map>.npz"""
from common import *; import sys
LC=["carb_ws","on_carb","carb5","qvol","yvol","yv5","unc","ice","canopy_pct","air_aug","ssgw","be","bair","bmx","h1200","h1800","h2400","h3000","elev_m","gradient_pct","strahler"]; per=["s8","s_all","tn_all"]
for m in sys.argv[1:] or MAPS:
    x=pd.read_pickle(f"{FM}ft_{m}.pkl"); s=np.load(f"out/s_{m}.npz"); x=x.drop_duplicates("sid").set_index("sid").reindex(s["sid"]); L=x[LC+per].astype(float)
    for c in per: L[c]=np.log((L[c]/s["km2"]).clip(lower=1e-4)).where(L[c].notna())
    np.savez_compressed(f"out/l_{m}.npz",L=L.values.astype("f4"),names=np.array(list(L.columns),"U20"),sid=s["sid"]); print(m,len(L),"without",int(L.elev_m.isna().sum()),"missing",L.isna().mean().round(2)[lambda v:v>.05].to_dict())
