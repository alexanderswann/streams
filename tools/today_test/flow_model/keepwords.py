"""a warning about big water goes only where a measurement backs the lower figure (the overview, 2026-12-30: silence must not read as safe): keepwords.py <map> <words.json: savewords.py> <folder of the old map> <new map's output folder> <folder with the new table, changed in place>
Sets the table's keep and keepq (24 bits, bit 0 early January; todaylive.big_water): the half-months in which the words that stood on the site before (words.json: {stretch: [strong, quiet]}) stay, though the new usual flow alone wouldn't give them.
(1.02: the page rounds the drainage.) They go where the river's own gauge says so: a natural gauge on the stretch, or one on the same river within 1.5 times of its drainage and no store of water between (g, q, m), its usual by the square mile under the line. Another build of the map: the same place (the middle of the old line within 30 m) and size.
And they stand where the exact yearly curve (flow_<map>.csv beside the folder with the table) is over the line and the packed one is not: 90 shapes for a whole map cut a peak by up to a quarter (Jackson: over 15 % off in some half-month on 3 stretches in 10)"""
import sys,json,gzip,base64,io,os,numpy as np,pandas as pd,geopandas as gpd,shapely; m,wj,old,new,O=sys.argv[1:6]; p=f"{O}/{m}_flow.csv.gz.b64"; d=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(p).read()))),dtype={"g":str}); d=d.drop(columns=[c for c in ("keep","keepq") if c in d]); C=np.array(json.load(open(f"{O}/{m}_flow.json"))["shapes"],float); w=json.load(open(wj))
for k in ("q","m"): d[k]=d[k].astype("Int64")
rd=lambda f:pd.read_csv(f"{f}/stream_reaches_ranked.csv",usecols=["sid","name","len_m","area_full_km2"],low_memory=False).drop_duplicates("sid").set_index("sid"); a,b=rd(old),rd(new); g=lambda f,r:gpd.read_file(f"{f}/streams_drawn.gpkg").to_crs(5070).drop_duplicates("sid").set_index("sid").geometry.reindex(r.index).values; s=[k for k in w if k in a.index]; A,B=g(old,a.loc[s]),g(new,b)
i,j=shapely.STRtree(B).query(shapely.line_interpolate_point(A,.5,normalized=True),predicate="dwithin",distance=30); x,y=a.loc[s].area_full_km2.values[i],b.area_full_km2.values[j]; k=(abs(np.log(x/y))<np.log(1.5))|~np.isfinite(x*y); M={}
have=set(i[k]); un=np.array([q for q in range(len(s)) if q not in have],int); nm=lambda q,z:q["name"].reindex(z).fillna("").values      # a river drawn anew beside its old line (fitmap.py): the same name, its drainage within 1.3 times, all three points within 150 m
if len(un):
    c={}
    for z in (.25,.5,.75):
        u,v=shapely.STRtree(B).query(shapely.line_interpolate_point(A[un],z,normalized=True),predicate="dwithin",distance=150); g_=(abs(np.log(a.loc[s].area_full_km2.values[un[u]]/b.area_full_km2.values[v]))<np.log(1.3))&(nm(a,s)[un[u]]==b["name"].fillna("").values[v])
        for u_,v_ in zip(un[u][g_],v[g_]): c.setdefault((u_,z),set()).add(v_)
    more=[(q,v) for q in un if all((q,z) in c for z in (.25,.5,.75)) for v in c[(q,.5)]]; i,j,k=np.r_[i[k],[q for q,_ in more]].astype(int),np.r_[j[k],[v for _,v in more]].astype(int),slice(None); print(f"{m}: {len({q for q,_ in more})} more stretches with words found up to 500 ft beside their old line, of {len(un)}")
for u,v in zip(i[k],j[k]): t=M.setdefault(b.index[v],[0,0]); t[0]|=w[s[u]][0]; t[1]|=w[s[u]][1]
hit=len(set(i[k])); D=json.JSONDecoder().raw_decode(*(lambda t:(t,t.index("{")))(open(f"{new}/today_data.js").read()))[0]; med={q[0]:10**(q[5]+np.array(q[6]).reshape(24,-1)[:,D["pc"].index(50)]/100) for q in D["g"]}; F=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); fit=os.path.join(O,"..","F.csv"); F=pd.read_csv(fit,dtype={"site_no":str},low_memory=False) if os.path.exists(fit) else F; pin=set(F[(F["map"]==m)&(F.yrs>=3)].sid)
sq=b.area_full_km2.reindex(d.sid).values/2.59; line=30*np.maximum(sq,.01)**.37; U=np.exp((d.l.values[:,None]+C[d.s.values])/100); K=np.zeros((len(d),2),int); bits=lambda v:int(sum(1<<h for h in np.flatnonzero(v))); mask=lambda v:np.array([v>>h&1 for h in range(24)],bool); gone=0; stay=0; near=min(json.load(open(f"{O}/{m}_flow.json")).get("big",{}).get("near",.85),.85)
for r in np.flatnonzero(d.sid.isin(M).values):
    st,qu=(mask(v) for v in M[d.sid[r]]); now=(U[r]>=1.02*line[r]) if d.x[r]==0 or d.w[r]=="c" else np.zeros(24,bool); lost=st&~now; back=np.zeros(24,bool)
    if d.sid[r] in pin: back[:]=True
    elif isinstance(d.g[r],str) and d.g[r] in med:
        if pd.notna(d.m[r]) and 67<=d.q[r]<=150: back=med[d.g[r]]*float(d.q[r])/100<line[r]
        if d.x[r]!=0: back[:]=True      # (below a dam and the like: the words go by that gauge as before, not by this table)
    elif d.x[r]!=0 and d.w[r]!="c": back[:]=True      # (no estimate there, before or now: the "not known" lines are the page's own)
    keep=lost&~back; q=qu&~now&~keep&~(U[r]>=near*line[r])&~back; K[r]=bits(keep),bits(q); gone+=int((lost&back).sum()); stay+=int(keep.sum())
raw=os.path.join(O,"..",f"flow_{m}.csv"); add=np.zeros(len(d),bool); extra=0
if os.path.exists(raw):
    E=np.exp(pd.read_csv(raw).drop_duplicates("sid").set_index("sid").reindex(d.sid)[[f"h{h}" for h in range(24)]].values)
    for t in np.flatnonzero(((d.x==0)|(d.w=="c")).values&(sq>1)):
        now=U[t]>=line[t]; st=(E[t]>=line[t])&~now; qu=(E[t]>=near*line[t])&~now&~st&~(U[t]>=near*line[t]); k0=mask(int(K[t,0])); add[t]=(st&~k0).any(); extra+=int((st&~k0).sum()); K[t]=bits(k0|st),bits((mask(int(K[t,1]))|qu)&~(k0|st))
    print(f"{m}: words the 90 shapes would have cut off: {extra} half-months on {int(add.sum())} stretches")
elif "--packed" not in sys.argv: sys.exit(f"STOP: no {raw}: the exact curves (without them: --packed)")
d["keep"],d["keepq"]=K[:,0],K[:,1]; mi=b.len_m.reindex(d.sid).values/1609; n=b.name.reindex(d.sid) if False else b["name"].reindex(d.sid); k=K[:,0]>0; q=K[:,1]>0
print(f"{m}: stretches with words before {len(s)}, found in the new map {hit}; strong words the new flow alone wouldn't give: {stay+gone} half-months; stay {stay} on {int(k.sum())} stretches, {mi[k].sum():.0f} mi ({n[k].value_counts().head(8).to_dict()}); go, a gauge says so: {gone}; the quiet line stays on {int(q.sum())} more places, {mi[q].sum():.0f} mi")
e=base64.b64encode(gzip.compress(d.to_csv(index=False).encode(),9,mtime=1)).decode(); open(p,"w").write("\n".join(e[i:i+100] for i in range(0,len(e),100))+"\n")
