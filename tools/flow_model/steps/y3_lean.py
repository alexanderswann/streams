"""where my low flow leans by the card's quantity, and whose reading of the visits it is: at gauges (own days) and at places read by hand, all fourteen maps; hidden rivers"""
import sys,os; os.environ.setdefault("HF","hf"); exec(open("code/h3_lib.py").read()); P=np.load("prod/places.npz"); AC=np.where(z["lon"]>-100,np.log(1.16),0.); M=np.mean(KS,0)+AC; K0=np.array([f"{a}:{b}" for a,b in zip(P["map"].astype(str),P["site"].astype(str))]); at={k:j for j,k in enumerate(K0)}
for m in "lexington_va central_vt central_pa se_pa ne_ct n_georgia smokies w_nc jackson or_cascades s_sierra feather_yuba".split():
    f=f"out/hfg_{m}.pkl" if os.path.exists(f"out/hfg_{m}.pkl") else f"out/hf_{m}.pkl"; q=pd.read_pickle(f); q["site"]=q.site.astype(str); q=q[~q.site.isin(shut)&q.use&~q.aside].reset_index(drop=True); i=np.array([pos.get((m,x),-1) for x in q.site]); q=q[i>=0].reset_index(drop=True); i=i[i>=0]; q["mine"]=M[i]; q["y"]=(q.est-q.ln_ka); q["read"]=z["low"][i]+AC[i]; q["riv"]=z["river"][i]; q["sq"]=z["km2"][i]/2.59; q["g"]=z["gauge"][i]; q=q[np.isfinite(q.mine)&np.isfinite(q.read)]
    o=[]
    for t,s in (("gauges",q.g),("gauges <25",q.g&(q.sq<25)),("by hand",~q.g&(q.kind!="state")),("by hand <25",~q.g&(q.kind!="state")&(q.sq<25))):
        w=q[s]; w1=1/w.groupby("riv").site.transform("size"); av=lambda v:np.exp(np.average(np.clip(v,-1.5,1.5),weights=w1)) if len(v) else np.nan; o.append(f"{t} {len(w)}: mine/card's reading x{av(w.mine-w.y):.2f}, mine/my reading x{av(w.mine-w.read):.2f}, my reading/theirs x{av(w.read-w.y):.2f}")
    print(f"{m:13s}"," | ".join(o))
