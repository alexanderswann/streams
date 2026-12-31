"""May a map's cards show today's flow in cfs on a creek without a gauge? python cfstest.py <map> <old|new|blank>: rngmap.py's own test (hidden gauges, July to October), the card's late-summer flow in full, with the old card (lowmix_<map>.csv) or
the one the new map shows (newcard_<map>.csv), each river hidden. On the same 60 days a gauge as rngmap.py, and on all days. Bar: 60 of 100 days within 50 %, not rounded, on both. VERMONT-CFS-TEST-PLAN.md"""
import sys,os,numpy as np,pandas as pd; MAP=sys.argv[1]; os.environ["CARD"]=sys.argv[2]; NEWC,BLANK=sys.argv[2]!="old",sys.argv[2]=="blank"; src=open("rngmap.py").read(); i=src.index("su=np.isin(d.month"); sys.argv=["rngmap.py",MAP,"1.0"]; exec(src[:i])
su=np.isin(d.month,[7,8,9,10]).astype(int); r=np.random.default_rng(0); R=[]
for i in np.flatnonzero(E_):          # (every map's gauges in rngmap.py's order: the same draws)
    for s_ in (0,1):
        k=np.flatnonzero((su==s_)&np.isfinite(err[i]))
        if len(k)>30:
            k6=r.choice(k,60)
            if s_ and g["map"][i]==MAP: ok=lambda k:abs(np.expm1(-err[i,k])); c_=L.card.get((MAP,g.site_no[i]),np.nan); R.append(dict(site=g.site_no[i],name=str(g.get("name",g.site_no)[i])[:34] if "name" in g else "",mi=round(g.km2[i]/2.59,1),riv=riv[i],days=len(k),w50=100*(ok(k6)<=.5).mean(),w25=100*(ok(k6)<=.25).mean(),a50=100*(ok(k)<=.5).mean(),a25=100*(ok(k)<=.25).mean(),off=np.exp(np.median(abs(err[i,k]))),lean=np.exp(np.median(-err[i,k])),card=np.exp(c_),usual=np.exp((cv["K"][z["D"]][i,12:20]).min())*g.km2[i]))
T=pd.DataFrame(R); print(MAP,"card:",("the new map's, soil and climate figures blanked as on the map" if BLANK else "the new map's") if NEWC else "the old","| gauges",len(T),"| with a card flow",int(np.isfinite(T.card).sum()),"| rivers",T.riv.nunique()); print(f"WITHIN 50 %: the same 60 days {T.w50.mean():.1f} | all days {T.a50.mean():.1f}    (within 25 %: {T.w25.mean():.1f} | {T.a25.mean():.1f}; typically x{np.exp(np.log(T.off).median()):.2f} off)")
b=np.random.default_rng(1); v=[T.w50.values[b.integers(0,len(T),len(T))].mean() for _ in range(2000)]; print("the gauges drawn again: 8 in 10 between %.0f and %.0f; 60 or more in %.0f of 100"%(*np.quantile(v,(.1,.9)),100*np.mean(np.array(v)>=60))); pd.set_option("display.width",220); print(T.drop(columns="riv").sort_values("w50").round(2).to_string(index=False))
