"""the one list of gauges kept closed for a test -> prod/closed.csv (read by prod/closed.py), put together from EVERY list there is, each place with its reason: the two lists of the draw (closed_rivers.csv, closed_rivers_2.csv), the learning table's marks, all places on the same rivers by the draw's numbers, by today's numbers (they changed after the draw) and by the learning table's; and, while a map's test isn't opened, every other place on those rivers by the river's name (within 40 miles; not by river line: a side creek laid on the river's line pulled in the whole Snake River) in USGS's list, the old model's tables, the cards' places. Site numbers and names only, no flow is read"""
import csv,glob,os,sys; sys.path[:0]=["code"]; import numpy as np,pandas as pd; from common import core,miles
FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"; rd=lambda f,**k:pd.read_csv(f,dtype={"site":str,"site_no":str},low_memory=False,**k)
A,B,g,raw,F,H=rd("closed_rivers.csv"),rd("closed_rivers_2.csv"),rd("out/g.csv"),rd("raw/gauges.csv"),rd(FM+"F.csv").rename(columns={"site_no":"site","station_nm":"name"}),rd(FM+"hand.csv"); P=dict(np.load("prod/places.npz")); P={k:P[k] for k in ("site","name","river","closed","gauge","lat","lon","map")}; ps=P["site"].astype(str); z=np.load("out/p.npz"); c0=z["closed0"]; t=np.load("out/t.npz"); u=np.load("out/u7.npz"); ts=t["site"].astype(str); us=u["site"].astype(str); assert (z["site"].astype(str)==ps).all()
TEST={"central_vt":"2026-12-31","lexington_va":"2026-12-31","jackson":""}      # the day a map's last test was opened
LEFT={"13018350":"2026-12-30","13051500":"2026-12-30"}      # PASS-LINE.md
W={}      # site -> row
def put(s,m,name,river,why,opened): W.setdefault(s,dict(site=s,map=m,river=river,kind="gauge",name=str(name).strip(),closed_on="2026-12-30",opened_on=opened,learning_table="no",why=why))
def absent(s):
    """why the learning table (code/c1_places.py) doesn't have a gauge of the draw"""
    i=np.flatnonzero(ts==s); k=np.flatnonzero(us==s)
    if not len(i): return "not among the natural gauges now"
    return "led, dammed or built-over water by the stricter word for natural (code/b4_table.py)" if not t["nat"][i[0]] else "no usual flow for a whole year (not measured in every month)" if not len(k) or not np.isfinite(u["U12"][k[0]]).all() else "?"
mp=dict(zip(A.site,A["map"])); inP={}
for i in np.flatnonzero(P["closed"]|c0): inP.setdefault(ps[i],i)
r2m={}
for s,i in inP.items():
    if s in mp: r2m.setdefault(int(P["river"][i]),mp[s])
for s,i in inP.items():      # the learning table's closed places: whole rivers, hand-measured ones too
    m=mp.get(s) or r2m[int(P["river"][i])]; op=TEST[m] if P["closed"][i] or not TEST[m] else "2026-12-30"; put(s,m,P["name"][i],"",("drawn by lot" if s in mp else "on a drawn river")+"; in the learning table, marked closed there"+("" if P["closed"][i] else " until its test on Dec 30"),op); W[s]["learning_table"]="yes"; W[s]["kind"]="gauge" if P["gauge"][i] else "by hand"
for _,q in A.iterrows():      # the draw's places the learning table doesn't have
    if q.site in LEFT: put(q.site,q["map"],q["name"],"","drawn by lot; left the closed set on Dec 30: its low flow had been read by accident in another session's report (PASS-LINE.md)",LEFT[q.site]); W[q.site]["learning_table"]="yes" if (ps==q.site).any() else "no"
    elif q.site not in W: put(q.site,q["map"],q["name"],"","drawn by lot; not in the learning table: "+absent(q.site)+("" if not TEST[q["map"]] else "; in no test, no longer kept since its map's test was opened"),TEST[q["map"]])
for q in g[g.river.isin(set(g[g.site.isin(set(A.site)-set(LEFT))].river))].itertuples():      # the same rivers by today's numbers
    if q.site not in W: m=mp[next(x for x in g[g.river==q.river].site if x in mp)]; put(q.site,m,q.name,"","on a drawn river by today's river numbers, not drawn (over 60 miles off, or not yet in the list of the draw); not in the learning table: "+absent(q.site),TEST[m])
N=[raw[["site","name","lat","lon","comid"]].assign(t="USGS's list"),F[["site","name","lat","lon","comid"]].assign(t="the old model's table"),H.reindex(columns=["site","name","lat","lon","comid"]).assign(t="the old model's hand places"),pd.DataFrame({k:P[k] for k in ("site","name","lat","lon")}).assign(t=np.where(P["closed"],"closed","OPEN in the learning table"))]
for m in TEST: q=pd.read_pickle(f"out/hf_{m}.pkl"); N.append(q[["site","name","lat","lon"]].assign(t="the cards' places")) if not TEST[m] else None
N=pd.concat(N,ignore_index=True); N["site"]=N.site.astype(str); N["core"]=[core(str(x)) for x in N.name]
for m in [m for m in TEST if not TEST[m]]:      # still closed: the widest net, until nothing more is on those rivers
    todo=[s for s in W if W[s]["map"]==m and not W[s]["opened_on"]]
    while todo:
        s=todo.pop(); a=N[N.site==s]; 
        if not len(a): print("without a place:",s); continue
        c=core(W[s]["name"]); near=miles(a.lat.iloc[0],a.lon.iloc[0],N.lat.values.astype(float),N.lon.values.astype(float))<40; hit=N[(N.core==c)&near&(len(c)>2)]
        for q in hit.drop_duplicates("site").itertuples():
            if q.site in W or q.site in LEFT: continue
            ty=sorted(set(N[N.site==q.site].t))
            if "OPEN in the learning table" in ty: print("LOOK: the same name, open in the learning table, not put in:",q.site,q.name,"beside",s); continue
            put(q.site,m,q.name,"",f"on a drawn river by its name within 40 miles (beside {s}); known from {', '.join(ty)}",""); todo.append(q.site); print("by the wide net:",q.site,str(q.name)[:44],"| beside",s,"|",ty)
# one number a river, by all numberings together
S=list(W); id_={s:s for s in S}
def find(x):
    while id_[x]!=x: x=id_[x]
    return x
for src in ([(q.site,("a",q.river)) for q in A.itertuples()],[(q.site,("b",q.river)) for q in B.itertuples()],[(q.site,("g",q.river)) for q in g.itertuples()],[(ps[i],("p",P["river"][i])) for i in range(len(ps))],[(s,("n",core(W[s]["name"]))) for s in S if W[s]["map"]=="jackson"]):
    first={}
    for s,k in src:
        if s in W: k in first and id_.__setitem__(max(find(s),find(first[k])),min(find(s),find(first[k]))); first.setdefault(k,s)
for s in S: W[s]["river"]=find(s)
O=sorted(W.values(),key=lambda q:(q["map"],q["opened_on"]!="",q["opened_on"],q["river"],q["site"])); w=csv.DictWriter(open("prod/closed.csv","w",newline=""),list(O[0])); w.writeheader(); w.writerows(O); D=pd.DataFrame(O)
print(D.groupby(["map","opened_on","learning_table"]).size().to_string()); print("of both older lists missing:",len((set(A.site)|set(B.site))-set(D.site)),"| reason '?':",int(D.why.str.contains(r"\?").sum()),"| open in the learning table though still closed here:",[s for s in D[D.opened_on==""].site if (ps==s).any() and not P["closed"][ps==s].any()])
