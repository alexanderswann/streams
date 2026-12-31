"""the maps' own soils (11g_soils: under each stretch) made a description of the whole basin: the mean over all stretches above, by length, along the map's network -> raw/keep/soil_<map>.npz (every stretch), out/soil.npz (the places, rows as places.npz)"""
import sys,glob; sys.path[:0]=["prod"]; import numpy as np,pandas as pd,stretches as S
z=np.load("prod/places.npz"); DR={"Excessively drained":1,"Somewhat excessively drained":2,"Well drained":3,"Moderately well drained":4,"Somewhat poorly drained":5,"Poorly drained":6,"Very poorly drained":7,"Subaqueous":7}; NM=["drain","hsgA","hsgD","lnksat","wet","claysoil"]; NAMES=[a+"_own" for a in NM]+[a+"_up" for a in NM]; O=np.full((len(z["site"]),len(NAMES)),np.nan)
def built(m):
    for b in (f"/Users/mac/Fishing/local/test5-{m}/output/{m}",f"/Users/mac/Fishing/local/test5-{m}/output/{m}",f"/Users/mac/Fishing/output/{m}"):
        if glob.glob(f"{b}/*/soils_streams.csv"): return b
for m in sys.argv[1:] or [x for x in np.unique(z["map"]) if x]:
    b=built(m); s=S.table(b); q=pd.concat([pd.read_csv(f) for f in glob.glob(f"{b}/*/soils_streams.csv")]).drop_duplicates("sid").set_index("sid").reindex(s.sid); t=q.soil_text.fillna("").astype(str); h=q.soil_hsg.fillna("").astype(str); has=h.str.len().gt(0).values
    A=np.c_[q.soil_drain.map(DR).values.astype(float),np.where(has,h.str.startswith("A").values*1.,np.nan),np.where(has,h.str.contains("D").values*1.,np.nan),np.log(q.soil_ksat.clip(lower=.01).values.astype(float)),np.where(has,(q.soil_wt_cm.fillna(200).values<=45)*1.,np.nan),np.where(has,t.str.contains("clay").values*1.,np.nan)]
    ln=s.length_m.values.astype(float) if "length_m" in s else s.length_mi.values.astype(float) if "length_mi" in s else np.ones(len(s)); w=np.where(np.isfinite(A),ln[:,None],0); v=np.nan_to_num(A)*w; down=s.down.values; left=np.bincount(down[down>=0],minlength=len(s)); todo=list(np.flatnonzero(left==0))
    while todo:
        i=todo.pop(); k=down[i]
        if k<0: continue
        v[k]+=v[i]; w[k]+=w[i]; left[k]-=1
        if left[k]==0: todo.append(k)
    F=np.c_[A,np.where(w>0,v/np.maximum(w,1e-9),np.nan)].astype("f4"); np.savez_compressed(f"raw/keep/soil_{m}.npz",sid=s.sid.values.astype(str),F=F,names=np.array(NAMES)); at=pd.Series(np.arange(len(s)),index=s.sid); i=np.flatnonzero(z["map"]==m); j=at.reindex(z["sid"][i]).values; ok=np.isfinite(j); O[i[ok]]=F[j[ok].astype(int)]; print(m,len(s),"length by",[c for c in s if "length" in c][:3],"places",ok.sum(),"of",len(i),"| clay soil above, share of stretches over a half:",round(float(np.nanmean(F[:,-1]>.5)),2),flush=True)
np.savez_compressed("out/soil.npz",S=O,names=np.array(NAMES))
