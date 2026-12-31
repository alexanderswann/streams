"""THE SECOND BLIND TEST, the usual flow in late summer: at the gauges on rivers of which nobody ever saw a number (closed by lot; their records came from USGS on Dec 31, 2026), the improved model (prod/) against the one of Dec 30 (prod6/, the version in use) and, inside the map's box, the flow the pages had before (raw/old_tables; its rivers never held these gauges, or it is asked anew without them: out/old_closed.npz).
argv: ask <prod or prod6> <maps>   their answers -> out/second_<prod>.npz (no measured flow is read)
      open <maps>                  once, when the model is frozen (out/FROZEN2.json): the comparison by PASS-LINE-2.md -> out/blind2low_<map>.npz
      rehearse <maps>              the same on open rivers (rehearsal.csv)"""
import sys,os,csv,json; import numpy as np; mode=sys.argv[1]; BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}
def who(P,m,reh):
    if reh: r=set(P.river[np.isin(P.site,[q["site"] for q in csv.DictReader(open("rehearsal.csv"))])]); return np.flatnonzero(np.isin(P.river,list(r))&P.gauge&P.known&(P.map==m)),P.closed|np.isin(P.river,list(r))
    c=[q["site"] for q in csv.DictReader(open("closed_rivers_2.csv")) if q["map"]==m]; return np.flatnonzero(P.closed&P.gauge&np.isin(P.site.astype(str),c)),P.closed
if mode in("ask","ask_reh"):
    d,maps=sys.argv[2],sys.argv[3:]; sys.path.insert(0,d); import flowlearn as FL; P=FL.Places(f"{d}/places.npz"); o={}
    for m in maps:
        i,out=who(P,m,mode=="ask_reh"); more=([P.rock[i],P.cold[i]] if hasattr(P,"cold") else [])+([P.shale[i],P.spring[i]] if hasattr(P,"shale") else [])      # (Dec 30's knew neither)
        y,_=FL.usual(P,P.x[i],P.four[i],P.lat[i].astype(float),P.lon[i].astype(float),P.km2[i].astype(float),BX[m],out,*more); o[m+"_site"]=P.site[i].astype(str); o[m+"_y"]=y; print(d,m,"asked for",len(i))
    np.savez_compressed(f"out/second_{d}{'_reh' if mode=='ask_reh' else ''}.npz",**o); sys.exit()
maps=sys.argv[2:]; reh="" if mode=="open" else "_reh"
if mode=="open":
    sys.path[:0]=["code"]; import freeze; J=json.load(open("out/FROZEN2.json")); bad=[f for f,h in J["sha256"].items() if freeze.sha(f)!=h]+([] if freeze.sha(f'{freeze.NOTES}/{J["pass_line"]["file"]}')==J["pass_line"]["sha256"] else ["the pass line"])
    if bad: sys.exit(f"changed since it was frozen: {bad}")
    if any(os.path.exists(f"out/blind2low_{m}.npz") for m in maps): sys.exit("opened already")
    print("frozen",J["frozen"],"| opened",freeze.now())
elif mode!="rehearse": sys.exit("ask, open or rehearse")
sys.path[:0]=["prod"]; import flowlearn as FL,stretches as S,pandas as pd,gzip,base64,io; P=FL.Places("prod/places.npz"); a,b=(np.load(f"out/second_{d}{reh}.npz") for d in ("prod6","prod")); FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"; had=set(pd.read_csv(FM+"F.csv",dtype={"site_no":str},usecols=["site_no"]).site_no); O=np.load(f"out/old_{'reh' if reh else 'closed'}.npz"); O={str(s):k for s,g,k in zip(O["site"],O["gauge"],O["K"]) if g}; rng=np.random.default_rng(5)
for m in maps:
    i,_=who(P,m,bool(reh)); s=P.site[i].astype(str); low=P.low[i].astype(float); A,B=({x:y for x,y in zip(q[m+"_site"],q[m+"_y"])} for q in (a,b)); L=lambda D:np.array([D[x][12:20].min() if x in D else np.nan for x in s]); ea,eb=(np.minimum(abs(L(D)-low),1.5) for D in (A,B)); K={x:O[x] for x in s if x in O}
    t=S.table(f"/Users/mac/Fishing/local/test5-{m}/output/{m}"); at=S.standing(t,t.line.values,P.lat[i],P.lon[i],P.km2[i],P.sid[i].astype(str)); f=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"raw/old_tables5/{m}_flow.csv.gz.b64").read())))).drop_duplicates("sid").set_index("sid"); c=np.array(json.load(open(f"raw/old_tables5/{m}_flow.json"))["shapes"],float)/100; km=t.set_index("sid").km2
    for x,q in zip(s,at):
        if q and x not in K and x not in had and q in f.index and np.isfinite(f.l[q]): K[x]=f.l[q]/100+c[int(f.s[q])]-np.log(km[q])
    eo=np.minimum(abs(L(K)-low),1.5); mi=P.km2[i]/2.59; R=P.river[i]; print(f"\n{m}: {len(i)} gauges on {len(set(R))} rivers; the flow of before known at {int(np.isfinite(eo).sum())}"); T={}
    def row(name,v,x,y,tx,ty,key):
        v=v&np.isfinite(x)&np.isfinite(y)
        if not v.any(): print(f"  {name}: none"); return
        u,k=np.unique(R[v],return_inverse=True); n=np.bincount(k); p,q=np.bincount(k,x[v])/n,np.bincount(k,y[v])/n; j=rng.integers(0,len(u),(4000,len(u))); print(f"  {name:44s} {v.sum():3d} gauges on {len(u):3d} rivers | {tx} {p.mean():.3f}, {ty} {q.mean():.3f}, better in {100*np.mean((p-q)[j].mean(1)>0):.0f} of 100 -> "+("under 5: the open rivers decide" if v.sum()<5 else str(bool(q.mean()<=p.mean()+.03)))); T[key]=(int(v.sum()),p.mean(),q.mean())
    al=np.ones(len(i),bool)
    for nme,v in (("all",al),("under 25 sq mi",mi<25),("limestone, a fifth of the basin or more",P.rock[i]>=.2)): row("A "+nme,v,ea,eb,"Dec 30's","improved",nme)
    for nme,v in (("all",al),("under 25 sq mi",mi<25),("limestone",P.rock[i]>=.2)): row("B in the map's box, "+nme,v,eo,eb,"the page before","improved","box "+nme)
    d=np.exp(low-L(B)); print("  real over estimated, improved: a tenth, half, nine tenths",np.nanquantile(d,[.1,.5,.9]).round(2),"| within a factor of 1.5:",f"{100*np.mean(abs(low-L(B))<np.log(1.5)):.0f} of 100 (Dec 30's {100*np.mean(abs(low-L(A))<np.log(1.5)):.0f})")
    if not reh: np.savez_compressed(f"out/blind2low_{m}.npz",site=s,low=low,old=L(K),dec30=L(A),new=L(B),km2=P.km2[i],rock=P.rock[i])
