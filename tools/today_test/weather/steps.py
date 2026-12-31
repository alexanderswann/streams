"""the page's sum against "same as today" (step 1,0,0,0,0,0,0,0,0) in 2026, both through the page's own code with the present source's forecasts; high water and its red word; the false alarms by day and river"""
import json,gzip,sys,datetime as dt,numpy as np,pandas as pd
plus=lambda d,k:(dt.date.fromisoformat(d)+dt.timedelta(k)).isoformat(); pc=lambda v:100*(10**v-1); rows=[]
for m in ("central_vt","lexington_va","jackson"):
    A,B=[json.load(gzip.open(f"out{s}_{m}.json.gz")) for s in ("","S")]
    for d in A["days"]:
        for k in (1,2,3):
            t=A["truth"].get(plus(d,k))
            if not t: continue
            a,b=A["pred"][d]["now"],B["pred"][d]["now"]
            for n,c in enumerate(t[0]):
                x,y=a[k][0][n],b[k][0][n]
                if x and y and c: wd=lambda v:bool(v[4]<.92 or v[2]>.15 and v[3]>60); rows.append((m,d,A["g"][n][0],"%d-%02d"%dt.date.fromisoformat(d).isocalendar()[:2],d>="2026-08-17",k,abs(x[0]-c[0]),abs(y[0]-c[0]),wd(x),wd(y),wd(c),x[8],y[8],c[8],abs(x[6]-c[6]),abs(y[6]-c[6]),a[k][2][n]))
X=pd.DataFrame(rows,columns="m d s wk late k now same wn wo wt rn ro rt sn so rain".split()); rng=np.random.default_rng(1)
for (m,k),x in X.groupby(["m","k"]):
    for part,x in (("all",x),("first half",x[~x.late]),("second half",x[x.late])):
        if not len(x): continue
        g=x.groupby("wk")[["now","same"]].agg(["sum","count"]); S=(g["now"]["sum"]-g["same"]["sum"]).to_numpy(); C=g["now"]["count"].to_numpy(); i=rng.integers(0,len(S),(2000,len(S))); b=S[i].sum(1)/C[i].sum(1); q=lambda a,b_:int((x[a]&x[b_]).sum()); f=lambda a:int((x[a]&~x.wt).sum()); r=lambda a:(int(((x[a]==2)&(x.rt==2)).sum()),int(((x[a]==2)&(x.rt!=2)).sum()))
        print(f"{m} {k} day(s), {part} ({x.d.nunique()} days, {x.s.nunique()} gauges): miss page {pc(x.now.mean()):.1f} %, same as today {pc(x.same.mean()):.1f} % | same better by {x.now.mean()-x.same.mean():+.4f}, range {np.percentile(b,2.5):+.4f} to {np.percentile(b,97.5):+.4f} | high water said {q('wn','wt')} -> {q('wo','wt')} of {int(x.wt.sum())}, false {f('wn')} -> {f('wo')} | red word of {int((x.rt==2).sum())}: right, false {r('rn')} -> {r('ro')} | score off {x.sn.mean():.1f} -> {x.so.mean():.1f}")
if "list" in sys.argv:
    j=X[(X.m=="jackson")&(X.k==1)&~X.wt&(X.wn|X.wo)]; print("\nJackson, false alarms for tomorrow (day the forecast was made, gauge, page / same as today, its red word):"); print(j[["d","s","wn","wo","rn","ro","rain"]].to_string(index=False))
    j=X[(X.m=="jackson")&(X.k==1)&X.wt&(X.wn!=X.wo)]; print("and the high-water days only one of them said:"); print(j[["d","s","wn","wo","rt"]].to_string(index=False))
print("\nthe limit as the rule has it, one, two and three days ahead together: right of all days over the line, false, false per right one; and the red word")
for m,x in X.groupby("m"):
    for part,y in (("all",x),("first half",x[~x.late]),("second half",x[x.late])):
        n=int(y.wt.sum()); r=[(int((y[c]&y.wt).sum()),int((y[c]&~y.wt).sum())) for c in ("wn","wo")]; q=[(int(((y[c]==2)&(y.rt==2)).sum()),int(((y[c]==2)&(y.rt!=2)).sum())) for c in ("rn","ro")]
        print(f"  {m} {part}: page {r[0][0]} of {n}, false {r[0][1]} = {r[0][1]/r[0][0]:.4f}; same {r[1][0]}, false {r[1][1]} = {r[1][1]/r[1][0]:.4f}; days said by the page only {int((y.wn&~y.wo&y.wt).sum())}, by same only {int((~y.wn&y.wo&y.wt).sum())} | red: page {q[0]} same {q[1]} of {int((y.rt==2).sum())}")
