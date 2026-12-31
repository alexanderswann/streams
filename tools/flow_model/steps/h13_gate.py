"""the cards' own test (gate_learned() of handflow.py) with my low flow in the slot (river hidden: m3*.npz, 25-mile square hidden: m3sq_*.npz): which maps let it in, and how far off the cards then are with whole rivers hidden; like rock on. Closed gauges out. argv: maps"""
import sys,os; HF_=os.environ.get("HF","hf"); exec(open("code/h3_lib.py").read()); sys.path[:0]=["prod"]; P=[]; SQ=np.full(len(S),np.nan)
for f in range(4): q=np.load(f"out/m3sq_{f}.npz"); SQ[q["i"]]=q["y"][:,12:20].min(1)
H._trend=lambda a,b,ref,h:T0(a,b,ref,h)*np.exp(-abs(a.carb.values[:,None]-b.carb.values)/.3)
def run(q,g,learn):
    g=dict(g,springs=dict(g["springs"])); 
    if learn: q=q.assign(learned=q.mine); g["learned"]=g["springs"]["learned"]=float(learn)
    G=groups(q); u,ix=np.unique(G,return_inverse=True); out=np.zeros(len(q))
    for s in range(3):
        fold=np.random.default_rng(s).permutation(len(u))[ix]%8
        for k in range(8):
            w=q[fold==k].reset_index(drop=True); t=q[fold!=k].reset_index(drop=True); r=w.assign(keep=H.standing(w),cfs=np.exp(w.ours),open=w.ok,free=w.ok,creek=None); r["free"]&=~H.spring_fed(r,t); out[fold==k]+=np.log(np.maximum(H.correct(r,t,g).low.astype(float).values,H.FLOOR))/3
    return out-q.ln_ka.values,G
for m in sys.argv[1:]:
    q=pd.read_pickle(f"out/{HF_}_{m}.pkl"); q["site"]=q.site.astype(str); q=q[~q.site.isin(shut)].reset_index(drop=True); i=np.array([pos.get((m,s),-1) for s in q.site]); q["riv"]=np.where(i>=0,z["river"][i],-1); q["tied"]=q.keep>H.standing(q)+1e-9; AC=np.where(z["lon"]>-100,np.log(1.16),0.) if not os.environ.get("RAW") else 0*z["lon"]; mine=np.where(i>=0,np.mean([k[i] for k in KS],0)+AC[i],np.nan); q["mine"]=mine+q.ln_ka; q["mine_sq"]=np.where(i>=0,SQ[i]+AC[i],np.nan)+q.ln_ka; q["keep"]=np.maximum(q.keep.where(q.tied,0),H.standing(q))
    if os.environ.get("LEAN","0")!="0":      # (what the model misses around by the cards' reading, the place's own river, or its square, not heard)
        import lean as LN; q["ln_ka_"]=q.ln_ka; G0=groups(q); sq_=(q.x.floordiv(H.SQUARE_M)*1e5+q.y.floordiv(H.SQUARE_M)).to_numpy(); T_=q.assign(group=G0); t_=(q.use&~q.aside&(q.kind!="state")).to_numpy()&np.isfinite(q.mine.to_numpy(float)); by=T_[t_]
        for c_,g_ in (("mine",G0),("mine_sq",sq_)): q[c_]=q[c_]+LN.lean(T_,by,(by.est-by[c_]).to_numpy(float),g_[:,None]==g_[t_][None])
    use=q[~q.aside&q.use].reset_index(drop=True)
    g0=H.gate(use); g0["springs"]=H.gate(H.usgs_alone(use)); u=use.assign(learned=use.mine,learned_sq=use.mine_sq); u=u[np.isfinite(u.learned)&np.isfinite(u.learned_sq)].reset_index(drop=True); on,rows=H.gate_learned(u,g0["trend"],g0["line"]); print(f"{m:13s} theirs in the slot: {g0['learned']!s:5s} | mine: {on!s:5s} | "+" | ".join(f"{r[0]} hidden, {r[1]} places: x{r[2][0]:.2f} -> x{r[3][0]:.2f}, rms {r[2][2]:.2f} -> {r[3][2]:.2f} {'ok' if r[4] else 'no'}" for r in rows),flush=True)
    J=(q.use&~q.aside&(q.kind!="state")).values&np.isfinite(mine); a,G=run(q,g0,False); b=run(q,g0,on or 1.)[0]; P.append(pd.DataFrame(dict(m=m,riv=[f"{m}{x}" for x in G],est=(q.est-q.ln_ka).values,c=q.carb,sq=np.exp(q.ln_ka)/2.59,hand=q.kind!="gauge",now=a,mid=b,mine=(q.mine-q.ln_ka).values,on=on>0,share=on/2))[J])
LO="" if os.environ.get("LEAN","0")!="0" else "o"; P=pd.concat(P); P["gated"]=np.where(P.on,P.mid,P.now); P.to_pickle(f"out/h13{HF_[2:]}{LO}_{sys.argv[1]}.pkl")
