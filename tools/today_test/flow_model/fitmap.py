"""a map's features file fitted to another build of the same map, by place and not by number (a new build numbers its stretches again): fitmap.py <map> <old map's output folder> <old ftx csv> <new map's output folder> <F.csv> <folder for the new files>
-> ftx_<map>.csv, F.csv (the gauges' stretches), match_<map>.csv (sid, old: the same stretch of the old map, or the nearest in place and size where same is False: springfit.py). A new stretch is an old one where the middle and both quarter points of its line lie within NEAR m of the same old line and the drainage agrees within 1.5 times; or where each of the three lies on some old line of its size, because only the cuts between stretches moved (then the one at its middle); or where the river was drawn anew beside its old line: all three within FAR m of one old line of the same name, the drainage within 1.3 times. Any other takes the basin's figures of the old
stretch nearest in miles and in size, and no national segment of its own (lexuse.py then gives it its near neighbours' figures). The next stretch down: the old link where both ends are matched, else the line whose head lies at this one's end.
Stops (exit 1) where under 95 % of the miles are matched, or a gauge finds no stretch. A gauge whose old stretch is gone is looked for by its own position (context/gauges.gpkg of the new map: the river may have been drawn beside it before, Flat Creek by 530 ft)."""
import sys,os,numpy as np,pandas as pd,geopandas as gpd,shapely; NEAR,FAR=30,150; m,old,fx,new,FC,out=sys.argv[1:7]; os.makedirs(out,exist_ok=True); rd=lambda d:pd.read_csv(d+"/stream_reaches_ranked.csv",low_memory=False).drop_duplicates("sid").reset_index(drop=True)
x=pd.read_csv(fx,low_memory=False).drop_duplicates("sid").reset_index(drop=True); r=rd(new); L=lambda d,ids:gpd.read_file(d+"/streams_drawn.gpkg").to_crs(5070).drop_duplicates("sid").set_index("sid").geometry.reindex(ids).values; ga,gb=L(old,x.sid),L(new,r.sid); assert not pd.isna(gb).any(),"a stretch without a line"
A=x.area.clip(lower=.01).values.astype(float); B=r.area_full_km2.fillna(r.area_km2).clip(lower=.01).values.astype(float); n=len(r); t=shapely.STRtree(ga); P=[shapely.line_interpolate_point(gb,q,normalized=True) for q in (.25,.5,.75)]
c={}      # the old lines near each of the three points
for p in P:
    i,j=t.query(p,predicate="dwithin",distance=NEAR); d=shapely.distance(p[i],ga[j])
    for a,b,e in zip(i,j,d): c.setdefault((a,b),[]).append(e)
Q=pd.DataFrame([(a,b,len(v),np.mean(v)) for (a,b),v in c.items()],columns=["i","j","n","d"]); Q["r"]=abs(np.log(B[Q.i]/A[Q.j])); Q=Q[Q.r<np.log(1.5)]; Q["s"]=Q.d/NEAR+Q.r*3
al=[set() for _ in P]; mid={}
for q,p in enumerate(P):
    i,j=t.query(p,predicate="dwithin",distance=NEAR); k=abs(np.log(B[i]/A[j]))<np.log(1.5); al[q]|=set(i[k])
    if q==1: mid=set(zip(i[k],j[k]))
part=(al[0]&al[1]&al[2])-set(Q.i[Q.n==3]); cut=Q.i.isin(part)&np.array([(a,b) in mid for a,b in zip(Q.i,Q.j)],bool); Q=Q[(Q.n==3)|cut]; print("matched across cuts that moved:",Q.i[Q.n<3].nunique()); Q=Q.sort_values("s").drop_duplicates("i"); mt=np.full(n,-1); mt[Q.i]=Q.j; c={}; na,nb=x["name"].fillna("").values,r["name"].fillna("").values; un=np.flatnonzero(mt<0)
for p in P:
    i,j=t.query(p[un],predicate="dwithin",distance=FAR); i=un[i]; k=(abs(np.log(B[i]/A[j]))<np.log(1.3))&(na[j]==nb[i]); d=shapely.distance(p[i],ga[j])
    for a,b,e in zip(i[k],j[k],d[k]): c.setdefault((a,b),[]).append(e)
V=sorted((np.mean(v)/FAR+3*abs(np.log(B[a]/A[b])),a,b) for (a,b),v in c.items() if len(v)==3)
for _,a,b in V:
    if mt[a]<0: mt[a]=b
print("matched to a line drawn up to 500 ft beside:",int((mt[un]>=0).sum())); mi=r.len_m.values/1609; ok=mt>=0
print(f"{m}: {n} stretches, the old map {len(x)}; the same stretch found for {100*ok.mean():.1f} %, {100*mi[ok].sum()/mi.sum():.1f} % of the miles; same number {int((x.sid.values[mt[ok]]==r.sid.values[ok]).sum())}; drainage within 2 %: {100*(Q.r<.02).mean():.1f} %")
xy=lambda la,lo:np.c_[lo*np.cos(np.radians(44)),la]*69.; from scipy.spatial import cKDTree; dd,jj=cKDTree(xy(x.lat.values,x.lon.values)).query(xy(r.lat.values,r.lon.values),k=60); un=np.flatnonzero(~ok); src=mt.copy()
for i in un: src[i]=jj[i][np.argmin(dd[i]/2+abs(np.log(A[jj[i]]/B[i])))]
N=x.iloc[src].reset_index(drop=True); N["sid"]=r.sid.values; N["area"]=B
for k in ("name","region","drainage","strahler","elev_m","gradient_pct","rock","carb_ws","below_div","len_m","lat","lon","canopy_pct","air_aug"):
    if k in r and k in N: N[k]=r[k].values if k!="carb_ws" else r[k].fillna(N[k]).values
bad=~ok|~pd.Series(N.v2km2/N.area).between(1/3,3).values; N.loc[bad,["comid","v2km2"]]=np.nan; N.loc[~ok,"path"]=np.nan
# below a dam: as the old map had it; a stretch without an old one as the old one beside it, of its river and size, or else by the new map's own mark (that one names natural lakes too: Lower Slide Lake on the Gros Ventre)
beside=ok|((x["name"].fillna("").values[src]==r["name"].fillna("-").values)&(abs(np.log(A[src]/B))<np.log(1.3)))
if "below_dam" in r: N["below"]=np.where(beside,N.below.fillna(False).astype(bool),r.below_dam.notna()&(r.below_dam.astype(str)!="False"))
back={}; [back.setdefault(int(o),[]).append(i) for i,o in enumerate(mt) if o>=0]; ox=pd.Series(np.arange(len(x)),index=x.sid); hd=shapely.STRtree(shapely.get_point(shapely.line_merge(gb),0)); en=shapely.get_point(shapely.line_merge(gb),-1); i,j=hd.query(en,predicate="dwithin",distance=2); k=i!=j; i,j=i[k],j[k]; o=np.argsort(B[j]); G=np.full(n,-1); G[i[o]]=j[o]      # of several, the biggest
D=G.copy(); via=0; KN=np.zeros(n,bool)
for a in np.flatnonzero(ok):
    s=x.dn.iloc[mt[a]]; b=back.get(int(ox[s]),[]) if isinstance(s,str) and s in ox else []
    if len(back[int(mt[a])])>1: continue      # one old stretch is several new ones: the lines tell
    b=[v for v in b if B[v]>=.95*B[a]]
    if len(b)==1: D[a]=b[0]; via+=1; KN[a]=True
    elif len(b)>1 and D[a] not in b: D[a]=min(b,key=lambda v:shapely.distance(en[a],gb[v]))
N["dn"]=[r.sid[v] if v>=0 else "" for v in D]; print("next stretch down: known links",via,"| by the lines",int(((D>=0)).sum())-via,"| both ways the same",f"{100*(D==G)[(G>=0)&(D>=0)].mean():.1f} %")
seen=np.zeros(n,int)      # no ring by a link of ours (the old map has two of its own, at braids: they stay)
for a in range(n):
    b,p=a,[]
    while b>=0 and seen[b]==0: seen[b]=1; p.append(b); b=D[b]
    if b>=0 and seen[b]==1:
        q=[v for v in p[p.index(b):] if not KN[v]]; print("a ring at",r.sid[b],"cut" if q else "of the old map's own links: stays")
        if q: D[q[-1]]=-1; N.loc[q[-1],"dn"]=""
    for v in p: seen[v]=2
F=pd.read_csv(FC,dtype={"site_no":str},low_memory=False); g=F.index[(F["map"]==m)&F.sid.isin(ox.index)]; lost=[]; gp=gpd.read_file(new+"/context/gauges.gpkg").to_crs(5070); GP=dict(zip(gp["site"].astype(str),gp.geometry.values))
for a in g:
    o=int(ox[F.sid[a]]); b=back.get(o,[])
    if not b: q=np.flatnonzero(abs(np.log(B/A[o]))<np.log(1.3)); q=q[np.argsort(shapely.distance(shapely.line_interpolate_point(ga[o],.5,normalized=True),gb[q]))[:1]] if len(q) else q; b=[int(v) for v in q if shapely.distance(shapely.line_interpolate_point(ga[o],.5,normalized=True),gb[v])<150]
    if b: F.loc[a,"sid"]=r.sid[min(b,key=lambda v:abs(np.log(B[v]/A[o])))]
    else:
        s=GP.get(str(F.site_no[a])); q=np.flatnonzero(abs(np.log(B/A[o]))<np.log(1.3)); e=shapely.distance(s,gb[q]) if s is not None and len(q) else np.array([np.inf])
        if e.min()<100: F.loc[a,"sid"]=r.sid[q[e.argmin()]]; print("found by its own position:",F.station_nm[a],round(e.min()*3.28),"ft")
        else: lost.append(F.station_nm[a])
print("gauges with a stretch",len(g)-len(lost),"of",len(g),"lost:",lost); fl=f"../sm10/fl_{m}.csv"
if os.path.exists(fl):      # what the measured springs above a stretch give at their least (floor1.py): to the same stretch of the new map; a stretch without an old one gets what the biggest that runs into it has
    S=pd.read_csv(fl).drop_duplicates("sid").set_index("sid"); Z=S.reindex(x.sid.values[np.maximum(mt,0)]).reset_index(drop=True); Z.loc[~ok]=np.nan; Z=Z.fillna(0); v=Z.f3.values.copy()
    for a in np.argsort(B):
        if D[a]>=0 and not ok[D[a]] and v[a]>v[D[a]]: Z.loc[D[a]]=Z.loc[a]; v[D[a]]=v[a]
    Z.insert(0,"sid",r.sid.values); Z.to_csv(f"{out}/fl_{m}.csv",index=False); print("springs' floor on",int((S.f3>0).sum()),"stretches of the old map,",int((v>0).sum()),"of the new one")
pd.DataFrame(dict(sid=r.sid,old=[x.sid[int(v)] for v in src],same=ok)).to_csv(f"{out}/match_{m}.csv",index=False); N.to_csv(f"{out}/ftx_{m}.csv",index=False); F.to_csv(f"{out}/F.csv",index=False); (100*mi[ok].sum()/mi.sum()<95 or lost) and sys.exit("NOT FITTED")
