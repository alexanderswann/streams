"""the flow model's own "not known" marks against the page's: miles the page has below a dam and the model gives a share, and the other way; and which gauges the model lets speak that the page keeps out"""
import sys,base64,gzip,io,json,numpy as np,pandas as pd
F="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model/maps"; al="".join(chr(c) for c in range(35,126) if c!=92)
for m in ("lexington_va","jackson","central_vt"):
    d=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{F}/{m}_flow.csv.gz.b64").read())))); j=json.load(open(f"{F}/{m}_flow.json"))
    s=open(f"site0/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; s=open(f"root_{m}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; S=D["streams"]["features"]; mi=json.load(open(f"out/mi_{m}.json"))
    # the table's place is on the stretch: nearest vertex of a stretch of like size, within 60 m
    from scipy.spatial import cKDTree
    pts=[];who=[]
    for i,f in enumerate(S):
        g=f["geometry"]
        for l in ([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"]):
            for a,b in zip(l,l[1:]):
                n=max(1,int(np.hypot((b[0]-a[0])*88000,(b[1]-a[1])*111000)/40))
                for k in range(n+1): pts.append((((a[0]+(b[0]-a[0])*k/n))*np.cos(np.radians(d.y.mean()))*111,(a[1]+(b[1]-a[1])*k/n)*111)); who.append(i)
    who=np.array(who); t=cKDTree(pts); dist,ix=t.query(np.c_[d.x if False else d.o*np.cos(np.radians(d.y.mean()))*111,d.y*111],k=25)
    A=np.log(np.array([max(f["properties"].get("a") or 1e-3,1e-3) for f in S])); hit=np.full(len(d),-1)
    for n in range(len(d)):
        c=[(abs(A[who[q]]-d.a[n]/100)+dd,who[q]) for dd,q in zip(dist[n],ix[n]) if dd<.12 and abs(A[who[q]]-d.a[n]/100)<.25]
        if c: hit[n]=min(c)[1]
    d["i"]=hit; ok=d[d.i>=0].drop_duplicates("i").set_index("i"); held=np.array([bool(al.index(c)%8&4) for c in T["cols"]["f"][:len(S)]]); mi=np.array(mi[:len(S)],float)
    w=ok.w.reindex(range(len(S))); has=ok.x.reindex(range(len(S))); P=[f["properties"] for f in S]
    a=held&(has==0).values; b=~held&(w=="d").values; e=held&(w=="d").values
    print(f"{m}: matched {len(ok)} of {len(d)} rows, {mi[ok.index].sum():.0f} of {mi.sum():.0f} mi | page below a dam {mi[held].sum():.1f} mi: model agrees {mi[e].sum():.1f}, side arm {mi[held&(w=='s').values].sum():.1f}, model gives a share {mi[a].sum():.1f}, no row {mi[held&has.isna().values].sum():.1f} | model below a dam, page not {mi[b].sum():.1f}")
    ROWS=globals().setdefault('ROWS',[]); ROWS+=[(m,ok.sid[i],ok.y[i],ok.o[i],P[i].get('n') or '',round(P[i]['a']*.386,1),round(mi[i],2),k) for k,q in (('page: below a dam, model: a share',a),('page: open, model: below a dam',b)) for i in np.flatnonzero(q)]
    for tag,q in (("model gives a share, page says dam",a),("model says dam, page not",b)):
        z=pd.DataFrame([(P[i].get("n") or "(no name)",mi[i],P[i]["a"]*.386) for i in np.flatnonzero(q)],columns="n mi sq".split()); print("  ",tag,"|",", ".join(f"{n} {r.mi:.1f} (to {r.sq:.0f} sq mi)" for n,r in z.groupby("n").agg(mi=("mi","sum"),sq=("sq","max")).sort_values("mi",ascending=False).head(9).iterrows()))
    G={g[0]:g for g in T["g"]}; mg=set(j["gauges"]); print("   gauges: page",len(G),"model",len(mg),"| in the model though below a store:",{s:G[s][4] for s in sorted(mg&set(G)) if G[s][4]},"| natural on the page, not in the model",len([s for s in G if not G[s][4] and s not in mg]))
pd.DataFrame(ROWS,columns='map sid lat lon name sq_mi miles what'.split()).to_csv(sys.argv[1],index=False)
