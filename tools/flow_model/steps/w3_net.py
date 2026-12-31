"""does a measured place further down (or up) the same water, on another river, tell what the model misses at a creek? For every open place with a low flow: the known places downstream and upstream of it by NHDPlus V2's lines, the share of the bigger basin they have in common (small / big), the straight distance. -> out/w3.pkl (pairs)"""
import numpy as np,pandas as pd,pyogrio,sys; sys.path[:0]=["prod"]; import flowlearn as FL
z=dict(np.load("out/p.npz")); n=len(z["site"]); FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"; KS=[]
for t in ("","s11","s12"):
    k=np.full((n,24),np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); k[q["i"]]=q["y"]
    KS.append(k[:,12:20].min(1))
e=z["low"]-np.mean(KS,0); M=z["map"].astype(str); S=pd.Series(z["site"].astype(str)); g=pd.read_csv("out/g.csv",dtype={"site":str}).drop_duplicates("site").set_index("site").comid; h=pd.read_csv(FM+"hand.csv",dtype={"site":str},low_memory=False).drop_duplicates("site").set_index("site").comid; st=pd.read_csv("raw/states/places.csv.gz",dtype={"site":str},low_memory=False); print([c for c in st.columns][:30]); stc=st.drop_duplicates("site").set_index("site").comid if "comid" in st else pd.Series(dtype=float); com=S.map(h).fillna(S.map(g)).fillna(S.map(stc)).values.astype(float)
ok=np.isfinite(e)&~z["closed"]&np.isfinite(com); km=z["km2"]; xy=FL.plane(z["lat"],z["lon"]); O=[]
for m in sorted(set(M)-{""}):
    R=f"/Users/mac/Fishing/local/test5-{m}" if m in("central_vt","jackson","lexington_va") else "/Users/mac/Fishing"; v=pyogrio.read_dataframe(f"{R}/data/raw/{m}/_shared/flow/nhdplus_v2.gpkg",columns=["comid","hydroseq","dnhydroseq","totdasqkm"],read_geometry=False).drop_duplicates("comid"); cs=v.comid.values; hs=dict(zip(v.hydroseq,v.comid)); dn={c:hs.get(x) for c,x in zip(v.comid,v.dnhydroseq)}; i=np.flatnonzero(ok&(M==m)); at={}; [at.setdefault(com[a],[]).append(a) for a in i]; c=0
    for a in i:
        q=com[a]; seen=0
        while q is not None and seen<3000:
            for b in at.get(q,[]):
                if b!=a and km[b]>km[a]*1.02: O.append((a,b,km[a]/km[b],np.hypot(*(xy[a]-xy[b])))); c+=1
            q=dn.get(q); seen+=1
    print(m,len(i),"places",c,"pairs",end="; ",flush=True)
p=pd.DataFrame(O,columns=["up","down","share","mi"]); p["same"]=z["river"][p.up]==z["river"][p.down]; p["eu"]=e[p.up]; p["ed"]=e[p.down]; p.to_pickle("out/w3.pkl"); print("\n",len(p)); q=p[~p.same]; cl=lambda x:np.clip(x,-1.5,1.5)
for a,b in ((0,.02),(.02,.05),(.05,.1),(.1,.2),(.2,.4),(.4,1)): k=q[(q.share>a)&(q.share<=b)]; print(f"share {a}-{b}: {len(k)} pairs, r {np.corrcoef(cl(k.eu),cl(k.ed))[0,1]:+.2f}, slope {np.polyfit(cl(k.ed),cl(k.eu),1)[0]:+.2f}, up places {k.up.nunique()}")
