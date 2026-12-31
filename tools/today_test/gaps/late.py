"""how late the gauges report: the latest reading of each gauge in every build of the maps held here, against the newest reading of the same build (a build asks for all at one moment)"""
import json,re,pandas as pd,numpy as np
reg={}
for m in ("lexington_va","jackson","central_vt"):
    s=open(f"site/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; reg.update({g[0]:g[4] for g in T["g"]}); reg.update({g:1 for g,*_ in T["rv"]})
O={}
for p in open("out/builds.txt").read().split("\n"):
    if not p: continue
    s=open("/Users/mac/Fishing/"+p).read(); i=s.find('"gauge_list":')
    if i<0: continue
    L=json.JSONDecoder().raw_decode(s,i+13)[0]; m=p.split("/")[-2]; t={r[0]:pd.Timestamp(r[5]) for r in L if r[0].isdigit() and isinstance(r[5],str) and r[5]}
    if len(t)<5: continue
    now=max(t.values()); key=(m,str(now)); O[key]={g:(now-v).total_seconds()/3600 for g,v in t.items()}
R=[(m,n,g,h,reg.get(g,-1)) for (m,n),q in O.items() for g,h in q.items()]; d=pd.DataFrame(R,columns="map build site late reg".split()); d.to_csv("out/late.csv",index=False); print(len(O),"different builds of",d.map.nunique() if hasattr(d.map,"nunique") else "","maps,",d.site.nunique(),"gauges"); 
q=lambda x:pd.Series({"readings":len(x),"gauges":x.site.nunique(),"half within h":x.late.median(),"95 of 100":x.late.quantile(.95),**{f"over {h} h":f"{(x.late>h).sum()} ({100*(x.late>h).mean():.1f} of 100)" for h in (2,3,4,6,12,24,36)}})
k=d[d["map"].isin(["lexington_va","jackson","central_vt"])]; print(pd.DataFrame({"dammed, three maps":q(k[k.reg>0]),"natural, three maps":q(k[k.reg==0]),"all maps":q(d)}).round(2).to_string())
x=k[(k.reg>0)&(k.late>3)].sort_values("late",ascending=False); print("dammed gauges over 3 h:"); print(x.groupby("site").agg(times=("late","size"),of=("site",lambda s:(k.site==s.iloc[0]).sum()),worst=("late","max"),least=("late","min")).round(1).to_string())
