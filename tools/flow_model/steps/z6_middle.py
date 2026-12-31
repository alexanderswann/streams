"""Virginia: July-October days within 50 % counting ONLY the days on which a card would print a middle number (map_today.js wideR: the range's top at most 4 times its bottom; an estimate of 0.1 cfs or more; and 15 sq mi or more where the table says "alone": 15), and how many days that is. A gauge's share first, then the mean over the gauges; beside it all days in one pool. Each version with its own usual flow, news and range:
 fifth: what the pages show (the flow they had, news by miles and size within 100 miles, its range by limestone and size, set on the card's low of its day (w33, before the gauges were repaired), high or low water by quarters of the season as the page's score of the gauges);
 sixth: what is due to ship in Virginia (the same usual flow, set on the card's low, the new news, the same range, none under 15 sq mi);
 dec30: the Dec 30 model's own usual flow with its own range (it failed Virginia's pass line on Dec 30, so it does NOT ship there);
 improved: the model of FROZEN2.
Gauges: u31 the 22 of the second blind test, u30 the 35 of the first (closed until Dec 30; on the map, or around it), open: hidden with their river. Definitions were fixed before the first run"""
import sys,json,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import e1_daily as E
use=live&opn; L0=list(E.LIKE); m="lexington_va"; J=SEA["Jul-Oct"]; se=np.isin(np.round(hx).astype(int)%24,range(12,20)).astype(int); s_=z["site"].astype(str); at={s:i for i,s in enumerate(s_[rows])}; mp=z["map"].astype(str); old=load(["old"])["old"]; ln=list(z["lnames"]); limy=np.nan_to_num(L[:,ln.index("carb_ws")])>=.3
card=np.full(n,np.nan); q=np.load("out/w33g_lexington_va.npz"); card[q["i"]]=q["card"]; card=card+la; card5=np.full(n,np.nan); q=np.load("out/w33_lexington_va.npz"); card5[q["i"]]=q["card"]; card5=card5+la; R6,RN=(json.load(open(f"{d}/range.json")) for d in ("prod6","prod")); R5=np.array(json.load(open("raw/before6/lexington_va/table/lexington_va_flow.json"))["range"]); j6=json.load(open("out/six/rehearsal-noon/lexington_va/table/lexington_va_flow.json")); RS=np.array(j6["range"]); assert j6["alone"]==15 and (RS==R5).all()
Z5=[np.load(f"out/z5_{a}.npz") for a in range(4)]; six={(s,t):(y,k) for q in Z5 for s,t,y,k in zip(q["site"],q["split"],q["y"],q["spread"])}
b2=np.load("out/blind2_lexington_va.npz"); P1=np.load("prod/places.npz"); u31=P1["site"].astype(str)[b2[m+"_i"]]; E2=dict(zip(u31,b2[m+"_E"].astype(float))); y2=dict(zip(u31,b2[m+"_y"].astype(float))); b1=np.load("out/blind_lexington_va.npz"); u30=np.load("out/v6/places.npz")["site"].astype(str)[b1[m+"_i"]]
gi=lambda s:np.flatnonzero((s_==s)&g)[0]
def quart(N_):
    o=np.full(ND,1)
    for c in ([12,1,2],[3,4,5],[6,7,8],[9,10,11]): t=np.isin(mo,c); a,b=np.nanpercentile(N_[t],[25,75]); o[t]=np.where(N_[t]<=a,0,np.where(N_[t]>=b,2,1))
    return o
wat=lambda N_:np.where(N_<-.25,0,np.where(N_>.25,2,1)); sq=lambda i:z["km2"][i]/2.59
def rng_new(R,sp,i,N_): return np.array(R["range"])[np.searchsorted(R["spread"],sp,"right"),np.searchsorted(R["sq_mi"],sq(i),"right")][se,wat(N_)]
def rng_old(i,w): return R5[int(limy[i]),np.searchsorted([5,25,100],sq(i),"right")][se,w]
def onc(K,L_): ml=K[12:20].min(); return np.log(np.maximum(np.exp(K)+(np.exp(L_)-np.exp(ml)),np.exp(L_)))
def tell(e,o,r_,small,i):
    f=J&np.isfinite(e)&np.isfinite(o); mid=f&(r_[:,1]<=4*r_[:,0])&(e>=np.log(.095))&(sq(i)>=small); k=right(e,o,.5); k2=right(e,o,.25); a=lambda v,w:100*np.nanmean(v[w]) if w.any() else np.nan
    f0=~J&np.isfinite(e)&np.isfinite(o); m0=f0&(r_[:,1]<=4*r_[:,0])&(e>=np.log(.095))&(sq(i)>=small); in_=mid&(se==1); return a(k,f),a(k,mid),a(k2,mid),f.sum(),mid.sum(),np.nansum(k[mid]),np.nansum(k[f]),a(k,in_),in_.sum(),a(k,m0),m0.sum(),f0.sum()
rec=[]
def add(grp,s,v,t): rec.append((grp,s,str(z["name"][gi(s)])[:40],sq(gi(s)),bool(limy[gi(s)]),int(r[gi(s)]),v,*t))
def days_of(s): return DQ[:,site[s]].astype(float)
opens=[i for i in np.flatnonzero(g&(mp==m)&op) if s_[i] in at and s_[i] not in set(u30) and np.isfinite(days_of(s_[i])).sum()>300]; both=[gi(s) for s in u30]+opens
NW={i:news(at[s_[i]],use) for i in both if s_[i] in at}
E.LIKE=[]; NP={i:news(at[s_[i]],use,reach=100) for i in both if s_[i] in at}; E.LIKE=L0
KN=[]
for t in ("","s11","s12"):
    K=np.full((n,24),np.nan); S=np.full(n,np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); K[q["i"]]=q["y"]; S[q["i"]]=q["q"][:,1]-q["q"][:,0]
    KN.append((K,S))
for s in u31:      # the 22: the news of the second blind test, for both models
    i=gi(s); o=days_of(s); N_=E2[s]-onday(y2[s])-la[i]; y,k=six[s,"u31"]; add("u31",s,"dec30",tell(onday(y.astype(float))+la[i]+N_,o,rng_new(R6,k,i,N_),15,i))

q=np.load("out/z6_spread.npz"); sp31=dict(zip(q["site"],q["spread"]))
for s in u31: i=gi(s); o=days_of(s); N_=E2[s]-onday(y2[s])-la[i]; add("u31",s,"improved",tell(E2[s],o,rng_new(RN,sp31[s],i,N_),15,i))
for i in both:
    s=s_[i]
    if s not in at: continue
    o=days_of(s); grp="u30" if s in set(u30) else "open"; onmap=mp[i]==m and np.isfinite(old[i]).all()
    if onmap:
        add(grp,s,"fifth",tell(onday(onc(old[i]+la[i],card5[i]) if np.isfinite(card5[i]) else old[i]+la[i])+NP[i],o,rng_old(i,quart(NP[i])),0,i)); add(grp,s,"fifth, not set",tell(onday(old[i])+la[i]+NP[i],o,rng_old(i,quart(NP[i])),0,i))
        if np.isfinite(card[i]): add(grp,s,"sixth",tell(onday(onc(old[i]+la[i],card[i]))+NW[i],o,rng_old(i,wat(NW[i])),15,i))
    for t in (["u30"] if grp=="u30" else ["s3","s11","s12"]):
        if (s,t) in six: y,k=six[s,t]; add(grp,s,"dec30",tell(onday(y.astype(float))+la[i]+NW[i],o,rng_new(R6,k,i,NW[i]),15,i))
    if np.isfinite(KN[0][0][i]).all():
        for K,S in KN: add(grp,s,"improved",tell(onday(K[i])+la[i]+NW[i],o,rng_new(RN,S[i],i,NW[i]),15,i))
d=pd.DataFrame(rec,columns="grp site name mi lime riv v all mid mid25 days shown hit hitall edge edgen rest restn restall".split()) if "pd" in globals() else None
import pandas as pd; d=pd.DataFrame(rec,columns="grp site name mi lime riv v all mid mid25 days shown hit hitall edge edgen rest restn restall".split()); d=d.groupby(["grp","site","name","mi","lime","riv","v"],as_index=False).mean(); d.to_csv("out/z6.csv",index=False)
