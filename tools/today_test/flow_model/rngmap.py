"""(the card's low in full or in half, the card of today's main: python rng3.py <share> <old|new> [write]) the range for the page, second round: from the hidden gauges (rngtab.py) and, for creeks, from the places USGS only visited, on the day of the visit (visits.csv), with the level mixed as lexflow.py does (half the card's low, its river hidden too)"""
import numpy as np,pandas as pd,json,glob,sys; MAP=sys.argv[1]; SH=float(sys.argv[2]); NEW=False; DRY=len(sys.argv)<=3
z=np.load("news.npz"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); g=G.iloc[z["D"]].reset_index(drop=True); R=np.load("rainadd.npz"); w=slice(int(R["t0"]),int(R["t1"])); d=pd.date_range("2010-10-01",periods=z["Q"].shape[1])[w]; P=np.load("page.npz")["page"].astype(float); Q,new,so=[z[k][:,w].astype(float) for k in ("Q","new","so")]; cv=np.load("cvk.npz"); c0=pd.read_pickle("cv.pkl"); riv=c0["g"][z["D"]]; S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False)
L=pd.concat([pd.read_csv(f,dtype={"site":str}).assign(map=f[7:-4]) for f in glob.glob("lowmix_*.csv")]).drop_duplicates(["map","site"]).set_index(["map","site"]); L["card"]=L.ours+L.c
import os      # the low flow the map's cards show now, its river hidden (newcard.py), and the usual flow with the figures blanked that the map's stretches lack (f3blank.py), where they are made
if os.path.exists(f"newcard_{MAP}.csv") and os.environ.get("CARD")!="old": N_=pd.read_csv(f"newcard_{MAP}.csv",dtype={"site":str}).drop_duplicates("site"); L=pd.concat([L[L.index.get_level_values(0)!=MAP],N_.assign(map=MAP,card=N_.ours+N_.c).set_index(["map","site"])[["card"]]])
if os.path.exists(f"cv_blank_{MAP}.pkl") and os.environ.get("CARD","blank")=="blank": B_=pd.read_pickle(f"cv_blank_{MAP}.pkl"); cv=dict(K=B_["K"],Kh=B_["Kh"])
Tw=np.array([0]*10+[.2,.5,.8,.9,1,1,1,1,1,.9,.5,.2]+[0]*2,float)
def shift(maps,sites,k,km):      # as lexflow.py: half the card's low, the same cfs all year -> what is added to ln, by half-month
    c=L.card.reindex(pd.MultiIndex.from_arrays([maps,sites])).values; l0=k[:,12:20].min(1); s=SH*np.clip(c-(l0+np.log(km)),-2.5,2.5); s=np.where(np.isfinite(s),s,0); return np.log(np.maximum(np.exp(k)+(np.exp(l0+s)-np.exp(l0))[:,None],.9*np.exp(l0+s)[:,None]))-k
def at(D,x): a=np.floor(x).astype(int); f=x-a; return D[a%24]*(1-f)+D[(a+1)%24]*f
hx=(d.month-1)*2+(d.day-8)/15; sg=shift(g["map"].values,g.site_no.values,cv["K"][z["D"]],g.km2.values); est=new+P+np.array([at(v,hx.values) for v in sg]); lg=lambda v:np.log(np.maximum(np.exp(v),.05)); err=lg(Q)-lg(est); E_=~g["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]).values; sw=P/so; O=[]
su=np.isin(d.month,[7,8,9,10]).astype(int); mi=g.km2.values/2.59; r=np.random.default_rng(0)
for i in np.flatnonzero(E_):
    for a in (0,1):
        k=np.flatnonzero((su==a)&np.isfinite(err[i])); 
        if len(k)>30: k=r.choice(k,60); O.append(pd.DataFrame(dict(src="gauge",m=g["map"][i],id="g%d"%i,riv=riv[i],mi=mi[i],su=a,z=sw[i,k],e=err[i,k])))
V=pd.read_csv("visits.csv",dtype={"site_no":str},low_memory=False); V=V[V.est.notna()&V["map"].isin(g["map"][E_].unique())]; ka=S.ka.where(S.ka>0,S.area).values; sv=shift(S["map"].values,S.site.values,cv["Kh"],ka); dv=pd.to_datetime(V.date.astype(str).str[:10]); e=lg(V.obs.values)-lg(V.est.values+np.array([at(sv[i],np.array([x]))[0] for i,x in zip(V.i.values,((dv.dt.month-1)*2+(dv.dt.day-8)/15).values)])); O.append(pd.DataFrame(dict(src="visit",m=V["map"].values,id=["v%d"%i for i in V.i],riv=c0["gh"][V.i.values],mi=V.mi.values,su=V.mo.isin([7,8,9,10]).astype(int).values,z=((V.est-V.usual)/.6).values,e=e)))
D=pd.concat(O,ignore_index=True); D["s"]=np.digitize(D.mi,[5,25,100]); D["c"]=np.where(D.z<-.674,0,np.where(D.z>.674,2,1)); D["w"]=1/D.groupby(["id","su"]).e.transform("size"); D["lex"]=D.m==MAP
D["carb"]=np.where(D.id.str[0]=="g",g.carb_ws.reindex(D.id.str[1:].astype(int)).values,S.carb_ws.reindex(D.id.str[1:].astype(int)).values); D["k"]=(D.carb.fillna(0)>=.3).astype(int); D["w"]/=D.groupby("riv").id.transform("nunique")      # each river counts once
wq=lambda e,w,q:(lambda o:e[o][min(np.searchsorted(np.cumsum(w[o])/w.sum(),q),len(e)-1)])(np.argsort(e))
def qs(D,k): return np.array([wq(D.e.values[k],D.w.values[k],q) for q in (.1,.9)])
def table(D):      # by limestone and size, then season and the neighbours' water; a class with few rivers leans on the one above it
    T=np.zeros((2,4,2,3,2)); E=lambda k:D.riv[k].nunique(); mixq=lambda k,b,h:(lambda n:(n*qs(D,k)+h*b)/(n+h) if n>2 else b)(E(k)); al=qs(D,np.ones(len(D),bool))
    for l in (0,1):
        kl=(D.k==l).values
        for s in range(4):
            b=mixq((D.s==s).values,al,4); b=mixq(kl&(D.s==s).values,b,6)
            for a in (0,1):
                c_=mixq(kl&(D.s==s).values&(D.su==a).values,b,15)
                for c in range(3): T[l,s,a,c]=mixq(kl&(D.s==s).values&(D.su==a).values&(D.c==c).values,c_,25)
    return T
def ins(T,D): lo,hi=T[D.k,D.s,D.su,D.c,0],T[D.k,D.s,D.su,D.c,1]; return ((D.e>=lo)&(D.e<=hi)).astype(float)
R_=lambda q:(lambda p:f"x{np.exp(p.groupby('riv').a.median().median()):.2f} within 50 % {100*p.groupby('riv').i.mean().mean():.0f} within 25 % {100*p.groupby('riv').j.mean().mean():.0f} ({p.riv.nunique()} rivers, middle {np.exp(p.groupby('riv').e.median().median()):.2f})")(q.assign(a=abs(q.e),i=abs(np.expm1(-q.e))<=.5,j=abs(np.expm1(-q.e))<=.25))
for nm,q in ((MAP,D[D.lex]),("East",D)): print(nm,"gauges, Jul-Oct",R_(q[(q.src=="gauge")&(q.su==1)]),"| other months",R_(q[(q.src=="gauge")&(q.su==0)]),"| visits",R_(q[q.src=="visit"]),"| visits Jul-Oct",R_(q[(q.src=="visit")&(q.su==1)]))
q=D[D.lex&(D.src=="gauge")&(D.su==1)]; q=q.assign(a=abs(q.e),i=abs(np.expm1(-q.e))<=.5,j=abs(np.expm1(-q.e))<=.25).groupby("id")[["a","i","j"]].agg(dict(a="median",i="mean",j="mean")); TEST=dict(gauges=len(q),within50=int(round(100*q.i.mean())),within25=int(round(100*q.j.mean())),times_off=round(float(np.exp(q.a.median())),2),days="July-October 2020 to 2024, each river hidden"); print("TEST",TEST,"days",d[0].date(),d[-1].date()); DRY or json.dump(TEST,open(f"test_{MAP}.json","w"))
rv=pd.unique(D.riv); fo=dict(zip(np.random.default_rng(1).permutation(rv),np.arange(len(rv))%10)); D["f"]=D.riv.map(fo); f=lambda q:q.groupby(["riv","id"])["in"].mean().groupby("riv").mean().mean();
# Lexington's rivers are harder to tell than the rest of the East: its ranges are stretched until 8 days in 10 are inside on its own hidden rivers
def stretch(D):      # apart for limestone and not; no end of a range over 8 times off
    T=table(D); q=D[D.lex]; V=[]
    for l in (0,1):
        r=q[q.k==l]; r=r if r.riv.nunique()>=5 else q; v=min(np.arange(1,2.5,.05),key=lambda v:abs(f(r.assign(**{"in":ins(np.clip(v*T,-np.log(8),np.log(8)),r)}))-.8)); T[l]=np.clip(v*T[l],-np.log(8),np.log(8)); V.append(round(float(v),2))
    return T,V
D["in"]=0.; D["in0"]=0.; FF=[]
for q in range(10): T_,v=stretch(D[D.f!=q]); FF.append(v); D.loc[D.f==q,"in"]=ins(T_,D[D.f==q])
print("stretch, each tenth of the rivers left out",FF)
n=lambda q:f"{100*f(q):.0f} % ({q.riv.nunique()})"
print("inside, the river left out (rivers):"); print(pd.DataFrame({(a,b):{**{s:n(q) for s,q in D[(D.k==i)&(D.src==b)].groupby("s")},"all":n(D[(D.k==i)&(D.src==b)])} for i,a in ((0,"no limestone"),(1,"limestone")) for b in ("gauge","visit")}).to_string()) if 0 else None; print("Lexington:",{k:n(q) for k,q in D[D.lex].groupby("src")},{k:n(q) for k,q in D[D.lex].groupby("k")},"all",n(D[D.lex]),"| East all",n(D))
print("Lexington by size",{k_:n(q) for k_,q in D[D.lex].groupby(["k","s"])},"season",{k_:n(q) for k_,q in D[D.lex].groupby("su")}); print("lean (real over estimate) by river:",{(k,s):round(float(np.exp(q.groupby("riv").e.median().median())),2) for (k,s),q in D.groupby(["k","s"])})
T_,v=stretch(D); print("stretch",v)
# a class whose own hidden gauges on this map lie outside the range on most days (each river once): its ends are moved out to where 8 of their days in 10 are inside (Vermont's two clay brooks; the rule was written down before: VERMONT-CFS-TEST-PLAN.md)
for l,s,a in np.ndindex(2,4,2):
    q=D[D.lex&(D.src=="gauge")&(D.k==l)&(D.s==s)&(D.su==a)]
    if not len(q): continue
    i0=f(q)      # (their own river left out of the range: D["in"])
    if i0<.5:
        w_=(1/q.groupby("riv").e.transform("size")).values; lo,hi=wq(q.e.values,w_,.1),wq(q.e.values,w_,.9); b=np.exp(T_[l,s,a]).round(2).tolist(); T_[l,s,a,:,0]=np.minimum(T_[l,s,a,:,0],lo); T_[l,s,a,:,1]=np.maximum(T_[l,s,a,:,1],hi); print("widened: limestone",l,"size class",s,"July-October" if a else "other months",f"({q.riv.nunique()} rivers): inside {100*i0:.0f} -> {100*f(q.assign(**{'in':ins(T_,q)})):.0f} of 100 | was",b,"now",np.exp(T_[l,s,a]).round(2).tolist())
T=np.exp(T_); print(np.round(T,2).tolist()); DRY or json.dump(dict(sq_mi=[5,25,100],lime=.3,range=np.round(T,2).tolist(),inside=round(f(D[D.lex]),2),rivers=int(D[D.lex].riv.nunique())),open(f"range_{MAP}.json","w"))
