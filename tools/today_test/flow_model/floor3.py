"""the springs' floor through the year. At gauges: the usual flow of each half-month against the springs' late-summer low (l3) and their middle flow (q3); on the days of USGS's visits: the page's figure with each floor, the place's river hidden"""
import pandas as pd,numpy as np; C=pd.read_csv("g2.csv",dtype={"site":str},low_memory=False); F=pd.concat([pd.read_csv(f"../sm10/fl_{m}.csv").drop_duplicates("sid").rename(columns=dict(mi="smi")).assign(map=m) for m in ("lexington_va","central_pa","smokies","s_sierra")]); D=C.merge(F,on=["map","sid"]); D["page_low"]=.5*(D.card+D.m_t_cv); D=D.drop_duplicates(["map","site"]).set_index(["map","site"]); K=np.load("cvk.npz"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); U=np.load("usual.npy")
R=[]
for i,(m,s) in enumerate(zip(G["map"],G.site_no)):
    if (m,s) in D.index and D.loc[(m,s)].q3>=.5 and np.isfinite(U[i]).all(): d=D.loc[(m,s)]; R.append((m,G.station_nm[i],G.km2[i],d.q3,d.l3,d.f3,*np.exp(U[i])/d.q3))
R=pd.DataFrame(R,columns=["map","n","km2","q3","l3","f3"]+[f"h{h}" for h in range(24)]); H=R[[f"h{h}" for h in range(24)]].values; print("gauges with measured springs above",len(R),"| usual under the springs' middle flow, by half-month:",(H<1).sum(0).tolist(),"| under their late-summer low:",(H*(R.q3/R.l3).values[:,None]<1).sum(0).tolist()); print(R[(H<1).any(1)].round(2).iloc[:,:6].assign(least=H.min(1)[(H<1).any(1)]).to_string())
def curve(m,s):       # the page's usual, river hidden: the learned year, its low half the card's, the same cfs added all year
    a=np.flatnonzero((G["map"]==m)&(G.site_no==s)); 
    if len(a): k=K["K"][a[0]]+np.log(G.km2[a[0]])
    else:
        a=np.flatnonzero((S["map"]==m)&(S.site==s)); 
        if not len(a): return None
        k=K["Kh"][a[0]]+np.log(S.ka[a[0]] if S.ka[a[0]]>0 else S.area[a[0]])
    lo=k[12:20].min(); t=D.loc[(m,s)].page_low; return np.log(np.maximum(np.exp(k)+np.exp(t)-np.exp(lo),.9*np.exp(t)))
V=pd.read_csv("visits.csv",dtype={"site_no":str}); O=[]
for (m,s),v in V[V.est.notna()].groupby(["map","site_no"]):
    if (m,s) not in D.index: continue
    d=D.loc[(m,s)]
    if d.q3<.5: continue
    c=curve(m,s)
    if c is None: continue
    dt=pd.to_datetime(v.date.astype(str).str[:10]); x=((dt.dt.month-1)*2+(dt.dt.day-8)/15).values; a=np.floor(x).astype(int); fr=x-a; at=lambda q:q[a%24]*(1-fr)+q[(a+1)%24]*fr; news=(v.est-v.usual).values; su=np.array([h in range(12,20) for h in range(24)])
    fl={"none":np.zeros(24),"springs' least":np.full(24,d.f3),"late-summer low":np.full(24,d.l3),"low in Jul-Oct, middle else":np.where(su,d.l3,d.q3),"middle all year":np.full(24,d.q3)}
    for n,f in fl.items():
        u=np.maximum(c,np.log(np.maximum(f,1e-3))); e=at(u)+news; [O.append((m,s,d.g,n,mo,o,ei,bool((u>c+.05).any()),ob<np.log(max(z,1e-3)))) for mo,o,ei,ob,z in zip(v.mo,v.obs,e,v.obs,at(f))]
O=pd.DataFrame(O,columns="map site g floor mo obs est lifted under".split()); O["e"]=(O.est-O.obs).abs(); O["w"]=((np.exp(O.est-O.obs)-1).abs()<=.5)
for nm,q in (("all visits",O),("July-October",O[O.mo.isin([7,8,9,10])]),("November-June",O[~O.mo.isin([7,8,9,10])])):
    print(nm); print(q.groupby("floor",sort=False).apply(lambda t:pd.Series(dict(places=t.site.nunique(),visits=len(t),off=np.exp(t.groupby("site").e.median().median()),within50=100*t.groupby("site").w.mean().mean(),visits_under_floor=t.under.sum(),lifted_places=t[t.lifted].site.nunique(),off_lifted=np.exp(t[t.lifted].groupby("site").e.median().median()) if t.lifted.any() else np.nan))).round(2).to_string())
k=O[(O.floor=="middle all year")&O.lifted].site.unique(); q=O[O.site.isin(k)]; print("places lifted by the middle flow",len(k)); print(np.exp(q.groupby(["site","floor"]).e.median().unstack()).round(2).to_string())
