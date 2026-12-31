"""The weather test's result by the limits fixed in WEATHER-TEST-PLAN.md. judge.py [names of the sources shown, comma; all]"""
import json,gzip,sys,datetime as dt,os,numpy as np,pandas as pd
H=os.path.dirname(os.path.abspath(__file__))+"/"; MAPS=["central_vt","lexington_va","jackson"]; CAND=["nbm","ecmwf","gfs","avg3"]; show=sys.argv[1].split(",") if len(sys.argv)>1 else ["now"]+CAND+["real","arch","none"]
plus=lambda d,k:(dt.date.fromisoformat(d)+dt.timedelta(k)).isoformat(); wk=lambda d:"%d-%02d"%dt.date.fromisoformat(d).isocalendar()[:2]
rows=[]; tw=[]; wxr=[]; big={}
for m in MAPS:
    f=H+f"out_{m}.json.gz"
    if not os.path.exists(f): continue
    o=json.load(gzip.open(f)); D=json.load(open(H+f"days_{m}.json")); ix={d:i for i,d in enumerate(D["t"])}; RA=np.array(D["real_all"],float); s=np.nanmean(RA,0); lo,hi=ix[o["days"][0]],ix[o["days"][-1]]+3; b=D["t"][lo+int(np.nanargmax(s[lo:hi+1]))]; big[m]=(b,round(float(s[ix[b]]),2)); G=np.array([g[3] for g in o["g"]])
    A=np.array(D["arch"]["a"],float)
    for d in o["days"]:
        near=-1<=(dt.date.fromisoformat(d)-dt.date.fromisoformat(b)).days<=1 or 0<=(dt.date.fromisoformat(b)-dt.date.fromisoformat(d)).days<=3
        for k in (1,2,3):
            t=o["truth"].get(plus(d,k)); 
            if not t: continue
            rr=o["pred"][d]["real"][k][2]
            for src in list(o["pred"][d])+["none"]:
                q=o["pred"][d]["now" if src=="none" else src][0 if src=="none" else k][0]
                for n,(a,c) in enumerate(zip(q,t[0])):
                    if a and c: rows.append((m,d,k,src,n,a[0],c[0],a[4]<.92 or a[2]>.15 and a[3]>60,c[4]<.92 or c[2]>.15 and c[3]>60,a[6],c[6],rr[n] if rr[n] is not None else np.nan,near))
            T=o["temp"].get(plus(d,k),{})
            for src in list(o["pred"][d])+["none"]:
                q=o["pred"][d]["now" if src=="none" else src][0 if src=="none" else k][1]
                for (site,_),a in zip(o["th"],q):
                    if a and site in T and a[1]=="here": tw.append((m,d,k,src,site,a[0],T[site],near))
            for src,v in D["src"].items():
                i=ix[d]+k; wxr.append((m,d,k,src,np.nanmean(np.abs(np.array(v[d]["r"][k])+np.array(v[d]["sn"][k])/7-RA[:,i])),np.nanmean(np.array(v[d]["r"][k])+np.array(v[d]["sn"][k])/7-RA[:,i]),np.nanmean(np.abs(np.array(v[d]["a"][k])-A[:,i])),np.nanmean(np.array(v[d]["a"][k])-A[:,i])))
X=pd.DataFrame(rows,columns="m d k src n r rt w wt s st rain near".split()); X["e"]=(X.r-X.rt).abs(); X["es"]=(X.s-X.st).abs(); X["wk"]=X.d.map({d:wk(d) for d in X.d.unique()}); X["odd"]=X.wk.str[-1].astype(int)%2==1
T=pd.DataFrame(tw,columns="m d k src site t tt near".split()); T["e"]=(T.t-T.tt).abs(); T["wk"]=T.d.map({d:wk(d) for d in T.d.unique()}); T["odd"]=T.wk.str[-1].astype(int)%2==1 if len(T) else []
pc=lambda v:100*(10**v-1); maps=[m for m in MAPS if (X.m==m).any()]
def miss(x,c="e"): return x.groupby(["src","m"])[c].mean().unstack().mean(axis=1)
print("biggest storm (day, inches over the map):",big,"\ndays",{m:X[X.m==m].d.nunique() for m in maps},"gauges",{m:X[X.m==m].n.nunique() for m in maps},"weeks",X.wk.nunique())
def line(n,x,c="e",f=pc): v=miss(x,c); print(f"  {n:38s}"+"  ".join(f"{s} {f(v[s]):.1f}" for s in show if s in v))
for k,n in ((1,"tomorrow"),(2,"in two days"),(3,"in three")):
    x=X[X.k==k]; print(f"FLOW {n}: miss in percent"); line("all days",x); line("0.5 in of rain or more",x[x.rain>=.5]); line("without the biggest storm",x[~x.near]); [line(m,x[x.m==m]) for m in maps]
print("HIGH WATER tomorrow (said the day before; of the days over the line, share warned; false alarms per right one)")
x=X[X.k==1]; HW={}
for s in show:
    q=x[x.src==s]; a=[(q[q.m==m].w&q[q.m==m].wt).sum() for m in maps]; b=[q[q.m==m].wt.sum() for m in maps]; c=[(q[q.m==m].w&~q[q.m==m].wt).sum() for m in maps]; HW[s]=(sum(a)/max(sum(b),1),sum(c)/max(sum(a),1)); print(f"  {s:6s} {100*HW[s][0]:.1f} of 100 ({sum(a)} of {sum(b)}); {HW[s][1]:.2f}","| by map",[f"{100*i/max(j,1):.0f} of 100, {l/max(i,1):.2f}" for i,j,l in zip(a,b,c)])
print("SCORE tomorrow: mean miss in points"); line("all",x,"es",lambda v:v); [line(m,x[x.m==m],"es",lambda v:v) for m in maps]
if len(T):
    for m,Tm in T.groupby("m"):
        for k in (1,2,3): v=Tm[Tm.k==k].groupby("src").e.mean(); print(f"WATER {k} day(s) ahead, {m}, F:","  ".join(f"{s} {v[s]:.2f}" for s in show if s in v),f"({Tm[Tm.k==k].site.nunique()} thermometers)")
Z=pd.DataFrame(wxr,columns="m d k src rain bias air airb".split()); print("WEATHER itself, tomorrow: rain miss in, lean in, air miss F, lean F"); print(Z[(Z.k==1)&Z.src.isin(show)].groupby(["m","src"])[["rain","bias","air","airb"]].mean().round(3).to_string())
# the verdict
def judge(x,cand,col,lead_real,draws=2000,seed=1):
    p=x.groupby(["m","wk","src"])[col].agg(["sum","count"]).unstack("src"); W=sorted(x.wk.unique()); rng=np.random.default_rng(seed); ms=sorted(x.m.unique()); S={}; C={}
    for s in ("now",cand,"real"):
        S[s]=np.array([[p["sum"][s].get((m,w),0) for w in W] for m in ms],float); C[s]=np.array([[p["count"][s].get((m,w),0) for w in W] for m in ms],float); S[s]=np.nan_to_num(S[s]); C[s]=np.nan_to_num(C[s])
    f=lambda i,s:(S[s][:,i].sum(1)/np.maximum(C[s][:,i].sum(1),1)).mean(); al=np.arange(len(W)); g=f(al,"now")-f(al,cand); full=f(al,"now")-f(al,"real"); b=[(lambda i:f(i,"now")-f(i,cand))(rng.integers(0,len(W),len(W))) for _ in range(draws)]; lo,hi=np.percentile(b,[2.5,97.5]); by=[S["now"][i].sum()/C["now"][i].sum()-S[cand][i].sum()/C[cand][i].sum() for i in range(len(ms))]
    return g,full,lo,hi,dict(zip(ms,np.round(by,4)))
if "nbm" in show:
    print("\nVERDICT for tomorrow's flow (gain in log10; the real rain's gain; 95 % range; by map)")
    for c in CAND:
        ok=[]
        for n,q in (("all",x),("without the storm",x[~x.near]),("odd weeks",x[x.odd]),("even weeks",x[~x.odd])):
            g,full,lo,hi,by=judge(q,c,"e",1); good=g>=.25*full>0 and lo>0 and min(by.values())>=0; ok.append(good); print(f"  {c:6s}{n:18s} gain {g:+.4f} of {full:+.4f} = {100*g/full if full else 0:.0f} %, range {lo:+.4f} to {hi:+.4f}, by map {by} {'meets' if good else 'does not meet'}")
        hw=HW[c][0]>=HW["now"][0]-.01 and HW[c][1]<=HW["now"][1]; print(f"     high water: warned {100*HW[c][0]:.1f} against {100*HW['now'][0]:.1f}, false per right {HW[c][1]:.2f} against {HW['now'][1]:.2f}: {'meets' if hw else 'does not meet'}  => {'CHANGE' if all(ok) and hw else 'stay'}")
    if len(T):
        y=T[T.k==1]
        for c in CAND: g,full,lo,hi,by=judge(y,c,"e",1); print(f"  water {c:6s} gain {g:+.2f} F, range {lo:+.2f} to {hi:+.2f} {'meets' if g>=.2 and lo>0 else 'does not meet'}")
