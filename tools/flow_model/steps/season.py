"""Water taken out in summer is missing in summer (the overview, Dec 31, 2026). Where a creek's late-summer low on its card is under half
of what the cards show higher up on it, water goes to the fields (or into the gravel). There the lower flow counts only in the
half-months when water is taken, early July to early October (13th to 19th); in all others the usual flow stays as the page had it, never
lower. Except where USGS measured the creek itself in those months and the measurements lie nearer the lower flow than the page's: then
the lower one stays there too, winter and spring each judged by its own dates. Gauges still kept closed for a test are never read."""
import csv,glob,gzip,importlib.util,io,os
import numpy as np,pandas as pd

TAKEN=np.arange(12,19); PARTS={"winter":[*range(19,24),*range(0,6)],"spring":[*range(6,12)]}      # mid October to March; April to June
HALF,LEAST,DATES=.5,2.,3      # under half of the most above it; that most at least 2 cfs; dates it takes to say otherwise

_s=importlib.util.spec_from_file_location("closed","prod/closed.py"); closed=_s and importlib.util.module_from_spec(_s); _s.loader.exec_module(closed)


def loses(s):
    """True where the card's low is under half of what the cards show higher up on the way. s: stretches.table()"""
    low,km,down=s.low_cfs.values.astype(float),s.km2.values.astype(float),s.down.values; top=low.copy()
    for i in np.argsort(km):
        k=down[i]
        if k>=0 and km[k]>=km[i] and np.isfinite(top[i]): top[k]=np.fmax(top[k],top[i])
    with np.errstate(invalid="ignore"): return (low<HALF*top)&(top>LEAST)


def measured(raw):
    """every open measurement by hand and day of a gauge: site, name, lat, lon, km2, half-month, cfs"""
    if not raw or not os.path.exists(f"{raw}/hand_flows.csv.gz"): return pd.DataFrame(columns=["site","h","cfs"]),pd.DataFrame(columns=["site","name","lat","lon","km2"])
    v=pd.read_csv(f"{raw}/hand_flows.csv.gz",dtype={"site_no":str}); g=pd.read_csv(f"{raw}/gauges_daily.csv.gz",dtype={"site_no":str})[["site_no","date","cfs"]]; w=pd.read_csv(f"{raw}/hand_sites.csv",dtype={"site_no":str}); c=pd.read_csv("raw/gauges.csv",dtype={"site":str}).drop_duplicates("site")
    a=pd.concat([v[["site_no","date","cfs"]],g],ignore_index=True); a=a[~np.array(closed.out(a.site_no))&(a.cfs>=0)]; t=pd.to_datetime(a.date.astype(str).str[:10],errors="coerce"); a=a[t.notna()]; t=t[t.notna()]; a=pd.DataFrame(dict(site=a.site_no.values,day=t.values,h=((t.dt.month-1)*2+(t.dt.day>15)).values,cfs=a.cfs.values.astype(float))).groupby(["site","day"],as_index=False).first()
    p=pd.concat([w.rename(columns={"site_no":"site","area_km2":"km2"})[["site","name","lat","lon","km2"]],c[["site","name","lat","lon","km2"]]]).dropna(subset=["lat","lon","km2"]).drop_duplicates("site"); closed.guard("the season rule's measurements",a.site); return a,p


def keep(s,Q,old,where,raw):
    """Q: ln cfs by half-month with the same cfs off all year, old: as the page had it -> Q by the season, the stretches it changed"""
    a,p=measured(raw); Q=Q.copy(); low=Q.copy(); name=s["name"].fillna("").values if "name" in s else np.full(len(s),""); km,mi=s.km2.values,s.len_m.values/1609; lat,lon=s.lat.values.astype(float),s.lon.values.astype(float); why={}; p=p[p.site.isin(set(a.site))]
    import re; core=lambda x:re.split(r"(?i)\s+(?:(?:at|near|nr|above|abv?|below|blw?|bel)\b|@)",str(x))[0].upper().replace("CREEK","CR").replace("RIVER","R").strip(); pc=np.array([core(x) for x in p.name]); own=[]
    for i in np.flatnonzero(where):
        if not (old[i]>low[i]+np.log(1.1)).any(): continue
        near=p[(pc==core(name[i]))&(np.abs(np.log(p.km2.values/km[i]))<np.log(1.5))&(np.hypot((p.lat.values-lat[i])*69,(p.lon.values-lon[i])*69*np.cos(np.radians(lat[i])))<10)] if name[i] else p[:0]; q=a[a.site.isin(set(near.site))]
        for part,h in PARTS.items():
            x=q[q.h.isin(h)]; n=x.groupby("site").day.nunique().sum() if len(x) else 0
            if n>=DATES:
                y=np.log(np.maximum(x.cfs.values,.01)); w=1/x.groupby(["site","h"]).cfs.transform("size").values; miss=[np.average(np.abs(y-X[i][x.h.values]),weights=w) for X in (low,old)]
                if miss[0]<miss[1]: why.setdefault((name[i],part),[0,n,sorted(set(near.site)),[],[],[]]); e=why[(name[i],part)]; e[0]+=mi[i]; e[3].append(np.exp(np.average(y,weights=w))); e[4].append(np.exp(low[i][h].mean())); e[5].append(np.exp(old[i][h].mean())); continue
            Q[i][h]=np.maximum(low[i][h],old[i][h])
        if (Q[i]!=low[i]).any(): own.append(i)
    for i in own:      # the season's own lowest half-month stands on the card (a creek usually lowest in late October missed it)
        c=float(s.low_cfs.values[i]); u=np.exp(old[i][TAKEN]); Q[i][TAKEN]=np.log(np.maximum(u+min(c-u.min(),0),max(c,.001)))
    own=np.array(own,int); print(f"season: {int(where.sum())} stretches, {mi[where].sum():.1f} mi lose water on the way down; {len(own)} of them, {mi[own].sum():.1f} mi, keep the page's flow outside early July to early October: "+", ".join(f"{k or 'unnamed'} {v:.1f}" for k,v in pd.Series(mi[own]).groupby(name[own]).sum().sort_values(ascending=False).head(12).items()))
    for (k,part),(m_,n,g,y,l,o) in sorted(why.items()): print(f"  measured otherwise: {k}, {part}, {m_:.1f} mi: {n} dates at {', '.join(g)}, about {np.mean(y):.0f} cfs; the lower flow says {np.mean(l):.0f}, the page {np.mean(o):.0f}")
    return Q,own
