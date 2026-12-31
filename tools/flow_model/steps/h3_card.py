"""the cards' low-flow step (handflow.py of claude/sources-water, 188ca839) with each measured place's whole river hidden (its river line and mine together), as it is and with the limestone lead in it, against my own low flow at the same places (m3*.npz: river hidden too). Closed gauges never opened are left out altogether. Late-summer low, ln, clipped at 1.5, each river counts once. argv: maps"""
import sys,warnings; warnings.filterwarnings("ignore"); sys.path[:0]=["hf/scripts"]; import numpy as np,pandas as pd,os
os.environ.setdefault("AREA","lexington_va"); import handflow as H
N="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model"; z=dict(np.load("out/p.npz")); S=z["site"].astype(str); pos={(a,b):i for i,(a,b) in enumerate(zip(z["map"].astype(str),S))}; op=set(S[z["closed0"]&~z["closed"]]); shut=(set(pd.concat([pd.read_csv(f"{N}/{f}",dtype=str) for f in ("closed_rivers.csv","closed_rivers_2.csv")]).site)-op)|set(S[z["closed"]])
KS=[]
for t in ("","s11","s12"):
    K=np.full((len(S),24),np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); K[q["i"]]=q["y"]
    KS.append(K[:,12:20].min(1))
T0,L0=H._trend,H.LIMY
def groups(q):          # a river line, or the river of my table: whichever is wider
    g=np.arange(len(q)); f=lambda a:a if g[a]==a else f(g[a])
    for c in (q.path.values,q.riv.values,q.site.values):
        by={}
        for j,v in enumerate(c):
            if v==v and v!=-1:
                if v in by: g[f(j)]=f(by[v])
                else: by[v]=j
    return np.array([f(a) for a in range(len(q))])
def card(q,rock=None,limy=L0,half=None,seeds=3):
    H._trend=T0 if rock is None else lambda a,b,ref,h:T0(a,b,ref,h)*np.exp(-abs(a.carb.values[:,None]-b.carb.values)/rock)
    H.LIMY=limy; q=q.assign(keep=np.maximum(q.keep.where(q.tied,0),H.standing(q))); use=q[~q.aside&q.use].reset_index(drop=True); g=H.gate(use); g["springs"]=H.gate(H.usgs_alone(use)); G=groups(q); u,ix=np.unique(G,return_inverse=True); out=np.zeros(len(q))
    for s in range(seeds):
        fold=np.random.default_rng(s).permutation(len(u))[ix]%8
        for k in range(8):
            w=q[fold==k].reset_index(drop=True); t=q[fold!=k].reset_index(drop=True); r=w.assign(keep=H.standing(w),cfs=np.exp(w.ours),open=w.ok,free=w.ok); r["free"]&=~H.spring_fed(r,t); r["creek"]=None
            f=H.correct(r,t,g); lo=np.log(np.maximum(f.low.astype(float).values,H.FLOOR)); lear=r.learned.values
            if half is not None: a=half*np.clip(r.carb.values/.2,0,1); lo=np.where(np.isfinite(lear),(1-a)*lo+a*lear,lo)
            out[fold==k]+=lo/seeds
    H._trend,H.LIMY=T0,L0; return out-q.ln_ka.values,g
for m in sys.argv[1:]:
    q=pd.read_pickle(f"out/hf_{m}.pkl"); q["site"]=q.site.astype(str); q=q[~q.site.isin(shut)].reset_index(drop=True); q["i"]=[pos.get((m,s),-1) for s in q.site]; q["riv"]=np.where(q.i>=0,z["river"][q.i],-1); q["tied"]=q.keep>H.standing(q)+1e-9
    J=(q.use&~q.aside&(q.i>=0)&np.isfinite(np.array(KS)[:,q.i]).all(0)&(q.kind!="state")).values; riv=groups(q); mine=np.mean([k[q.i] for k in KS],0); est=(q.est-q.ln_ka).values; A={"the model alone":(q.ours-q.ln_ka).values}; A["the card's step"],g=card(q); print(f"\n{m}: {J.sum()} places judged, {len(np.unique(riv[J]))} rivers | the step uses: trend {g['trend']}, line {g['line']}, learned half {g['learned']}")
    A["neighbours only on like rock (.2)"]=card(q,rock=.2)[0]; A["no neighbours from 10-20 % limestone on"]=card(q,limy=(.1,.2))[0]; A["neighbours up to 40-70 %"]=card(q,limy=(.4,.7))[0]; A["on limestone the learned figure more"]=card(q,half=.5)[0]; A["mine"]=mine; A["middle of the card's and mine"]=(A["the card's step"]+mine)/2; A["on limestone mine, else the card's"]=(1-np.clip(q.carb/.2,0,1))*A["the card's step"]+np.clip(q.carb/.2,0,1)*mine
    c=q.carb.values; sq=np.exp(q.ln_ka.values)/2.59; hand=(q.kind!="gauge").values; C={"all":c>=0,"no gauge there":hand,"under 25 sq mi":sq<25,"rock under 5 %":c<.05,"5-20 %":(c>=.05)&(c<.2),"20-40 %":(c>=.2)&(c<.4),"40 % and more":c>=.4}
    print("  "+" "*40+" | ".join(f"{n} {int((J&v).sum())}" for n,v in C.items()))
    for n,a in A.items():
        e=[]
        for v in C.values():
            v=v&J
            if v.sum()<4: e.append("   -  "); continue
            _,iv,k=np.unique(riv[v],return_inverse=True,return_counts=True); d=est[v]-a[v]; e.append(f"{np.average(np.minimum(abs(d),1.5),weights=1/k[iv]):.3f} (x{np.exp(np.median(d)):.2f})")
        print(f"  {n:38s}  "+" | ".join(e))
    pd.DataFrame(dict(site=q.site,kind=q.kind,carb=c,sq=sq,est=est,riv=riv,J=J,**A)).to_pickle(f"out/h3_{m}.pkl")
