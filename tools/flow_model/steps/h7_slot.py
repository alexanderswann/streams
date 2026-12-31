"""my low flow in handflow.py's own slot for a second estimate (r.learned; the middle of it and the neighbours' figure, never under 0.1 cfs where the model has more), with like rock (width .3); fade: none of it from 20 % limestone on. Whole rivers hidden from everything; closed gauges out. argv: maps"""
import sys; exec(open("code/h3_lib.py").read()); P=[]; W0=H.with_learned
def run(q,learn,fade):
    H._trend=lambda a,b,ref,h:T0(a,b,ref,h)*np.exp(-abs(a.carb.values[:,None]-b.carb.values)/.3); H.with_learned=(lambda r,c,half=1.0:W0(r,c,half*(1-np.clip(r.carb.values/fade,0,1)))) if fade else W0
    q=q.assign(keep=np.maximum(q.keep.where(q.tied,0),H.standing(q))); use=q[~q.aside&q.use].reset_index(drop=True); g=H.gate(use); g["springs"]=H.gate(H.usgs_alone(use)); G=groups(q); u,ix=np.unique(G,return_inverse=True); out=np.zeros(len(q)); th=g["learned"]
    if learn: q=q.assign(learned=q.mine); g["learned"]=True; g["springs"]["learned"]=True
    for s in range(3):
        fold=np.random.default_rng(s).permutation(len(u))[ix]%8
        for k in range(8):
            w=q[fold==k].reset_index(drop=True); t=q[fold!=k].reset_index(drop=True); r=w.assign(keep=H.standing(w),cfs=np.exp(w.ours),open=w.ok,free=w.ok,creek=None); r["free"]&=~H.spring_fed(r,t); out[fold==k]+=np.log(np.maximum(H.correct(r,t,g).low.astype(float).values,H.FLOOR))/3
    H._trend,H.with_learned=T0,W0; return out-q.ln_ka.values,g,th
for m in sys.argv[1:]:
    q=pd.read_pickle(f"out/hf_{m}.pkl"); q["site"]=q.site.astype(str); q=q[~q.site.isin(shut)].reset_index(drop=True); i=np.array([pos.get((m,s),-1) for s in q.site]); q["riv"]=np.where(i>=0,z["river"][i],-1); q["tied"]=q.keep>H.standing(q)+1e-9; mine=np.where(i>=0,np.mean([k[i] for k in KS],0),np.nan); q["mine"]=mine+q.ln_ka; J=(q.use&~q.aside&(q.kind!="state")).values&np.isfinite(mine); a,g,th=run(q,False,None); b=run(q,True,None)[0]; c=run(q,True,.2)[0]; c4=run(q,True,.4)[0]; P.append(pd.DataFrame(dict(m=m,riv=[f"{m}{x}" for x in groups(q)],est=(q.est-q.ln_ka).values,c=q.carb,sq=np.exp(q.ln_ka)/2.59,hand=q.kind!="gauge",now=a,half=b,fade=c,fade4=c4,mine=mine))[J]); print(m,J.sum(),"places | theirs takes the trees' half:",th,flush=True)
pd.concat(P).to_pickle(f"out/h7_{sys.argv[1]}.pkl")
