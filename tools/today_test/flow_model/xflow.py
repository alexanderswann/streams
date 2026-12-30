"""the page's flow against flows the states and the parks measured at places USGS never did (state_flows.csv.gz, use-it/flow-extra; nothing here was learned from them): the usual of the stretch (data/today/<map>_flow.*) times the news
of the gauges within 30 miles on that day, as the page has it (f8.py), and the range shown with it. python xflow.py <map> <page root>; run in the folder of news.npz"""
import numpy as np,pandas as pd,json,gzip,base64,io,sys; m,root=sys.argv[1:3]; P=f"{root}/data/today/{m}_flow"; J=json.load(open(P+".json")); F=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(P+".csv.gz.b64").read())))).set_index("sid"); C=np.array(J["shapes"])/100
R=pd.read_csv(f"{root}/output/{m}/stream_reaches_ranked.csv",usecols=["sid","name","lat","lon","area_full_km2","len_m"],low_memory=False).drop_duplicates("sid"); R=R[R.sid.isin(F.index)&R.area_full_km2.gt(0)].reset_index(drop=True)
A=pd.read_csv("state_flows.csv.gz",low_memory=False); A=A[(A["map"]==m)&(A.how!="estimated")&A.drainage_sqmi.gt(0)]; pl=pd.read_csv("state_places.csv"); us=set(pl[(pl["map"]==m)&pl.at_a_usgs_place.astype(bool)].place)
def stretch(r):      # the drawn stretch of that drainage nearest to the place; none within its own length and half a mile: not told
    d=np.hypot((R.lat-r.lat)*69,(R.lon-r.lon)*69*np.cos(np.radians(r.lat))); k=np.flatnonzero((d<=.5+R.len_m/1609)&(abs(np.log(R.area_full_km2/2.59/r.drainage_sqmi))<.12)); return R.sid[k[np.argmin(d.values[k])]] if len(k) else None
Q=A.drop_duplicates("place"); A["sid"]=A.place.map(dict(zip(Q.place,[stretch(r) for r in Q.itertuples()]))); print(m,"rows",len(A),"places",len(Q),"on a stretch of the page",Q.place.isin(A[A.sid.notna()].place).sum()); A=A[A.sid.notna()&~A.place.isin(us)]
z=np.load("news.npz"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False).iloc[z["D"]].reset_index(drop=True); own,so=z["own"].astype(float),z["so"].astype(float); Z=np.where(own>np.log(.2),np.clip((z["Q"]-own)/so,-2.5,2.5),np.nan)*so; d0=pd.Timestamp("2010-10-01")
A["d"]=pd.to_datetime(A.date.astype(str).str[:10],errors="coerce"); A=A[A.d.notna()]; A=A.groupby(["place","name","sid","lat","lon","drainage_sqmi","d","source"],as_index=False).cfs.median(); A["t"]=(A.d-d0).dt.days
f=F.reindex(A.sid); hx=((A.d.dt.month-1)*2+(A.d.dt.day-8)/15).values; a=np.floor(hx).astype(int); fr=hx-a; U=f.l.values/100+C[f.s.values,a%24]*(1-fr)+C[f.s.values,(a+1)%24]*fr; A["u"]=U; A["x"]=f.x.values; A["lime"]=f.k.values; A["least"]=f.f.values/100; news=[]
for r in A.itertuples():
    if not 0<=r.t<Z.shape[1]: news.append(np.nan); continue
    d=np.hypot((G.lat-r.lat)*69,(G.lon-r.lon)*69*np.cos(np.radians(r.lat))).values; q=np.isfinite(Z[:,r.t])&(d<=30); w=1/np.maximum(d[q],2)**2; news.append((w@Z[q,r.t])/w.sum() if q.any() else np.nan)
A["news"]=news; A["est"]=np.log(np.maximum(np.exp(A.u+A.news),A.least.clip(lower=.01))); A["obs"]=np.log(A.cfs.clip(lower=.01)); s=np.digitize(A.drainage_sqmi,J["sq_mi"]); su=A.d.dt.month.isin([7,8,9,10]).astype(int).values; zz=(A.news/.6).fillna(0).values; c=np.where(zz<-.674,0,np.where(zz>.674,2,1)); T=np.array(J["range"]); lh=T[A.lime.values,s,su,c]; e=np.exp(A.obs-A.est); A["in"]=((e>=lh[:,0])&(e<=lh[:,1])).astype(float); A["over"]=(e>lh[:,1]).astype(float); A["under"]=(e<lh[:,0]).astype(float); A["su"]=su; A["size"]=pd.cut(A.drainage_sqmi,[0,5,25,100,1e9],labels=["<5","5-25","25-100",">100"])
A.to_csv(f"xflow_{m}.csv",index=False); V=A[A.est.notna()&(A.x==0)]
def say(t,q,col="est"):
    if not len(q): return
    g=(q[col]-q.obs); h=q.assign(o=abs(g),w5=((abs(np.expm1(g))<=.5)|((np.exp(q[col])<.1)&(q.cfs<.1))),g=g).groupby("place"); print(f"{t:34s} places {q.place.nunique():3d} readings {len(q):4d} | typical x{np.exp(h.o.median().median()):.2f} | within 50 % {100*h.w5.mean().mean():3.0f} | ours over theirs x{np.exp(h.g.median().median()):.2f}"+(f" | in the range {100*h['in'].mean().mean():3.0f} (more water {100*h.over.mean().mean():.0f}, less {100*h.under.mean().mean():.0f})" if col=="est" else ""))
say("all",V); say("  the usual alone, no news",V,"u"); say("July-October",V[V.su==1]); say("other months",V[V.su==0])
for k,q in V.groupby("size",observed=True): say("  "+k+" sq mi",q)
for k,q in V.groupby("source"): say("  "+k[-60:].strip()[:32],q)
for k,q in V.groupby("lime"): say("  limestone" if k else "  no limestone",q)
