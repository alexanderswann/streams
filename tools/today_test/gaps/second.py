"""T11: the second gauge on a dammed river for the silent first one: marks of flow by its ratio to its usual, against the real one's, and against 'as usual'. Days 2020-2026"""
import json, numpy as np, pandas as pd
R="/Users/mac/Fishing/data/raw/%s/_shared/flow/gauges_daily.csv.gz"; F="/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/data/today/%s_flow.json"
lin=lambda c,v:np.interp(np.log(v),np.log([a for a,_ in c]),[b for _,b in c]); H=[[2,1],[3,.8],[5,.5],[8,.25],[15,.1]]; L=[[.1,.15],[.25,.25],[.5,.5],[.7,.72],[1,.9],[1.3,1]]; mark=lambda r:100*lin(H,r)*lin(L,r)
O=[]
for m,ex in (("lexington_va",[["02011800","02013100","Jackson River"],["02013100","02016500","Jackson/James"],["02071000","02072000","Smith?"]]),("jackson",[["13011000","13013650","Snake"],["13013650","13018750","Snake"],["13018750","13022500","Snake"],["13011000","13018750","Snake"]]),("central_vt",[["04289000","04290500","Winooski"],["04286000","04290500","Winooski"]])):
    g=pd.read_csv(R%m,dtype={"site_no":str}); g["date"]=pd.to_datetime(g.date); W=g.pivot_table(index="date",columns="site_no",values="cfs"); W=W[W.index>="1995"].clip(lower=.01); reg={x[0]:x for x in []}
    P=[p[:3] for p in ((json.load(open(F%m)).get("river") or {}).get("pairs") or [])]+ex
    def ratio(k):
        s=np.log10(W[k]); u=s.groupby(s.index.dayofyear).median().rolling(31,center=True,min_periods=1).median(); return 10**(s-u.reindex(s.index.dayofyear).values)
    for a,b,n in P:
        if a not in W or b not in W: print(m,a,b,n,"no record"); continue
        d=pd.concat([ratio(a),ratio(b)],axis=1).dropna(); d=d[d.index>="2020"]; d.columns=["a","b"]
        for x,y,s,t in (("a","b",a,b),("b","a",b,a)):
            if len(d)<300: continue
            e=np.abs(mark(d[x])-mark(d[y])).mean(); u=np.abs(mark(d[x])-90).mean(); hi=d[d[x]>=2.5]; O.append([m[:7],n,s,t,len(d),round(e,1),round(u,1),round(100*(hi[y]>=2).mean()) if len(hi) else None,len(hi),"yes" if e<=u/2 and (len(hi)<10 or (hi[y]>=2).mean()>=.9) else "NO"])
print(pd.DataFrame(O,columns="map river silent by days off as_usual high_called n_high passes".split()).to_string(index=False))
