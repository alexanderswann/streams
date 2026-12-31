import sys; sys.path[:0]=["prod"]; import numpy as np,shapely,flowlearn as FL,stretches as S
P=FL.Places("prod/places.npz"); m="central_vt"
for b in ("test5-central_vt",):      # (the fourth version was deleted on Dec 31, 2026)
    s=S.table(f"/Users/mac/Fishing/local/{b}/output/{m}"); on=np.flatnonzero(P.map==m); was=P.sid[on].astype(str); now=S.standing(s,s.line.values,P.lat[on],P.lon[on],np.exp(P.size[on]),was); at={k:i for i,k in enumerate(s.sid)}; print(b); nm=s["name"].astype(str).values if "name" in s else [""]*len(s)
    for i,w,n in zip(on,was,now):
        if b[4]=="3" and w==n: continue
        p=shapely.Point(P.lon[i],P.lat[i]); a,c=at.get(w,-1),at[n]; f=lambda k:f"{k} {nm[at[k]][:22]} {s.km2[at[k]]/2.59:.2f} sq mi {shapely.distance(p,s.line[at[k]])*96000*3.28:.0f} ft" if k in at else "-"
        near=a>=0 and (s.down[a]==c or s.down[c]==a)
        print("  ",str(P.name[i])[:30],f"{np.exp(P.size[i])/2.59:.2f}","| was",f(w) if b[4]=="3" else "","| now",f(n),"| next to each other" if near else "")
