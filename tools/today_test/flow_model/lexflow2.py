"""the usual flow of each stretch for the page: the model's (lexuse.py), its late-summer level the card's own low flow in full (rng3.py: on Lexington's hidden rivers as good as half and half, and the two stand on one card); then made to agree along the water -> flow_<map>.csv"""
import numpy as np,pandas as pd,sys,os; m=sys.argv[1]; z=np.load(f"use_{m}.npz"); x=pd.read_csv(f"ftx_{m}.csv",low_memory=False); assert (x.sid.values.astype(str)==z["sid"]).all(); n=len(x); km=z["km2"].astype(float); Q=z["K"].astype(float)+np.log(km)[:,None]; q=pd.read_csv(sys.argv[2],usecols=["sid","low_cfs","low_from"],low_memory=False).rename(columns=dict(low_cfs="low")).drop_duplicates("sid").set_index("sid").reindex(x.sid); lo=np.log(q.low.clip(lower=.003).values)
meas=q.low_from.isin(["gauge","hand","short","stat"]).values; d=np.where(np.isfinite(lo),1.*(np.clip(lo-Q[:,12:20].min(1),-2.5,2.5)),0); l0=Q[:,12:20].min(1); Q=np.log(np.maximum(np.exp(Q)+(np.exp(l0+d)-np.exp(l0))[:,None],np.exp(l0+d)[:,None]*.9));      # the same cfs more or less all year (carry.py)
print("stretches",n,"measured themselves",int(meas.sum()),"moved by the card's low, typical x",round(float(np.exp(np.median(abs(d)))),2))
ix=pd.Series(np.arange(n),index=x.sid); dn=np.array([ix.get(s,-1) if isinstance(s,str) and s else -1 for s in x.dn]); a=km
# a river's side channel and a lake's second outlet (05_score.py's side_of, side_lake: sideof.py -> side_<map>.csv) read the river's own low flow, the whole river's: how the water splits isn't known, so they get no figure (side -> pack3.py's x)
# and hand none on (the last piece of Walker Creek had taken the New River's from an arm beside it)
side=x.sid.isin(pd.read_csv(f"side_{m}.csv").sid).values; print("side channels and second outlets, no figure:",int(side.sum()))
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
# a creek carries at least what the springs measured above it give (sm10/floor1.py: visited on 3 dated days or more): July to mid November their late-summer low, the rest of the year their middle flow
# (floor2.py, floor3.py: the measured low lay under it at 1 of 85 places, the usual of the other months at none of 33 gauges; where our figure lay under it the truth was the nearer one each time). A measured stretch keeps its low, a gauged one its year.
# And in those other months never under the card's own late-summer low: the two stand on one card
f_=f"fl_{m}.csv" if os.path.exists(f"fl_{m}.csv") else f"../sm10/fl_{m}.csv"; FL=pd.read_csv(f_).drop_duplicates("sid").set_index("sid").reindex(x.sid)[["f3","l3","q3"]].fillna(0).values if os.path.exists(f_) else np.zeros((n,3)); su=np.isin(np.arange(24),range(12,21)); lnp=lambda v:np.log(np.maximum(v,1e-4)); B=Q.copy()
Q[:,su]=np.where((meas|pin)[:,None],Q[:,su],np.maximum(Q[:,su],lnp(FL[:,1])[:,None])); cl=np.where(np.isfinite(lo),lo,-99.); Q[:,~su]=np.where(pin[:,None],Q[:,~su],np.maximum(np.maximum(Q[:,~su],lnp(FL[:,2])[:,None]),cl[:,None]))
sp_=(FL[:,2]>=.05)&((Q-B).max(1)>.05)&(lnp(FL[:,1:]).max(1)>B.min(1)); print("stretches below springs visited 3 times or more",int((FL[:,0]>0).sum()),"| lifted by the springs' own flow",int(sp_.sum()),"| lifted in winter and spring by the card's low (those and others)",int((((cl[:,None]-B)[:,~su]).max(1)>.05).sum()),"typical x",round(float(np.exp(np.median(((cl[:,None]-B)[:,~su]).max(1)[((cl[:,None]-B)[:,~su]).max(1)>.05]))),2))
# and never less than the biggest creek that comes in, unless a stretch below was measured lower (water sinks in limestone): from the top down
o=np.argsort(a,kind="stable"); deg=np.zeros(n,int); np.add.at(deg,dn[dn>=0],1); st=list(np.flatnonzero(deg==0)); moved=np.zeros(n)
while st:
    i=st.pop(); 
    if up[i] and not meas[i] and a[i]>0: u=np.max([Q[k] for k in up[i] if a[k]<=a[i]*1.02 and not side[k]] or [np.full(24,-99.)],axis=0); v=np.maximum(Q[i],u); moved[i]=(v-Q[i]).max(); Q[i]=v
    k=dn[i]
    if k>=0:
        deg[k]-=1
        if deg[k]==0: st.append(k)
check("never less than what comes in"); print("lifted by over 10 %:",round(float((moved>.1).mean()),3),"over 1.5 times:",round(float((moved>np.log(1.5)).mean()),3),"over 2 times",round(float((moved>np.log(2)).mean()),4))
# the last word: from July to October the lowest half-month is the card's own low flow, the same cfs added or taken all year; what the springs give at the least, and a gauge's own usual, stand
def tocard(Q):
    l0=Q[:,12:20].min(1); k=np.isfinite(lo)&~pin; t=np.where(k,np.maximum(lo,lnp(FL[:,1])),l0); V=np.exp(Q)+(np.exp(t)-np.exp(l0))[:,None]; return np.where(k[:,None],np.log(np.maximum(V,np.exp(t)[:,None])),Q)
B2=Q.copy(); Q=tocard(Q); Q[:,~su]=np.where(pin[:,None],Q[:,~su],np.maximum(Q[:,~su],lnp(FL[:,2])[:,None])); l1=Q[:,12:20].min(1); k=np.isfinite(lo); print("the usual's lowest half-month against the card's low: over 1.1 times apart on",int((abs(l1-lo)[k]>np.log(1.1)).sum()),"of",int(k.sum()),"(springs' least or a gauge's own usual); this last step moved, typical x",round(float(np.exp(np.median(abs(Q-B2)[k]))),2)); check("on the card's low")
out=pd.DataFrame(np.round(Q,3),columns=[f"h{h}" for h in range(24)]); out.insert(0,"sid",x.sid); out["div"]=x.below_div.notna().values if "below_div" in x else False; out["dam"]=x.below.fillna(False).astype(bool); out["side"]=side; out["meas"]=meas; out["least"]=np.round(FL[:,0],2); out.to_csv(sys.argv[3],index=False); print("below a diversion",int(out["div"].sum()),"below a dam",int(out.dam.sum()))
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); g=G[G["map"]==m]; i=ix.reindex(g.sid).values; k=np.isfinite(i); e=Q[i[k].astype(int)]-U[g.index[k]]; print("at the map's gauges: typical times off late summer",round(float(np.exp(np.median(abs(e[:,12:20])))),2),"year",round(float(np.exp(np.median(abs(e)))),2)); w_=pd.DataFrame(dict(name=g.station_nm.values[k],e=e.mean(1))); print(w_.reindex(w_.e.abs().sort_values(ascending=False).index).head(6).to_string()); mi=km/2.59; print(pd.DataFrame({str(b):np.exp(np.percentile((Q-np.log(km)[:,None])[(mi>=b[0])&(mi<b[1])][:,12:20].min(1),[5,25,50,75,95]))*2.59 for b in ((0,.2),(.2,1),(1,5),(5,25),(25,100),(100,1e5))},index=[5,25,50,75,95]).round(3).to_string())
