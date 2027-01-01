"""a finished table against the gauges' own records: at each open gauge the page itself puts on a stretch (today_data.js own), the table's usual flow per half-month beside the gauge's own usual (the same file's g: the record's middle per half-month). Not a hidden test: these gauges taught the table; it says whether the file stands on the right creeks. argv: map, build, table, today_data.js"""
import sys,json,io,gzip,base64,os; import numpy as np,pandas as pd
m,B,T,J=sys.argv[1:5]; os.environ["AREA"]=m; sys.path[:0]=[f"{os.path.abspath(B)}/../../scripts","prod"]; import todaylive as tl, closed
t=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{T}/{m}_flow.csv.gz.b64").read()))),dtype={"g":str}).drop_duplicates("sid").set_index("sid"); sh=np.array(json.load(open(f"{T}/{m}_flow.json"))["shapes"],float)
def js(f): s_=open(f).read(); return json.JSONDecoder().raw_decode(s_,s_.index("{"))[0]
D=js(J); M=js(f"{B}/map3d_data.js"); F=[q["properties"] for q in M["streams"]["features"]+((M.get("streams_lake") or {}).get("features") or [])][:D["n0"]]; del M; sid=tl.reach_ids(F,B); G={g[0]:g for g in D["g"]}; off=set(closed.still()); k50=D["pc"].index(50); R=[]; no=0
for i,s in D["own"].items():
    i=int(i); s=str(s)
    if i>=len(sid) or s in off or s not in G or sid[i] not in t.index: continue
    g=G[s]; d=t.loc[sid[i]]
    if d.x==1 or not np.isfinite(d.l): no+=1; continue
    real=10**(g[5]+np.array(g[6],float).reshape(24,-1)[:,k50]/100); est=np.exp((d.l+sh[int(d.s)])/100); R.append((s,sid[i],F[i].get("n") or "",g[4],F[i]["a"]*.386102,10**g[3]*.386102,*np.log(est/real)))
R=pd.DataFrame(R,columns=["g","sid","name","dam","sq","gsq"]+[f"h{h}" for h in range(24)]); E=R[[f"h{h}" for h in range(24)]].values; lo=E[:,12:20]; ok=R.sq/R.gsq; n=ok.between(.8,1.25).values
print(f"{m}: stretches with an open gauge of their own and a usual flow in the table {len(R)} ({R.g.nunique()} gauges), without a figure {no}"); L=np.log(1.5)
for w,z in (("all",np.ones(len(R),bool)),("within 1.25 times the gauge's drainage",n)):
    a=np.abs(E[z]); b=np.abs(lo[z]); print(f"  {w}: {z.sum()} | all year: middle apart {100*(np.exp(np.median(a))-1):.0f} %, within 1.5 times {100*(a<L).mean():.0f} of 100 half-months | July to October: {100*(np.exp(np.median(b))-1):.0f} %, {100*(b<L).mean():.0f} of 100; leans {100*(np.exp(np.median(lo[z]))-1):+.0f} %")
R["jul_oct"]=np.exp(np.median(lo,1)).round(2); R["year"]=np.exp(np.median(E,1)).round(2); print(R.loc[(R.jul_oct>1.8)|(R.jul_oct<.55)|(R.year>1.6)|(R.year<.62),["g","sid","name","dam","sq","gsq","jul_oct","year"]].round(1).to_string())
