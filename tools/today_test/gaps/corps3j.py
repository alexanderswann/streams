"""T18b judged offline from the answers kept in corps/: every moment of the USGS readings held in the maps' builds."""
import json,datetime as dt
p=lambda t:dt.datetime.fromisoformat(t.replace("Z","+00:00")).timestamp(); S="01625000 03175500 02059500 02011800 02018000".split(); T={}
for f in open("out/b2.txt").read().split("\n")+["/Users/mac/Fishing/"+x for x in open("out/builds.txt").read().split("\n") if x]:
    if not f or f.endswith("/"): continue
    try: s=open(f).read()
    except Exception: continue
    i=s.find('"gauge_list":')
    if i<0: continue
    for r in json.JSONDecoder().raw_decode(s,i+13)[0]:
        if r[0] in S and r[4] is not None and r[5]: T.setdefault(r[0],{})[r[5]]=r[4]
for s in S:
    v=[(a[0]/1000,a[1]) for a in json.load(open(f"corps/{s}.json"))["values"] if a[1] is not None]; o=[]
    for k,q in sorted(T.get(s,{}).items()):
        if not "2026-12-29T03:30"<=k<="2026-12-31T09:30": continue
        z=min(v,key=lambda a:abs(a[0]-p(k)));
        if abs(z[0]-p(k))<=900: o.append(round(100*(z[1]/q-1),1))
    print(s,len(o),"moments",o,"passed" if len(o)>=4 and sum(abs(x)>5 for x in o)<=1 and max(map(abs,o))<=15 else "NOT passed")
