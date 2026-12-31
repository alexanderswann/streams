"""which range fits the old usual flow with the new news? from t33's days: the page's old range, the new one, the wider of the two; days in 100 inside, a place counts once, and how wide (high end over low end)"""
import json,numpy as np,pandas as pd
d=pd.read_pickle("out/t33.pkl"); R=json.load(open("prod/range.json")); W=json.load(open("out/wide.json")); old={m:np.log(np.array(json.load(open(f"out/page_4ae/{m}_flow.json"))["range"])) for m in d["map"].unique()}; T=np.log(np.array(R["range"])); s0=np.searchsorted([5,25,100],d.mi,"right"); s1=np.searchsorted(R["sq_mi"],d.mi,"right"); n=(d.f1-d.un).values; w1=np.where(n<-.25,0,np.where(n>.25,2,1)); r0=np.array([old[m][c,s,e,w] for m,c,s,e,w in zip(d["map"],d.c,s0,d.se,d.w0)]); r1=T[d.k,s1,d.se,w1]*np.array([W[m]["wide"] for m in d["map"]])[:,None]; r2=np.c_[np.minimum(r0[:,0],r1[:,0]),np.maximum(r0[:,1],r1[:,1])]
for t,(f,r) in dict(page=(d.f0,r0),old=(d.f1,r0),new=(d.f1,r1),both=(d.f1,r2)).items(): d["in_"+t]=((d.o>=f+r[:,0])&(d.o<=f+r[:,1]))*100.; d["w_"+t]=r[:,1]-r[:,0]
for m in ("lexington_va","jackson","central_vt"):
    print("\n"+m+"   inside: page today | old range, new news | new range | wider of the two   (high over low)")
    for t,c in (("Jul-Oct",d.mo.isin([7,8,9,10])),("all year",d.mo>0)):
        for g,k in (("gauges",d.src=="gauge"),("under 25 sq mi, with hand",d.mi<25),("limestone, with hand",d.lime),("all, with hand",d.mi>0)):
            q=d[(d["map"]==m)&c&k]; p=q.groupby("i")[[f"{a}_{b}" for a in("in","w") for b in("page","old","new","both")]].mean(); x=p.mean(); print(f"  {t:8s} {g:26s} {len(p):3d} places | "+" | ".join(f"{x['in_'+b]:.0f} (x{np.exp(x['w_'+b]):.1f})" for b in("page","old","new","both")))
