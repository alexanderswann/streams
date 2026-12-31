"""the places the states' crews measured as judges: neither usual flow ever learned from them. Late-summer low: the table the page had (on the stretch the place stands on), against the new model with the place's whole river hidden (mean of three splits), and mixes. The old table may have learned from a gauge on the same river (that favours it): told apart. argv: maps"""
import sys,glob,io,gzip,base64,json; sys.path[:0]=['prod']; import numpy as np,pandas as pd,stretches as S; z=dict(np.load("out/p.npz")); n=len(z["site"]); st=~z["gauge"]&~np.char.isdigit(z["site"].astype(str)); KS=[]
for t in ("","s11","s12"):
    K=np.full((n,24),np.nan)
    for f in glob.glob(f"out/m3{t}_[0-3].npz"): q=np.load(f); K[q["i"]]=q["y"]
    KS.append(K)
low=z["low"]; r=z["river"]; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(z["X"][:,list(z["names"]).index("carbresid")]),100*np.nan_to_num(z["L"][:,ln.index("carb_ws")])); lo=lambda k:k[:,12:20].min(1); known=np.isin(r,r[~st&np.isfinite(low)])
for m in sys.argv[1:]:
    B=f"/Users/mac/Fishing/local/{dict(central_vt='test3',jackson='test3',lexington_va='test4')[m]}-{m}/output/{m}"; b_=S.table(B); d=pd.read_csv(f"/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/flow_{m}.csv").drop_duplicates("sid").set_index("sid"); i=np.flatnonzero(st&(z["map"]==m)&np.isfinite(low)&np.all([np.isfinite(K).all(1) for K in KS],0)); s=S.standing(b_,b_.line.values,z["lat"][i],z["lon"][i],z["km2"][i],np.full(len(i),"")); k=np.isin(s.astype(str),d.index); i,s=i[k],s[k]; e=d.loc[s]; old=e[[f"h{h}" for h in range(12,20)]].values.min(1); ok=~e["div"].values.astype(bool)&~e["dam"].values.astype(bool)&~e.meas.values.astype(bool); old=old-np.log(z["km2"][i]); i,old,s=i[ok],old[ok],s[ok]
    print(f"\n{m}: {len(i)} places on {len(np.unique(r[i]))} rivers, {(~z['closed'][i]).sum()} on open ones")
    for t,v in (("all",mi[i]>0),("under 25 sq mi",mi[i]<25),("limestone 20 % and more",carb[i]>=20),("river nobody had measured before",~known[i]),("3 visits and more",z["n"][i]>=3)):
        if v.sum()<3: continue
        u,iv,c=np.unique(r[i][v],return_inverse=True,return_counts=True); w=1/c[iv]; f=lambda a:np.average(np.minimum(abs(a-low[i])[v],1.5),weights=w); g=lambda h:np.mean([f((1-h)*lo(K[i])+h*old) for K in KS]); b=lambda a:np.exp(np.median((low[i]-a)[v])); print(f"  {t:34s} {v.sum():3d} places, {len(u):3d} rivers | miss: old {f(old):.3f}, new {g(0):.3f}, a third old {g(1/3):.3f}, half {g(.5):.3f} | real over estimate, middle: old x{b(old):.2f}, new x{b(np.mean([lo(K[i]) for K in KS],0)):.2f}")
