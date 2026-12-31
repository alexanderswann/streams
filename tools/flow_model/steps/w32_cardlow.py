"""the card's late-summer flow (handflow.usual_lows: each summer's lowest monthly mean, July to October, the middle summer since 2011) at every open natural gauge, against the lowest half-month's middle flow of my table (t24): how far apart, and by what. Closed gauges aren't in w7.npz -> out/w32.npz (site, card ln cfs, years)"""
import sys; sys.path[:0]=["prod","hf0/scripts"]; import os; os.environ.setdefault("AREA","lexington_va"); import numpy as np,pandas as pd,handflow as H
W=np.load("out/w7.npz"); Q=np.exp(W["q"].astype(float)); Q[Q<=.0101]=0.; site=W["site"].astype(str); day=pd.date_range("1950-01-01",periods=len(Q)); mo,yr=day.month.values,day.year.values; Y=np.full((yr.max()-1949,Q.shape[1]),np.nan)
for y in range(1950,yr.max()+1):
    M=[]
    for m in (7,8,9,10):
        r=(yr==y)&(mo==m); q=Q[r]; n=np.isfinite(q).sum(0); M.append(np.where(n>=25,np.nansum(q,0)/np.maximum(n,1),np.nan))
    Y[y-1950]=np.min(M,0)      # (nan where a month is missing)
yl=pd.DataFrame(Y.T,index=site,columns=np.arange(1950,yr.max()+1)); print("FIRST_YEAR",H.FIRST_YEAR,"MONTHS",H.MONTHS); n=yl[[c for c in yl if c>=H.FIRST_YEAR]].notna().sum(axis=1); own=np.exp(np.log(yl[[c for c in yl if c>=H.FIRST_YEAR]].clip(lower=H.FLOOR)).median(axis=1)).where(n>=5); np.savez("out/w32.npz",site=site,card=np.log(own.values),years=n.values)
P=np.load("prod/places.npz"); at=pd.Series(np.arange(len(site)),index=site); g=np.flatnonzero(P["gauge"]&~P["closed"]&np.isfinite(P["t24"]).all(1)&np.isin(P["site"].astype(str),site)); c=np.log(own.values)[at.reindex(P["site"][g].astype(str)).values]; mine=P["t24"][g][:,12:20].min(1)+np.log(P["km2"][g]); d=c-mine; ok=np.isfinite(d); mp=P["map"][g].astype(str); mi=P["km2"][g]/2.59; print("P.low of a gauge is my half-month low:",np.nanmax(abs(P["low"][g]-P["t24"][g][:,12:20].min(1))))
q=lambda s:(f"{s.sum():4d} gauges | card over mine: tenth x{np.exp(np.percentile(d[s],10)):.2f} middle x{np.exp(np.median(d[s])):.2f} nine tenths x{np.exp(np.percentile(d[s],90)):.2f} | over 1.5 times apart {100*np.mean(abs(d[s])>np.log(1.5)):.0f} %") if s.sum()>3 else f"{s.sum()} gauges"
print("all of the country",q(ok)); big=mine>np.log(.3)
for m in sorted(set(mp)-{""}): print(f"{m:14s}",q(ok&(mp==m)),"| mine over .3 cfs:",f"x{np.exp(np.median(d[ok&big&(mp==m)])):.2f}" if (ok&big&(mp==m)).sum() else "")
for a,b in ((0,5),(5,15),(15,50),(50,200),(200,9999)): print(f"{a}-{b} sq mi",q(ok&(mi>=a)&(mi<b)))
np.savez("out/w32b.npz",g=g,d=d)
