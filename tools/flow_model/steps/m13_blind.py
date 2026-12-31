"""THE LAST BLIND TEST, written Dec 30, 2026, 8 pm PT, before any closed river was looked at; run once, with argv "open", when the model is frozen.
Who: every natural gauge on a closed river of each map's region (closed_rivers.csv) with a year or more of days since October 2010; those in the map's box told apart from those around it.
How: the shipped path trained without any closed river: a gauge in the box is read off the map's own file (out/today, train.py --hide closed) at the stretch it stands on, and checked against scripts/flowest.py's answer on 40 days; one around the map by prod/flowlearn.py from its own basin's descriptions; the news from live gauges on open rivers alone (closed ones don't help each other: harder than on the page).
What: days within 25 and 50 % (or both under 0.1 cfs), a gauge's share first, then the mean of the gauges; by season and by size; the share of days inside the range; the same for the usual flow the page had before where RESULTS-11's model could be regrown; redraws of the rivers.
The bar: 60 of 100 July-October days within 50 % at 8 gauges or more (cfs_ok). It is not moved, whatever comes out.
THE SECOND ONE (argv "second", Dec 31, 2026 on): the rivers of which nobody ever saw a number (out/second.csv, m60_second.py), their days fetched from USGS that morning; the model of FROZEN2.json, the maps' files filled without them (out/today2). The old model is asked through the pages' tables of before (raw/old_tables): it never had these gauges, so it can only be asked inside the map's box. "rehearse2": the same way, with the rehearsal's open rivers."""
import sys,os; 
mode=(sys.argv+[""])[1]; ONLY=sys.argv[2:]; VAULT,FILES,OUT={"rehearse":("rehearsal.csv","out/reh","out/reh.npz"),"rehearse2":("rehearsal.csv","out/reh","out/reh2.npz"),"second":("out/second.csv","out/today2","")}.get(mode,("closed_rivers_2.csv","out/today","out/blind.npz")); TWO=mode in("second","rehearse2"); SHUT="blind2" if mode=="second" else "blind"      # rehearse: open rivers drawn by lot play the closed ones (m13_rehearse.py)
if mode not in("open","rehearse","second","rehearse2"): sys.exit("closed: run with 'open' once, when the model is frozen")
if mode in("open","second") and not ONLY: sys.exit("name the maps to open")
if mode in("open","second") and any(os.path.exists(f"out/{SHUT}_{m}.npz") for m in ONLY): sys.exit("opened already")      # each map's closed rivers once
if mode in("open","second"):      # only what was frozen is tested
    sys.path[:0]=["code"]; import json,freeze; J_=json.load(open("out/FROZEN2.json" if TWO else "out/FROZEN.json")); bad=[f for f,h in J_["sha256"].items() if freeze.sha(f)!=h]+(["the pass line"] if freeze.sha(freeze.NOTES+"/"+J_["pass_line"]["file"])!=J_["pass_line"]["sha256"] else [])
    if bad: sys.exit(f"changed since it was frozen: {bad}")
    print("frozen",J_["frozen"],"| opened",freeze.now())
sys.path[:0]=["prod","code"]; import json,csv,datetime as dt,numpy as np,flowlearn as FL,flowest
P=FL.Places("prod/places.npz"); vault=set(q["site"] for q in csv.DictReader(open(VAULT))); P.closed=P.closed|np.isin(P.river,np.unique(P.river[np.isin(P.site,list(vault))])); R=json.load(open("prod/range.json")); MAPS=["central_vt","lexington_va","jackson"]; BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}
D=dict(np.load("out/days.npz" if os.path.exists("out/days.npz") else "/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz")); si={s:i for i,s in enumerate(D["site"])}; Q=D["q"]; d0=dt.date(2010,10,1); ND=len(Q); days=[d0+dt.timedelta(i) for i in range(ND)]; mo=np.array([d.month for d in days]); hx=np.array([(d.month-1)*2+(d.day-8)/15 for d in days]); hi=np.floor(hx).astype(int); hf=hx-hi; onday=lambda U:U[...,hi%24]*(1-hf)+U[...,(hi+1)%24]*hf
nm=list(P.names); warm,rain=P.x[:,nm.index("tmean9120")].astype(float),P.x[:,nm.index("precip9120")].astype(float); day=np.array([si.get(s,-1) for s in P.site]); LK=dict(miles=60.,size=6*np.log(10),warmth=3.1,rain=.36)
def news(lat,lon,size,w,r_,box,page=False):      # page: weighed as the page does today (miles and size alone, 100 miles), for the old model
    edge=FL.plane(np.clip(P.lat,box[1],box[3]),np.clip(P.lon,box[0],box[2])); k=np.flatnonzero(P.full&P.live&~P.closed&(day>=0)&np.isfinite(warm)&np.isfinite(rain)&(np.hypot(*(P.xy-edge).T)<=(100 if page else 150))); f=lambda a,b:np.exp(-FL.far(a[0],b[0])/LK["miles"]-abs(a[1][:,None]-b[1][None])/LK["size"]-(0 if page else 1)*(abs(a[2][:,None]-b[2][None])/LK["warmth"]+abs(a[3][:,None]-b[3][None])/LK["rain"])); G=(P.xy[k],P.size[k],warm[k],rain[k]); me=(FL.plane(lat,lon),size,w,r_); C,c=f(G,G)+4+.08*np.eye(len(k))+(0 if page else .25)*(P.river[k][:,None]==P.river[k][None])*np.exp(-abs(P.size[k][:,None]-P.size[k][None])/3),f(me,G)+4; Z=Q[:,day[k]].T-(onday(P.t24[k].astype(float))+P.size[k][:,None]); out=np.full((len(size),ND),np.nan); key=np.isfinite(Z).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(u)):
        j=np.flatnonzero(u[q]); t=np.flatnonzero(inv==q)
        if len(j)>=3: out[:,t]=c[:,j]@np.linalg.solve(C[np.ix_(j,j)],Z[np.ix_(j,t)])
    return out
z_=np.load("out/p.npz"); assert (z_["site"].astype("U15")==P.site.astype("U15")).all(); CARB=np.fmax(np.nan_to_num(P.x[:,nm.index("carbresid")]),100*np.nan_to_num(z_["L"][:,list(z_["lnames"]).index("carb_ws")]))      # limestone: StreamCat's or the map's own bedrock, whichever sees more
CHOICE=json.load(open("out/choice.json"))
OLD=None if TWO else dict(np.load("out/old_reh.npz" if mode=="rehearse" else "out/old_closed.npz")); wm={m:(json.load(open("prod/tests.json")).get(m) or {}).get("wide",1.) for m in MAPS}
if ONLY: MAPS=[m for m in MAPS if m in ONLY]
SEA={"Jan-Mar":[1,2,3],"Apr-Jun":[4,5,6],"Jul-Oct":[7,8,9,10],"Nov-Dec":[11,12]}; save={}
def stand(m,F):
    """the stretch each closed place in the box stands on: by place and drainage on the build the file was made for"""
    import stretches as S,pandas as pd; s=S.table(f"/Users/mac/Fishing/local/{'test4' if m=='lexington_va' else 'test3'}-{m}/output/{m}"); assert set(s.sid)==set(F.t.index),"file and build differ"; b=BX[m]; k=np.flatnonzero(P.closed&(P.lon>=b[0])&(P.lon<=b[2])&(P.lat>=b[1])&(P.lat<=b[3])&np.where(P.gauge,True,P.map==m)); P.sid=P.sid.astype(object); P.map=P.map.astype(object); P.sid[k]=S.standing(s,s.line.values,P.lat[k],P.lon[k],P.km2[k],P.sid[k].astype(str)); on=k[P.sid[k]!=""]; P.map[on]=m
    import gzip,base64,io; t=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"raw/old_tables/{m}_flow.csv.gz.b64").read())))).drop_duplicates("sid").set_index("sid").reindex(list(P.sid[on])); c=np.array(json.load(open(f"raw/old_tables/{m}_flow.json"))["shapes"],float)/100; K=t.l.values[:,None]/100+c[t.s.fillna(0).astype(int)]-np.log(s.set_index("sid").km2.reindex(list(P.sid[on])).values)[:,None];
    O=dict(np.load("out/old_reh.npz" if mode=="rehearse2" else "out/old_closed.npz")); at={(str(a),bool(g_)):q for a,g_,q in zip(O["site"],O["gauge"],O["K"])}; FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"; had=set(pd.read_csv(FM+"F.csv",dtype={"site_no":str},usecols=["site_no"]).site_no)|set(pd.read_csv(FM+"hand.csv",dtype={"site":str},usecols=["site"],low_memory=False).site)      # those the old model had learned from: its answer grown without them, or none
    for a in range(len(on)):
        k_=str(P.site[on[a]]),bool(P.gauge[on[a]])
        if k_ in at: K[a]=at[k_]
        elif k_[0] in had: K[a]=np.nan
    print(m,"of them the old model had:",sum(str(x) in had for x in P.site[on]),"| asked anew without them",sum((str(P.site[a]),bool(P.gauge[a])) in at for a in on)); print(m,"closed places in the box",len(k),"stand on a stretch",len(on),"| the old table knows",int(np.isfinite(K).all(1).sum())); return dict(site=P.site[on],map=np.full(len(on),m),gauge=P.gauge[on],K=K)
for m in MAPS:
    edge=FL.plane(np.clip(P.lat,BX[m][1],BX[m][3]),np.clip(P.lon,BX[m][0],BX[m][2])); dist=np.hypot(*(P.xy-edge).T); own=set(csv_["site"] for csv_ in csv.DictReader(open(VAULT)) if csv_["map"]==m); i=np.flatnonzero(P.closed&P.gauge&(dist<=150)&(day>=0)&np.isin(P.site,list(own))&P.full); i=i[np.isfinite(Q[:,day[i]]).sum(0)>=365]
    F=flowest.Flow(FILES,m); OLD=stand(m,F) if TWO else OLD; assert not set(F.site)&set(P.site[P.closed]),"a closed gauge is in the map's file"; X,four,lat,lon,km=P.x[i].copy(),P.four[i].copy(),P.lat[i].astype(float),P.lon[i].astype(float),P.km2[i].astype(float); inbox=np.array([P.map[a]==m and P.sid[a] in F.t.index for a in i]); warm_,rain_=X[:,nm.index("tmean9120")].astype(float),X[:,nm.index("precip9120")].astype(float)
    y,sh=FL.usual(P,X,four,lat,lon,km,BX[m],P.closed,P.rock[i],P.cold[i]); la=np.log(km)
    for q in np.flatnonzero(inbox): t=F.t.loc[P.sid[i[q]]]; lat[q],lon[q],la[q],warm_[q],rain_[q]=t.y,t.o,t.a/100,t.t/10,t.p/100; y[q]=t.l/100+np.array(F.j["shapes"][int(t.s)])/100-la[q]; w_=F.j["spread"]; sh[q]=0,[0,*w_][int(t.k)]+1e-6
    ot=OLD["map"]==m; at={(s_,bool(g_)):a for s_,g_,a in zip(OLD["site"][ot],OLD["gauge"][ot],OLD["K"][ot])}; yo=np.array([at.get((P.site[a],True),np.full(24,np.nan)) for a in i]); sh_o={"before":1.,"half":.5,"third":1/3}.get(CHOICE[m]["usual"],0.); keeps=sh_o>0      # a map that keeps the usual flow it had: that one, grown without the closed rivers, x the new news
    if keeps: v_=np.isfinite(yo).all(1); y[v_]+=sh_o*(yo[v_]-y[v_]); print(m,f"the usual flow it had before counts {sh_o:.0%}:",v_.sum(),"of",len(i),"gauges read by it")
    N=news(lat,lon,la,warm_,rain_,BX[m]); E=onday(y.astype(float))+la[:,None]+N; real=Q[:,day[i]].T; mi=km/2.59
    ok=lambda by,v,c:np.nanmean(np.nanmean(np.where(np.isfinite(E[v])&np.isfinite(real[v]),(abs(np.exp(E[v]-real[v])-1)<=by)|((E[v]<np.log(.1))&(real[v]<np.log(.1))),np.nan)[:,np.isin(mo,c)],1))*100 if v.any() else np.nan
    worst=[]
    for q in np.flatnonzero(inbox&~keeps):      # the shipped function gives the same number
        for d in np.random.default_rng(q).choice(np.flatnonzero(np.isfinite(E[q])),40,replace=False):
            live={s_:float(np.exp(Q[d,si[s_]])) for s_ in F.site if s_ in si and np.isfinite(Q[d,si[s_]])}; a=F.at(P.sid[i[q]],days[d],live)["cfs"]
            if a is not None: worst.append((abs(np.log(a)-E[q,d]),P.site[i[q]],str(days[d]),round(a,2),round(float(np.exp(E[q,d])),2),len(live)))
    worst.sort(reverse=True)
    if worst: print("  the shipped function against the wide sum:",len(worst),"days, middle difference",round(float(np.median([w[0] for w in worst])),4),"largest",worst[:3])
    k=np.searchsorted(R["spread"],sh[:,1]-sh[:,0],"right"); z=np.searchsorted(R["sq_mi"],mi,"right"); T=np.array(R["range"])**wm[m]; s2=np.isin(mo,[7,8,9,10]).astype(int); wt=np.where(N<R["water"][0],0,np.where(N>R["water"][1],2,1)); rg=T[k[:,None],z[:,None],s2[None],wt]; ins=np.where(np.isfinite(E)&np.isfinite(real),(real>=E+np.log(rg[...,0]))&(real<=E+np.log(rg[...,1]))|((real<np.log(.1))&(E<np.log(.1))),np.nan)
    print(f"\n{m}: {len(i)} closed gauges on {len(set(P.river[i]))} rivers, {inbox.sum()} in the box")
    for t,v in (("all",np.ones(len(i),bool)),("in the box",inbox),("around",~inbox),*((f"{a}-{b:.0f} sq mi",(mi>=a)&(mi<b)) for a,b in ((0,5),(5,15),(15,100),(100,1e9)))):
        if v.any(): print(f"  {t:16s} {v.sum():3d} | "+" ".join(f"{c} {ok(.25,v,SEA[c]):.0f}/{ok(.5,v,SEA[c]):.0f}" for c in SEA)+" | inside the range "+" ".join(f"{100*np.nanmean(np.nanmean(ins[v][:,np.isin(mo,SEA[c])],1)):.0f}" for c in SEA))
    a=np.array([ok(.5,np.arange(len(i))==q,SEA["Jul-Oct"]) for q in range(len(i))]); rv=P.river[i]; u=np.unique(rv); rn=np.random.default_rng(0); print("  July-October within 50 %, rivers drawn again:",np.nanpercentile([np.nanmean(np.concatenate([a[rv==x] for x in rn.choice(u,len(u))])) for _ in range(1000)],[10,90]).round(0)); save.update({m+"_w50":a/100,m+"_i":i,m+"_E":E.astype("f4"),m+"_y":y,m+"_ins":ins.astype("f4")})
    # THE PASS LINE (PASS-LINE.md, written before the opening): against the old model grown without the closed rivers, on the same places
    Eo=onday(yo.astype(float))+la[:,None]+news(lat,lon,la,warm_,rain_,BX[m],page=True); c4=np.isin(mo,SEA["Jul-Oct"])
    both=np.isfinite(yo).all(1); day_=lambda e,v:np.nanmean(np.nanmean(np.minimum(abs(e-real),1.5)[v][:,c4],1)); w50=lambda e,v:100*np.nanmean(np.nanmean(np.where(np.isfinite(e)&np.isfinite(real)&np.isfinite(Eo),(abs(np.exp(np.minimum(e-real,9))-1)<=.5)|((e<np.log(.1))&(real<np.log(.1))),np.nan)[v][:,c4],1))
    print(f"  PASS 1: same {both.sum()} gauges, July-October within 50 %: old {w50(Eo,both):.1f}, new {w50(E,both):.1f} ->",w50(E,both)>w50(Eo,both))
    h=np.flatnonzero(P.closed&~P.gauge&(P.map==m)&P.known); h=np.array([a for a in h if P.sid[a] in F.t.index and (P.site[a],False) in at],int); t=F.t.loc[list(P.sid[h])] if len(h) else None; newh=np.array([l/100+(np.array(F.j["shapes"][int(sh_)])/100)[12:20].min() for l,sh_ in zip(t.l,t.s)]) if len(h) else np.zeros(0); oldh=np.array([at[P.site[a],False][12:20].min()+P.size[a] for a in h]); realh=P.low[h]+P.size[h]; newh=newh+sh_o*(oldh-newh)
    kg=both&np.isfinite(P.low[i]); al=lambda a,b:np.concatenate([a,b]); en,eo=al((y[kg][:,12:20].min(1)-P.low[i[kg]]),newh-realh),al((yo[kg][:,12:20].min(1)-P.low[i[kg]]),oldh-realh); who=al(i[kg],h).astype(int); rn_,c_=np.unique(P.river[who],return_inverse=True); wr=1/np.bincount(c_)[c_] if len(who) else np.zeros(0); mm=lambda e,v:np.average(np.minimum(abs(e[v]),1.5),weights=wr[v]); carb=CARB[who]; 
    for t_,v,vg in (("under 25 sq mi",P.km2[who]/2.59<25,both&(mi<25)),("limestone, a fifth of the basin or more",carb>=20,both&(CARB[i]>=20)),("all",np.ones(len(who),bool),both)):
        print(f"  PASS 2 {t_}: {v.sum()} places, mean miss of the late-summer low old {mm(eo,v):.3f} new {mm(en,v):.3f} -> {mm(en,v)<=mm(eo,v)+.03 if v.sum()>=5 else 'under 5 places: the open rivers decide'}" if v.any() else f"  PASS 2 {t_}: none",(f"| July-October days, {vg.sum()} gauges, old {day_(Eo,vg):.3f} new {day_(E,vg):.3f} -> {day_(E,vg)<=day_(Eo,vg)+.03}") if vg.any() else "")
    inr=[100*np.nanmean(np.nanmean(ins[:,np.isin(mo,c)],1)) for c in (range(1,13),SEA["Jul-Oct"])]; print(f"  PASS 3: inside the range all year {inr[0]:.0f}, July-October {inr[1]:.0f} ->",min(inr)>=75); fin=np.isfinite(a); print(f"  PASS 4 (cfs on a card): {fin.sum()} gauges, {np.nanmean(a):.0f} of 100 ->",bool(fin.sum()>=8 and np.nanmean(a)>=60))
    save.update({m+"_Eo":Eo.astype("f4"),m+"_h":h,m+"_newh":newh,m+"_oldh":oldh})
if OUT and mode!="open": np.savez_compressed(OUT,**save)
else:
    for m in MAPS: np.savez_compressed(f"out/{SHUT}_{m}.npz",**{k_:v_ for k_,v_ in save.items() if k_.startswith(m+"_")})
