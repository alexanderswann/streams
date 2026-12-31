"""T6b: one or two open gauges in winter against "as usual", on every map. t6b.py <map>... -> out/t6b_<map>.pkl"""
import sys, numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/scripts"); sys.path.insert(0,"bin"); import todaylive as tl
tl.MIN_DAYS=1500; P=tl.PAR; I50,I25,I75=(tl.PC.index(x) for x in (50,25,75)); rng=np.random.default_rng(6); L=lambda t,v: np.interp(v,[a for a,_ in t],[b for _,b in t])
def miles(a,b,c,d): return np.hypot((a-c)*69.0,(b-d)*69.0*np.cos(np.radians((a+c)/2)))
for m in sys.argv[1:]:
    g=pd.read_csv(f"out/t16bg_{m}.csv",dtype={"site_no":str}); g=g[g.days<3].reset_index(drop=True); q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); q=q[q.site_no.isin(g.site_no)&(q.date>="1991-01-01")&(q.cfs>=0)]; U=tl.usual_flow(q,set(g.site_no)); g=g[g.site_no.isin(list(U))].reset_index(drop=True); S=list(g.site_no)
    w=q.pivot_table(index="date",columns="site_no",values="cfs").reindex(columns=S); mo=pd.DatetimeIndex(w.index).month; w=w[np.isin(mo,[12,1,2,3])]; days=sorted(rng.choice(len(w),min(400,len(w)),replace=False)); Y,X,A,rr=g.y.values,g.x.values,g.a.values,g.riv.values; D=miles(Y[:,None],X[:,None],Y[None],X[None]); C=np.exp(-D/P["gp"][0])*np.exp(-np.abs(A[:,None]-A[None])/P["gp"][1])+P["gp"][3]; dg=1+P["gp"][3]+P["gp"][2]
    yr=np.array([U[s][0] for s in S]); u=np.array([U[s][1] for s in S]); R=[]
    for t in days:
        dt=pd.Timestamp(w.index[t]); h=(2*(dt.month-1)+(dt.day-8)/15)%24; i=int(np.floor(h)); f=h-i; uu=u[:,i%24]*(1-f)+u[:,(i+1)%24]*f; us=uu[:,I50]; r=np.log10(np.clip(w.iloc[t].values,.01,None))-us; ok=np.isfinite(r); sd=np.maximum((uu[:,I75]-uu[:,I25])/1.349,.02)
        for k in np.where(ok)[0]:
            b=np.where(ok&(rr!=rr[k])&(D[k]<=P["reach"]))[0]
            if len(b)<2: continue
            c=rng.choice(b,2,replace=False); e1=C[k,c[0]]/dg*r[c[0]]; M=np.array([[dg,C[c[0],c[1]]],[C[c[0],c[1]],dg]]); e2=C[k,c]@np.linalg.solve(M,r[c]); R.append((m,S[k],r[k],e1,e2,us[k]-yr[k],abs(r[k])/sd[k]>.674))
    e=pd.DataFrame(R,columns="map s r e1 e2 ly away".split()); mk=lambda r: 100*L(P["low"],10**(r+np.maximum(e.ly,0)/2*(r<0)))*np.minimum(L(P["high"],10**r),L(P["big"],10**(r+e.ly))); k=mk(e.r); e["d1"],e["d2"],e["du"]=np.abs(mk(e.e1)-k),np.abs(mk(e.e2)-k),np.abs(mk(e.r*0)-k); e.to_pickle(f"out/t6b_{m}.pkl"); print(m,len(S),len(e),flush=True)
