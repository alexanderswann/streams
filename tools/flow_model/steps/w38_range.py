"""(w35 with one figure, 1.16, and the range that ships) the usual flow set on the card's low (as the sixth's fill does), or on the card's low brought to my own quantity (the middle flow of the lowest half-month: divided by what lies between the two at the map's other gauges), or left alone: days within 25 and 50 % at hidden gauges, July to October and all year, how the estimate leans, and the range that ships"""
import sys,json; sys.path.insert(0,"code"); AL=sys.argv[1:]==["alone"]; sys.argv=["x"]; from e1_daily import *; from joblib import Parallel,delayed; import glob
w=np.load("out/w32b.npz"); rat=np.full(n,np.nan); rat[w["g"]]=w["d"]; card=np.full(n,np.nan); mpz=z["map"].astype(str)
for f in glob.glob("out/w33alone_*.npz" if AL else "out/w33_*.npz"): q=np.load(f); card[q["i"]]=q["card"]
card=card+la; m3=np.load("out/m3.npz"); new=m3["K_new"]+la[:,None]; old=load(["old"])["old"]+la[:,None]; USE={"central_vt":.5,"lexington_va":1.,"jackson":1.}; K=np.where(np.array([USE.get(m,0) for m in mpz])[:,None]>0,old*np.array([USE.get(m,0) for m in mpz])[:,None]+new*(1-np.array([USE.get(m,0) for m in mpz])[:,None]),m3["K"]+la[:,None])
rr=np.full(n,np.nan)      # ln ratio, by the map's other rivers, drawn to the country's
for i in rows:
    k=(mpz==mpz[i])&np.isfinite(rat)&(r!=r[i]); rr[i]=np.log(1.16) if z['lon'][i]>-100 else 0.
def on(L): ml=K[:,12:20].min(1); return np.log(np.maximum(np.exp(K)+(np.exp(L)-np.exp(ml))[:,None],np.exp(L)[:,None]))
S={"alone":K,"on the card":on(card),"on the card, my quantity":on(card-rr),"half":on((card-rr+K[:,12:20].min(1))/2),"quarter":on(.25*(card-rr)+.75*K[:,12:20].min(1))}; idx=np.flatnonzero(opn&(mpz[rows]!="")&np.isfinite(card[rows])&np.isfinite(K[rows]).all(1)&(np.isfinite(Q).sum(1)>300)); use=live&opn; N=np.array(Parallel(4)(delayed(news)(i,use) for i in idx)); O=Q[idx]; J=SEA["Jul-Oct"]; rng=np.random.default_rng(0); print(len(idx),"gauges")
res={k:(lambda E:(right(E,O,.25),right(E,O,.5),E-O))(onday(v[rows[idx]])+N) for k,v in S.items()}
def line(t,s):
    if s.sum()<3: return
    u,ix=np.unique(r[rows[idx]][s],return_inverse=True); o=[]; B={}
    for k,(a,b,e) in res.items():
        x,y=100*np.nanmean(a[s][:,J],1),100*np.nanmean(b[s][:,J],1); ya=100*np.nanmean(b[s],1); l=np.nanmedian(e[s][:,J],1); B[k]=y; o.append(f"{k}: {x.mean():.0f}/{y.mean():.0f}, year {ya.mean():.0f}, leans x{np.exp(np.mean(np.clip(l,-1.5,1.5))):.2f}, miss of the middle {np.mean(np.minimum(abs(l),1.5)):.3f}")
    A_=np.array([np.bincount(ix,B["half"]-B[k])/np.bincount(ix) for k in ("alone","on the card, my quantity")]); jj=rng.integers(0,len(u),(2000,len(u))); o.append("half better than alone in %.0f, than my quantity in %.0f"%tuple(100*np.mean(a_[jj].mean(1)>0) for a_ in A_))
    d=B["on the card, my quantity"]-B["on the card"]; c=np.bincount(ix); dr=np.bincount(ix,d)/c; j=rng.integers(0,len(u),(2000,len(u))); print(f"{t:14s} {s.sum():3d} | "+" | ".join(o)+f" | better so in {100*np.mean(dr[j].mean(1)>0):.0f} of 100")
mp=mpz[rows[idx]]; mi=z["km2"][rows[idx]]/2.59; NT="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model/maps/rehearsal-dec31"; SPQ=m3["Q"]; carb=np.nan_to_num(np.load("prod/places.npz")["carb"]) 
for m in ("central_vt","lexington_va"):
    j_=json.load(open(f"{NT}/{m}_flow.json")); T_=np.array(j_["range"]); s=mp==m; i=rows[idx][s]; k=(carb[i]>=.3).astype(int) if len(T_)==2 else np.minimum(np.searchsorted(j_["spread"],SPQ[i][:,1]-SPQ[i][:,0],"right"),len(T_)-1); b_=np.minimum(np.searchsorted(j_["sq_mi"],z["km2"][i]/2.59,"right"),T_.shape[1]-1); w=np.where(N[s]<j_["water"][0],0,np.where(N[s]>j_["water"][1],2,1)); r_=np.log(T_[k[:,None],b_[:,None],J.astype(int)[None],w]); print(m,int(s.sum()),"gauges, July-October within 25/50 % | inside the range July-October, all year; above it July-October (real flow higher), under it")
    for t,v in S.items():
        e=onday(v[i])+N[s]; O_=O[s]; f=np.isfinite(e)&np.isfinite(O_); dry=(O_<np.log(.1))&(e<np.log(.1)); up,dn=(np.where(f,(O_>e+r_[...,1])&~dry,np.nan),np.where(f,(O_<e+r_[...,0])&~dry,np.nan)); ins=1-up-dn; g_=lambda x,c:100*np.nanmean(np.nanmean(x[:,c],1)); al=np.ones(len(J),bool); print(f"   {t:26s} {g_(right(e,O_,.25),J):.0f}/{g_(right(e,O_,.5),J):.0f} | {g_(ins,J):.0f}, {g_(ins,al):.0f}; {g_(up,J):.0f}, {g_(dn,J):.0f}")
