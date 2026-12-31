"""the warnings the page itself would show with the new table (todaylive.big_water's own rule), against those it shows now: argv map, folder of the page's scripts, output folder of the build"""
import sys,os,json,io,contextlib; m,SC,R=sys.argv[1:4]; os.environ["AREA"]=m; sys.path.insert(0,SC); import todaylive as t,pandas as pd,numpy as np
b=pd.read_csv(f"{R}/stream_reaches_ranked.csv",usecols=["sid","name","len_m","area_full_km2"],low_memory=False).drop_duplicates("sid").set_index("sid"); sid=np.array(b.index); mi=b.len_m.values/1609; D=json.JSONDecoder().raw_decode(*(lambda s:(s,s.index("{")))(open(f"{R}/today_data.js").read()))[0]; w=json.load(open(f"out/words/{m}/words.json")); F=pd.read_csv(f"out/words/{m}/F.csv",dtype={"site_no":str},low_memory=False); own={int(b.index.get_loc(s)):g for s,g in zip(F.sid,F.site_no)}; print("the page's gauges",len(D["g"]),"| standing on a stretch",len(own))
def strong(folder):
    with contextlib.redirect_stdout(io.StringIO()): L=t.big_water(f"{folder}/{m}_flow.csv.gz.b64",f"{folder}/{m}_flow.json",sid,len(sid),b.area_full_km2.values,own,D["g"],np.zeros(len(sid),bool))
    S,Q=np.zeros(len(sid),int),np.zeros(len(sid),int)
    for k,c,q in L:
        v=0
        for d in q.split(","): v+=int(d,36); (S if c<2 else Q)[v]|=k if c<2 or c==6 else 0
    return S,Q
def byplace(w):
    """words.json goes by the numbers of the page's own build (OLDBUILD): each new stretch takes the words of the old one at its place (carry.match). Without OLDBUILD the numbers must be the same"""
    o=os.environ.get("OLDBUILD")
    if not o: return w
    sys.path.insert(0,"prod6"); import carry; a_,b_=carry.build(o),carry.build(R); k=carry.match(a_,b_); s_=a_[0].sid.values; return {t_:w[s_[v]] for t_,v in zip(b_[0].sid.values,k) if v>=0 and s_[v] in w}
n=np.vectorize(lambda v:bin(int(v)).count("1")); w=byplace(w); old=np.array([w.get(s,[0,0])[0] for s in sid]); oq=np.array([w.get(s,[0,0])[1] for s in sid]); S,Q=strong(sys.argv[4] if len(sys.argv)>4 else "out/page"); lost,new=old&~S,S&~old; print(f"{m}: warnings now {(mi*n(old)).sum():.0f} mile-half-months, with the new table {(mi*n(S)).sum():.0f}; lost {(mi*n(lost)).sum():.1f}, new {(mi*n(new)).sum():.1f}; with the quiet line lost {(mi*n((old|oq)&~(S|Q))).sum():.1f}")
q=pd.DataFrame(dict(river=b.name.values if False else b["name"].values,mh=mi*n(lost),sq=b.area_full_km2.values/2.59)); print(q[q.mh>0].groupby("river").agg(mile_half=("mh","sum"),n=("mh","size"),to=("sq","max")).round(1).sort_values("mile_half",ascending=False).head(12).to_string()); i=[k for k,s in enumerate(sid) if b["name"].iloc[k]=="North Branch Winooski River"]; print("North Branch Winooski lost",round(float((mi*n(lost))[i].sum()),1),"Little River",round(float((mi*n(lost))[[k for k in range(len(sid)) if b["name"].iloc[k]=="Little River"]].sum()),1))
