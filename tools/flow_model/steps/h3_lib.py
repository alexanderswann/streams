"""the cards' low-flow step (handflow.py of claude/sources-water, 188ca839) with each measured place's whole river hidden (its river line and mine together), as it is and with the limestone lead in it, against my own low flow at the same places (m3*.npz: river hidden too). Closed gauges never opened are left out altogether. Late-summer low, ln, clipped at 1.5, each river counts once. argv: maps"""
import sys,os,warnings; warnings.filterwarnings("ignore"); sys.path[:0]=[(os.environ.get("HF","hf")+"/scripts")]; import numpy as np,pandas as pd,os
os.environ.setdefault("AREA","lexington_va"); import handflow as H
N="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model"; z=dict(np.load("out/p.npz")); S=z["site"].astype(str); pos={(a,b):i for i,(a,b) in enumerate(zip(z["map"].astype(str),S))}; op=set(S[z["closed0"]&~z["closed"]]); shut=(set(pd.concat([pd.read_csv(f"{N}/{f}",dtype=str) for f in ("closed_rivers.csv","closed_rivers_2.csv")]).site)-op)|set(S[z["closed"]])
import importlib.util as _u; _s=_u.spec_from_file_location("closed","prod/closed.py"); closed=_u.module_from_spec(_s); _s.loader.exec_module(closed); shut|=closed.still()      # the one list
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
