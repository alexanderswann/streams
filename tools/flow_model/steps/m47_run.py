"""ways of carrying the gauges' leftover to their neighbours, from m43's pieces: none, now, only between creeks of like rock (a limestone distance in the kernel), the hand places' late-summer leftover too. Mean over the splits; per region: late-summer low (all, under 25 sq mi, limestone, no limestone) and the gauges' days of the year. argv: splits (3 11 12)"""
import os,sys,types,glob; sys.modules["forest"]=types.SimpleNamespace(Alike=None); sys.path.insert(0,"code"); sys.path.append("prod6"); A_=sys.argv[1:]; sys.argv=["x"]; from h1 import *; import flowlearn as FL
old=load(["old"])["old"]; seeds=A_ or ["3","11","12"]; P=FL.Places("prod/places.npz"); assert len(P.site)==n; f=lambda c:X[:,nm.index(c)]; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.clip(np.fmax(np.nan_to_num(f("carbresid"))/100,np.nan_to_num(L[:,ln.index("carb_ws")])),0,1); mp=z["map"]
def left(at,y,w,to,rock,only_near=False,size=None,wide=1.,dn=0.):      # flowlearn.leftover with a limestone distance
    if not len(to): return np.zeros((0,y.shape[1]))
    def cov(a,b):
        d=FL.far(P.xy[a],P.xy[b]); s=abs(P.size[a][:,None]-P.size[b][None]); q=np.exp(-abs(carb[a][:,None]-carb[b][None])/rock) if rock else 1.; return FL.SILL*np.exp(-d/FL.NEAR-s/(size or FL.SIZE))*q+wide*FL.WIDE*np.exp(-d/FL.FAR)*(1 if only_near else q)
    return cov(to,at)@np.linalg.solve(cov(at,at)+np.diag(FL.NOISE*(1+dn*carb[at])/w),y)
VAR={"now":dict(),"repaired":dict(size=1.,wide=0,fade=1.),"no correction":dict(none=1)}
Y={}
for t in ("base",):
    for s in seeds:
        if not all(os.path.exists(f"out/m43{t}s{s}_{a}.npz") for a in range(4)): continue
        R_={v:np.full((n,24),np.nan) for v in VAR}; ar=np.full((n,24),np.nan)
        for a in range(4):
            q=np.load(f"out/m43{t}s{s}_{a}.npz")
            for k in range(int(q["n"])):
                te,A0,tr,L0=q[f"te{k}"],q[f"A0{k}"].astype(float),q[f"tr{k}"],q[f"L0{k}"].astype(float); ar[te]=q[f"ar{k}"]; fu=P.full[tr]; g_=tr[fu]; y=P.t24[g_]-L0[fu]; rl=(P.low[tr]-L0[:,FL.SUMMER].min(1))[:,None]
                for v,o in VAR.items():
                    if o.get("none"): R_[v][te]=A0; continue
                    e=left(g_,y,P.w[g_],te,0,size=o.get("size"),wide=o.get("wide",1.),dn=o.get("dn",0.))*o.get("half",1.); F_=np.clip(1-o.get("fade",0)*carb[te],0,1)[:,None]
                    if o.get("lowonly"): full=A0+e; m0=full[:,FL.SUMMER].min(1)-A0[:,FL.SUMMER].min(1); e=full-FL.LATE*((1-F_[:,0])*m0)[:,None]
                    else: e=A0+e*F_
                    R_[v][te]=e
        Y[t,s]=(R_,ar)
have_=[t for t in ("base",) if all((t,s) in Y for s in seeds)]; print("splits",seeds,"sets",have_)
bl=lambda x,a:np.where(np.isfinite(a),(2*x+a)/3,x); V={"old model":lambda s:old}
for t in have_:
    for v in VAR: V[f"{t}: {v}"]=lambda s,t=t,v=v:bl(Y[t,s][0][v],Y["base",s][1])
O6=np.load("out/v6/places.npz"); key=lambda q:[f"{a}|{b if not c else ''}|{c}" for a,b,c in zip(q["site"],q["map"],q["gauge"])]; at={k:i for i,k in enumerate(key(z))}; to=np.array([at.get(k,-1) for k in key(O6)]); M={}
for t2 in ("base","xown"):
    for s in seeds:
        fs=glob.glob(f"out/m26{t2}s{s}_[0-3].npz")
        if len(fs)<4: continue
        y=np.full((n,24,2,3),np.nan)
        for f_ in fs: q=np.load(f_); y[to[q["i"]]]=q["y"]
        M[t2,s]=y
print("second learners",{k:v.shape for k,v in M.items()})
dk=(1-carb)[:,None]
for t in ("base",):
    F1=lambda s,t=t:bl(Y[t,s][0]["repaired"],Y["base",s][1]); V["repaired, old a third"]=lambda s:(2*F1(s)+old)/3
    for t2 in ("base",):
        if not all((t2,s) in M for s in seeds): continue
        for n_,g_ in (("mean, no leftover",lambda y:y[:,:,1,0]),("mean, gauges' leftover",lambda y:y[:,:,1,1]),("mean, hand places' too",lambda y:y[:,:,1,2]),("mean, theirs, fading",lambda y:y[:,:,1,0]+(y[:,:,1,2]-y[:,:,1,0])*dk),("middle, hand places' too",lambda y:y[:,:,0,2])):
            V[f"{t2} {n_} alone"]=lambda s,g_=g_,t2=t2:bl(g_(M[t2,s]),Y["base",s][1]); V[f"repaired + third {n_}"]=lambda s,g_=g_,t2=t2:(2*F1(s)+g_(M[t2,s]))/3
        V["repaired + third mean, theirs, + old"]=lambda s:(2*F1(s)+M["base",s][:,:,1,2]+old)/4
b=op&np.isfinite(low)&(mp!="")&np.isfinite(old).all(1)
for s in seeds: b&=np.isfinite(Y["base",s][0]["now"]).all(1)
wt=lambda s:1/np.unique(r[s],return_inverse=True,return_counts=True)[2][np.unique(r[s],return_inverse=True)[1]]
def sc(P_,m,g_):
    if g_.startswith("Q"): s=b&have&m; c={"Q Jul-Oct":slice(12,20),"Q rest":[i for i in range(24) if not 12<=i<20]}[g_]; return np.average(np.minimum(abs(P_-T)[s][:,c],1.5).mean(1),weights=wt(s)) if s.sum()>=5 else np.nan
    s=b&m&{"low":mi>0,"low <25":mi<25,"low lime":carb>=.2,"low lime 60":carb>=.6,"low no lime":carb<.05}[g_]; return np.average(np.minimum(abs(P_[:,12:20].min(1)-low)[s],1.5),weights=wt(s)) if s.sum()>=5 else np.nan
def lean(P_,m,k): s=b&m&k; return np.exp(np.median((low-P_[:,12:20].min(1))[s])) if s.sum()>=5 else np.nan
GR=["low","low <25","low lime","low lime 60","low no lime","Q Jul-Oct","Q rest"]; EAST=np.isin(mp,["central_vt","lexington_va","central_pa","se_pa","ne_ct","n_georgia","smokies","w_nc"])
for t,m in (("Virginia",mp=="lexington_va"),("Vermont",mp=="central_vt"),("Pennsylvania",np.isin(mp,["central_pa","se_pa"])),("the eight eastern maps",EAST),("Jackson",mp=="jackson"),("the western maps",~EAST&(mp!=""))):
    print("\n"+t,{g_:int((b&m&(np.ones(n,bool) if g_=="low" else {"low <25":mi<25,"low lime":carb>=.2,"low lime 60":carb>=.6,"low no lime":carb<.05}[g_])).sum()) for g_ in GR[:5]},"| real over estimate on limestone last"); print(f"  {'':38s}"+"".join(f"{g_:>13s}" for g_ in GR))
    for v,F in V.items(): print(f"  {v:38s}"+"".join(f"{np.mean([sc(F(s),m,g_) for s in seeds]):13.3f}" for g_ in GR)+f"   x{np.mean([lean(F(s),m,carb>=.2) for s in seeds]):.2f}")
