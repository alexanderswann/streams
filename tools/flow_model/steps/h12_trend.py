"""Jackson with the neighbours' correction forced on or off. Whole rivers hidden; the states' places judge too; closed gauges out"""
import sys; exec(open("code/h3_lib.py").read()); C=[("the bare model",None,None,None),("trend off (the sixth)",False,None,None),("trend on (today's)",True,None,None),("trend on, like rock",True,.3,None),("trend off, mine in the slot",False,None,"mine"),("trend on, like rock, mine",True,.3,"mine")]
for m in sys.argv[1:]:
    q=pd.read_pickle(f"out/hf_{m}.pkl"); q["site"]=q.site.astype(str); q=q[~q.site.isin(shut)].reset_index(drop=True); i=np.array([pos.get((m,s),-1) for s in q.site]); q["riv"]=np.where(i>=0,z["river"][i],-1); q["tied"]=q.keep>H.standing(q)+1e-9; mine=np.where(i>=0,np.mean([k[i] for k in KS],0),np.nan); q["keep"]=np.maximum(q.keep.where(q.tied,0),H.standing(q)); J=(q.use&~q.aside).values; sq=np.exp(q.ln_ka.values)/2.59; ng=(q.kind!="gauge").values; V={"all":J,"no gauge there":J&ng,"those under 25 sq mi":J&ng&(sq<25),"25 and more":J&(sq>=25),"in my table":J&np.isfinite(mine)}; est=(q.est-q.ln_ka).values; G=groups(q); u,ix=np.unique(G,return_inverse=True); print(m," | ".join(f"{n} {v.sum()} on {len(np.unique(G[v]))}" for n,v in V.items())); use=q[~q.aside&q.use].reset_index(drop=True); g0=H.gate(use); s0=H.gate(H.usgs_alone(use)); print("  the gate here says: trend",g0["trend"],"| for spring creeks",s0["trend"]); A={}
    for n,tr,rock,le in C:
        H._trend=T0 if rock is None else lambda a,b,ref,h:T0(a,b,ref,h)*np.exp(-abs(a.carb.values[:,None]-b.carb.values)/rock)
        if tr is None: a=(q.ours-q.ln_ka).values
        else:
            g=dict(g0,trend=tr,learned=bool(le)); g["springs"]=dict(s0,trend=tr,learned=bool(le)); Q=q.assign(learned=mine+q.ln_ka) if le else q; out=np.zeros(len(q))
            for s in range(3):
                fold=np.random.default_rng(s).permutation(len(u))[ix]%8
                for k in range(8):
                    w=Q[fold==k].reset_index(drop=True); t=Q[fold!=k].reset_index(drop=True); r=w.assign(keep=H.standing(w),cfs=np.exp(w.ours),open=w.ok,free=w.ok,creek=None); r["free"]&=~H.spring_fed(r,t); out[fold==k]+=np.log(np.maximum(H.correct(r,t,g).low.astype(float).values,H.FLOOR))/3
            a=out-q.ln_ka.values
        A[n]=a; f=lambda v:np.average(np.minimum(abs(est-a)[v],1.5),weights=1/np.unique(G[v],return_counts=True)[1][np.unique(G[v],return_inverse=True)[1]]); print(f"  {n:28s} "+" | ".join(f"{f(v):.3f} x{np.exp(np.median((est-a)[v])):.2f}" if v.sum()>3 else "-" for v in V.values()),flush=True)
    rng=np.random.default_rng(5); v=J&ng&(sq<25); e=lambda n:pd.Series(np.minimum(abs(est-A[n])[v],1.5)).groupby(G[v]).mean().values; a,b=e("trend off (the sixth)"),e("trend on (today's)"); k=rng.integers(0,len(a),(2000,len(a))); print(f"  trend on better than off on small creeks in {100*np.mean((a-b)[k].mean(1)>0):.0f} of 100 redraws of the rivers")
