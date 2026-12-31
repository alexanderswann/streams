"""THE LAST BLIND TEST, written Dec 30, 2026, 8 pm PT, before any closed river was looked at; run once, with argv "open", when the model is frozen.
Who: every natural gauge on a closed river of each map's region (closed_rivers.csv) with a year or more of days since October 2010; those in the map's box told apart from those around it.
How: the shipped path trained without any closed river: a gauge in the box is read off the map's own file (out/today, train.py --hide closed) at the stretch it stands on, and checked against scripts/flowest.py's answer on 40 days; one around the map by prod/flowlearn.py from its own basin's descriptions; the news from live gauges on open rivers alone (closed ones don't help each other: harder than on the page).
What: days within 25 and 50 % (or both under 0.1 cfs), a gauge's share first, then the mean of the gauges; by season and by size; the share of days inside the range; the same for the usual flow the page had before where RESULTS-11's model could be regrown; redraws of the rivers.
The bar: 60 of 100 July-October days within 50 % at 8 gauges or more (cfs_ok). It is not moved, whatever comes out."""
import sys,os; 
mode=(sys.argv+[""])[1]; VAULT,FILES,OUT=("rehearsal.csv","out/reh","out/reh.npz") if mode=="rehearse" else ("closed_rivers_2.csv","out/today","out/blind.npz")      # rehearse: open rivers drawn by lot play the closed ones (m13_rehearse.py)
if mode not in("open","rehearse"): sys.exit("closed: run with 'open' once, when the model is frozen")
if mode=="open" and os.path.exists(OUT): sys.exit("opened already: out/blind.npz")
sys.path[:0]=["prod","code"]; import json,csv,datetime as dt,numpy as np,flowlearn as FL,flowest
P=FL.Places("prod/places.npz"); vault=set(q["site"] for q in csv.DictReader(open(VAULT))); P.closed=P.closed|np.isin(P.river,np.unique(P.river[np.isin(P.site,list(vault))])); R=json.load(open("prod/range.json")); MAPS=["central_vt","lexington_va","jackson"]; BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}
D=dict(np.load("out/days.npz" if os.path.exists("out/days.npz") else "/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz")); si={s:i for i,s in enumerate(D["site"])}; Q=D["q"]; d0=dt.date(2010,10,1); ND=len(Q); days=[d0+dt.timedelta(i) for i in range(ND)]; mo=np.array([d.month for d in days]); hx=np.array([(d.month-1)*2+(d.day-8)/15 for d in days]); hi=np.floor(hx).astype(int); hf=hx-hi; onday=lambda U:U[...,hi%24]*(1-hf)+U[...,(hi+1)%24]*hf
nm=list(P.names); warm,rain=P.x[:,nm.index("tmean9120")].astype(float),P.x[:,nm.index("precip9120")].astype(float); day=np.array([si.get(s,-1) for s in P.site]); LK=dict(miles=60.,size=6*np.log(10),warmth=3.1,rain=.36)
def news(lat,lon,size,w,r_,box):
    edge=FL.plane(np.clip(P.lat,box[1],box[3]),np.clip(P.lon,box[0],box[2])); k=np.flatnonzero(P.full&P.live&~P.closed&(day>=0)&np.isfinite(warm)&np.isfinite(rain)&(np.hypot(*(P.xy-edge).T)<=150)); f=lambda a,b:np.exp(-FL.far(a[0],b[0])/LK["miles"]-abs(a[1][:,None]-b[1][None])/LK["size"]-abs(a[2][:,None]-b[2][None])/LK["warmth"]-abs(a[3][:,None]-b[3][None])/LK["rain"]); G=(P.xy[k],P.size[k],warm[k],rain[k]); me=(FL.plane(lat,lon),size,w,r_); C,c=f(G,G)+4+.08*np.eye(len(k))+.25*(P.river[k][:,None]==P.river[k][None])*np.exp(-abs(P.size[k][:,None]-P.size[k][None])/3),f(me,G)+4; Z=Q[:,day[k]].T-(onday(P.t24[k].astype(float))+P.size[k][:,None]); out=np.full((len(size),ND),np.nan); key=np.isfinite(Z).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(u)):
        j=np.flatnonzero(u[q]); t=np.flatnonzero(inv==q)
        if len(j)>=3: out[:,t]=c[:,j]@np.linalg.solve(C[np.ix_(j,j)],Z[np.ix_(j,t)])
    return out
SEA={"Jan-Mar":[1,2,3],"Apr-Jun":[4,5,6],"Jul-Oct":[7,8,9,10],"Nov-Dec":[11,12]}; save={}
for m in MAPS:
    edge=FL.plane(np.clip(P.lat,BX[m][1],BX[m][3]),np.clip(P.lon,BX[m][0],BX[m][2])); dist=np.hypot(*(P.xy-edge).T); own=set(csv_["site"] for csv_ in csv.DictReader(open(VAULT)) if csv_["map"]==m); i=np.flatnonzero(P.closed&P.gauge&(dist<=150)&(day>=0)&np.isin(P.site,list(own))&P.full); i=i[np.isfinite(Q[:,day[i]]).sum(0)>=365]
    F=flowest.Flow(FILES,m); assert not set(F.site)&set(P.site[P.closed]),"a closed gauge is in the map's file"; X,four,lat,lon,km=P.x[i].copy(),P.four[i].copy(),P.lat[i].astype(float),P.lon[i].astype(float),P.km2[i].astype(float); inbox=np.array([P.map[a]==m and P.sid[a] in F.t.index for a in i]); warm_,rain_=X[:,nm.index("tmean9120")].astype(float),X[:,nm.index("precip9120")].astype(float)
    y,sh=FL.usual(P,X,four,lat,lon,km,BX[m],P.closed); la=np.log(km)
    for q in np.flatnonzero(inbox): t=F.t.loc[P.sid[i[q]]]; lat[q],lon[q],la[q],warm_[q],rain_[q]=t.y,t.o,t.a/100,t.t/10,t.p/100; y[q]=t.l/100+np.array(F.j["shapes"][int(t.s)])/100-la[q]; w_=F.j["spread"]; sh[q]=0,[0,*w_][int(t.k)]+1e-6
    N=news(lat,lon,la,warm_,rain_,BX[m]); E=onday(y.astype(float))+la[:,None]+N; real=Q[:,day[i]].T; mi=km/2.59
    ok=lambda by,v,c:np.nanmean(np.nanmean(np.where(np.isfinite(E[v])&np.isfinite(real[v]),(abs(np.exp(E[v]-real[v])-1)<=by)|((E[v]<np.log(.1))&(real[v]<np.log(.1))),np.nan)[:,np.isin(mo,c)],1))*100 if v.any() else np.nan
    worst=[]
    for q in np.flatnonzero(inbox):      # the shipped function gives the same number
        for d in np.random.default_rng(q).choice(np.flatnonzero(np.isfinite(E[q])),40,replace=False):
            live={s_:float(np.exp(Q[d,si[s_]])) for s_ in F.site if s_ in si and np.isfinite(Q[d,si[s_]])}; a=F.at(P.sid[i[q]],days[d],live)["cfs"]
            if a is not None: worst.append((abs(np.log(a)-E[q,d]),P.site[i[q]],str(days[d]),round(a,2),round(float(np.exp(E[q,d])),2),len(live)))
    worst.sort(reverse=True); print("  the shipped function against the wide sum:",len(worst),"days, middle difference",round(float(np.median([w[0] for w in worst])),4),"largest",worst[:3])
    k=np.searchsorted(R["spread"],sh[:,1]-sh[:,0],"right"); z=np.searchsorted(R["sq_mi"],mi,"right"); T=np.array(R["range"]); s2=np.isin(mo,[7,8,9,10]).astype(int); wt=np.where(N<R["water"][0],0,np.where(N>R["water"][1],2,1)); rg=T[k[:,None],z[:,None],s2[None],wt]; ins=np.where(np.isfinite(E)&np.isfinite(real),(real>=E+np.log(rg[...,0]))&(real<=E+np.log(rg[...,1]))|((real<np.log(.1))&(E<np.log(.1))),np.nan)
    print(f"\n{m}: {len(i)} closed gauges on {len(set(P.river[i]))} rivers, {inbox.sum()} in the box")
    for t,v in (("all",np.ones(len(i),bool)),("in the box",inbox),("around",~inbox),*((f"{a}-{b:.0f} sq mi",(mi>=a)&(mi<b)) for a,b in ((0,5),(5,15),(15,100),(100,1e9)))):
        if v.any(): print(f"  {t:16s} {v.sum():3d} | "+" ".join(f"{c} {ok(.25,v,SEA[c]):.0f}/{ok(.5,v,SEA[c]):.0f}" for c in SEA)+" | inside the range "+" ".join(f"{100*np.nanmean(np.nanmean(ins[v][:,np.isin(mo,SEA[c])],1)):.0f}" for c in SEA))
    a=np.array([ok(.5,np.arange(len(i))==q,SEA["Jul-Oct"]) for q in range(len(i))]); rv=P.river[i]; u=np.unique(rv); rn=np.random.default_rng(0); print("  July-October within 50 %, rivers drawn again:",np.nanpercentile([np.nanmean(np.concatenate([a[rv==x] for x in rn.choice(u,len(u))])) for _ in range(1000)],[10,90]).round(0)); save.update({m+"_w50":a/100,m+"_i":i,m+"_E":E.astype("f4"),m+"_y":y,m+"_ins":ins.astype("f4")})
np.savez_compressed(OUT,**save)
