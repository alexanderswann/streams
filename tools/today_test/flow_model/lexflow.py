"""the usual flow of each stretch for the page: the model's (lexuse.py), its late-summer level half the card's own corrected low (lowmix2.py, lowmix3.py: better than either on hidden rivers), on a stretch USGS measured the measured low itself; then made to agree along the water -> flow_<map>.csv"""
import numpy as np,pandas as pd,sys; m=sys.argv[1]; z=np.load(f"use_{m}.npz"); x=pd.read_csv(f"ftx_{m}.csv",low_memory=False); assert (x.sid.values.astype(str)==z["sid"]).all(); n=len(x); km=z["km2"].astype(float); Q=z["K"].astype(float)+np.log(km)[:,None]; q=pd.read_csv(f"../sm10/low_{m}.csv").drop_duplicates("sid").set_index("sid").reindex(x.sid); lo=np.log(q.low.clip(lower=.003).values)
meas=q.low_from.isin(["gauge","hand","short"]).values; d=np.where(np.isfinite(lo),np.where(meas,1.,.5)*(np.clip(lo-Q[:,12:20].min(1),-2.5,2.5)),0); l0=Q[:,12:20].min(1); Q=np.log(np.maximum(np.exp(Q)+(np.exp(l0+d)-np.exp(l0))[:,None],np.exp(l0+d)[:,None]*.9));      # the same cfs more or less all year (carry.py)
print("stretches",n,"measured themselves",int(meas.sum()),"moved by the card's low, typical x",round(float(np.exp(np.median(abs(d)))),2))
ix=pd.Series(np.arange(n),index=x.sid); dn=np.array([ix.get(s,-1) if isinstance(s,str) and s else -1 for s in x.dn]); a=km
def check(t):
    j=np.flatnonzero((dn>=0)); r=Q[dn[j]]-Q[j]; big=a[dn[j]]>=a[j]*.98; print(t,"next stretch has under 0.9 of this one's flow, share of pairs: late Sept",round(float((r[big][:,17]<np.log(.9)).mean()),3),"mid Dec",round(float((r[big][:,23]<np.log(.9)).mean()),3),"under 0.5:",round(float((r[big][:,17]<np.log(.5)).mean()),4))
# a stretch with a natural gauge on it, running or ended: that gauge's own usual flow through the year
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); g=G[(G["map"]==m)&(G.yrs>=3)]; gi=ix.reindex(g.sid).values; k_=np.isfinite(gi)&np.isfinite(U[g.index]).all(1); gi,gu=gi[k_].astype(int),U[g.index[k_]]; Q[gi]=gu; meas[gi]=True; pin=np.zeros(n,bool); pin[gi]=True; print("stretches with a natural gauge's own usual",len(set(gi)))
check("before")
# along one river (the same size within a third) a stretch's yield is the mean of its neighbours' up and down, by miles of water between: noise of the trees, not a creek's own; measured stretches keep theirs
y=Q-np.log(a)[:,None]; w=np.where(pin,1e6,np.where(meas,30.,1.)); up=[[] for _ in range(n)]
for i in np.flatnonzero(dn>=0): up[dn[i]].append(i)
for it in range(12):
    num=y*w[:,None]*2; den=w*2
    j=np.flatnonzero((dn>=0)&(a[np.maximum(dn,0)]<1.35*a)&(a[np.maximum(dn,0)]>.8*a)); k=dn[j]; np.add.at(num,k,y[j]*np.minimum(w[j],3)[:,None]); np.add.at(den,k,np.minimum(w[j],3)); np.add.at(num,j,y[k]*np.minimum(w[k],3)[:,None]); np.add.at(den,j,np.minimum(w[k],3)); y=num/den[:,None]
Q=y+np.log(a)[:,None]; check("smoothed along the river")
# and never less than the biggest creek that comes in, unless a stretch below was measured lower (water sinks in limestone): from the top down
o=np.argsort(a,kind="stable"); deg=np.zeros(n,int); np.add.at(deg,dn[dn>=0],1); st=list(np.flatnonzero(deg==0)); moved=np.zeros(n)
while st:
    i=st.pop(); 
    if up[i] and not meas[i] and a[i]>0: u=np.max([Q[k] for k in up[i] if a[k]<=a[i]*1.02] or [np.full(24,-99.)],axis=0); v=np.maximum(Q[i],u); moved[i]=(v-Q[i]).max(); Q[i]=v
    k=dn[i]
    if k>=0:
        deg[k]-=1
        if deg[k]==0: st.append(k)
check("never less than what comes in"); print("lifted by over 10 %:",round(float((moved>.1).mean()),3),"over 1.5 times:",round(float((moved>np.log(1.5)).mean()),3),"over 2 times",round(float((moved>np.log(2)).mean()),4))
out=pd.DataFrame(np.round(Q,3),columns=[f"h{h}" for h in range(24)]); out.insert(0,"sid",x.sid); out["div"]=x.below_div.notna().values if "below_div" in x else False; out["dam"]=x.below.fillna(False).astype(bool); out["meas"]=meas; out.to_csv(f"flow_{m}.csv",index=False); print("below a diversion",int(out["div"].sum()),"below a dam",int(out.dam.sum()))
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); g=G[G["map"]==m]; i=ix.reindex(g.sid).values; k=np.isfinite(i); e=Q[i[k].astype(int)]-U[g.index[k]]; print("at the map's gauges: typical times off late summer",round(float(np.exp(np.median(abs(e[:,12:20])))),2),"year",round(float(np.exp(np.median(abs(e)))),2)); w_=pd.DataFrame(dict(name=g.station_nm.values[k],e=e.mean(1))); print(w_.reindex(w_.e.abs().sort_values(ascending=False).index).head(6).to_string()); mi=km/2.59; print(pd.DataFrame({str(b):np.exp(np.percentile((Q-np.log(km)[:,None])[(mi>=b[0])&(mi<b[1])][:,12:20].min(1),[5,25,50,75,95]))*2.59 for b in ((0,.2),(.2,1),(1,5),(5,25),(25,100),(100,1e5))},index=[5,25,50,75,95]).round(3).to_string())
