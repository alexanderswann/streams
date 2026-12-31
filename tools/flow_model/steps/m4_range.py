"""how far off a day's figure may be -> prod/range.json. From every open gauge of the 14 maps' regions (its river hidden) and every day somebody came by and measured. The miss grows with the like places' own disagreement (class k), falls with size; July-October apart from the rest; low, usual and high water apart. Eight days in ten inside; told on rivers left out"""
import os,sys,json,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import e1_daily as E,pandas as pd
K,QQ=np.full((n,24),np.nan),np.full((n,2),np.nan)
for f_ in glob.glob("out/m3_[0-3].npz"): q_=np.load(f_); K[q_["i"]]=q_["y"]; QQ[q_["i"]]=q_["q"]
np.savez_compressed("out/m3.npz",K=K,Q=QQ); sp=QQ[:,1]-QQ[:,0]; use=live&opn; G=np.flatnonzero(opn&np.isfinite(K[rows]).all(1)&(np.isfinite(Q).sum(1)>300)); rg=np.random.default_rng(0); O=[]; ok3=np.isfinite(K).all(1); print("places",ok3.sum(),"spread share",np.percentile(sp[ok3],[20,40,60,80]).round(2))
N=np.array(Parallel(4)(delayed(news)(i,use) for i in G))
for a,i in enumerate(G):
    e=Q[i]-(onday(K[rows[i]][None])[0]+la[rows[i]]+N[a]); t=np.flatnonzero(np.isfinite(e)); t=rg.choice(t,min(700,len(t)),replace=False); O.append(pd.DataFrame(dict(i=rows[i],mi=z["km2"][rows[i]]/2.59,mo=mo[t],nw=N[a][t],e=e[t],src="gauge",o=Q[i][t],t=t)))
import subprocess; exec(open("code/e8_all.py").read().split("v[\"new\"]=np.nan")[0].split("import e1_daily as E,pandas as pd")[1]); v["nw"]=np.nan; v["new"]=np.nan
for i,q in v.groupby("i"): w=newsat(i,q.d.values); v.loc[q.index,"nw"]=w; v.loc[q.index,"new"]=onday(K[i][None])[0][q.d.values]+la[i]+w
v["o"]=np.log(np.maximum(v.cfs,.01)); O.append(pd.DataFrame(dict(i=v.i,mi=z["km2"][v.i]/2.59,mo=v.mo,nw=v.nw,e=v.o-v.new,src="visit",o=v.o,t=v.d)))
D=pd.concat(O,ignore_index=True).dropna(); D["riv"]=r[D.i]; D["sp"]=sp[D.i]; D["map"]=z["map"][D.i]; D.to_pickle("out/m4_days.pkl"); print(D.groupby("src").i.nunique().to_dict(),len(D))
